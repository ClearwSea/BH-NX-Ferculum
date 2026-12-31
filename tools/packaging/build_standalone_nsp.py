"""Package the standalone ARM build, then independently extract and verify it.

Run in the approved Linux build workspace with hacBrewPack and hactool installed.
The key file is supplied separately; key values are never written to diagnostics.
"""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import subprocess
import tarfile

from check_inputs import verify_tree, check_program

TITLE_ID = 0x01000C4015030000
if not (TITLE_ID & 8191 == 0):
    raise ValueError("Base application ID must not use update/DLC bits")


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def extract_pfs(path, out):
    out.mkdir(parents=True, exist_ok=True)
    with path.open("rb") as f:
        magic, count, strings_size, _ = struct.unpack("<4sIII", f.read(16))
        if not (magic == b"PFS0" and 0 < count < 100):
            raise ValueError("Verification failed: magic == b'PFS0' and 0 < count < 100")
        entries = [struct.unpack("<QQII", f.read(24)) for _ in range(count)]
        names = f.read(strings_size)
        start = f.tell()
        seen = set()
        for offset, size, name_at, _ in entries:
            name = names[name_at : names.index(b"\0", name_at)].decode("ascii")
            if not (
                name
                and name not in (".", "..")
                and (":" not in name)
                and ("/" not in name)
                and ("\\" not in name)
                and (name not in seen)
            ):
                raise ValueError(
                    "Verification failed: name and name not in ('.', '..') and (':' not in name) and ('/' not in name) and ('\\\\' not in name) and (name no"
                )
            seen.add(name)
            if not (start + offset + size <= path.stat().st_size):
                raise ValueError("Verification failed: start + offset + size <= path.stat().st_size")
            f.seek(start + offset)
            with (out / name).open("wb") as w:
                left = size
                while left:
                    b = f.read(min(left, 4 * 1024 * 1024))
                    if not (b):
                        raise ValueError("Verification failed: b")
                    w.write(b)
                    left -= len(b)
    return seen


def build(root, keyfile, package_name="digital-package", title_id=TITLE_ID, prepared_romfs=None):
    if not (title_id & 8191 == 0):
        raise ValueError("Invalid base application ID")
    # Preserve an existing Windows drive mapping: legacy packers have MAX_PATH
    # buffers, and resolving a mapped drive back to UNC needlessly lengthens it.
    root = Path(os.path.abspath(root))
    if not (
        package_name and package_name not in (".", "..") and (Path(package_name).name == package_name)
    ):
        raise ValueError(
            "Verification failed: package_name and package_name not in ('.', '..') and (Path(package_name).name == package_name)"
        )
    package = root / package_name
    if any(
        (package / folder).exists() for folder in ("out", "exefs", "nca", "verify", "verification.json")
    ):
        raise FileExistsError("Use a fresh package directory containing control inputs only")
    if (
        not (package / "control/control.nacp").is_file()
        or not (package / "control/icon_AmericanEnglish.dat").is_file()
    ):
        raise ValueError("Missing control.nacp or icon_AmericanEnglish.dat")

    def run(command, log):
        r = subprocess.run(
            [str(s) for s in command], cwd=root, stdout=subprocess.PIPE, stderr=subprocess.STDOUT
        )
        output = r.stdout.decode("utf-8", errors="replace")
        for value in keys.values():
            output = re.sub(re.escape(value), "[REDACTED]", output, flags=re.I)
        output = re.sub(r"(?im)^.*key area key 2:.*$", "Key area key 2: [REDACTED]", output)
        (package / log).write_text(output, encoding="utf-8")
        if not (r.returncode == 0):
            raise ValueError(f"{log}: tool exited {r.returncode}")
        return output

    romfs = Path(os.path.abspath(prepared_romfs)) if prepared_romfs else package / "romfs"
    if prepared_romfs is None:
        romfs.mkdir(exist_ok=True)
        with tarfile.open(root / "digital-payload.tar") as tar:
            tar.extractall(romfs, filter="data")
    # Payload archive may include a top-level romfs folder.
    if (romfs / "romfs" / "manifest.tsv").exists():
        romfs = romfs / "romfs"
    files = verify_tree(romfs, full=True)
    check_program(root / "digital-local.nsp", romfs, title_id)
    keyfile = keyfile.resolve(strict=True)
    keys = {}
    for line in keyfile.read_text(encoding="ascii").splitlines():
        name, sep, value = line.partition("=")
        name = name.strip()
        if not sep or name in keys:
            raise ValueError("Expected two distinct external key entries")
        keys[name] = value.strip()
    lengths = {"header_key": 64, "key_area_key_application_00": 32}
    if keys.keys() != lengths.keys() or any(
        not re.fullmatch(r"[0-9a-fA-F]{%d}" % count, keys[key]) for key, count in lengths.items()
    ):
        raise ValueError("Invalid external key file format")
    print(f"Payload verified: {files} files", flush=True)
    if not (extract_pfs(root / "digital-local.nsp", package / "exefs") == {"main", "main.npdm"}):
        raise ValueError(
            "Verification failed: extract_pfs(root / 'digital-local.nsp', package / 'exefs') == {'main', 'main.npdm'}"
        )
    original_npdm = (package / "exefs/main.npdm").read_bytes()
    if not (original_npdm[12] & 1 == 0 and original_npdm[12] >> 1 & 7 == 2):
        raise ValueError(
            "Verification failed: original_npdm[12] & 1 == 0 and original_npdm[12] >> 1 & 7 == 2"
        )
    run(
        [
            root / "tools/hacBrewPack/hacbrewpack",
            "-k",
            keyfile,
            "--titleid",
            f"{title_id:016x}",
            "--keygeneration",
            "1",
            "--nologo",
            "--exefsdir",
            package / "exefs",
            "--romfsdir",
            romfs,
            "--controldir",
            package / "control",
            "--nspdir",
            package / "out",
            "--ncadir",
            package / "nca",
            "--tempdir",
            package / "temp",
            "--backupdir",
            package / "backup",
        ],
        "pack.log",
    )
    nsp = package / "out" / f"{title_id:016x}.nsp"
    ncas = package / "verify/ncas"
    names = extract_pfs(nsp, ncas)
    if not (len(names) == 3 and all((n.endswith(".nca") for n in names))):
        raise ValueError(
            "Verification failed: len(names) == 3 and all((n.endswith('.nca') for n in names))"
        )
    content = {}
    for name in sorted(names):
        nca = ncas / name
        if not (sha(nca)[:32] == name.split(".")[0]):
            raise ValueError("Verification failed: sha(nca)[:32] == name.split('.')[0]")
        dest = package / "verify" / name
        dest.mkdir(parents=True, exist_ok=True)
        output = run(
            [
                root / "tools/hactool/hactool",
                "--suppresskeys",
                "--disablekeywarns",
                "-k",
                keyfile,
                "-y",
                "--exefsdir",
                dest / "exefs",
                "--romfsdir",
                dest / "romfs",
                "--section0dir",
                dest / "section0",
                nca,
            ],
            name + ".verify.log",
        )
        if not (not re.search("(?im)^.*(?:hash|level).*FAIL", output)):
            raise ValueError(name + ": integrity failure")
        typ = re.search(r"Content Type:\s+(\w+)", output).group(1)
        if not (typ not in content):
            raise ValueError("Verification failed: typ not in content")
        if not (re.search("Title ID:\\s+" + f"{title_id:016x}", output, re.I)):
            raise ValueError(
                "Verification failed: re.search('Title ID:\\\\s+' + f'{title_id:016x}', output, re.I)"
            )
        content[typ] = {"name": name, "sha256": sha(nca), "bytes": nca.stat().st_size, "dir": dest}
    if not (set(content) == {"Program", "Control", "Meta"}):
        raise ValueError("Verification failed: set(content) == {'Program', 'Control', 'Meta'}")
    program = content["Program"]["dir"]
    if not (verify_tree(program / "romfs", full=True) == files):
        raise ValueError("Verification failed: verify_tree(program / 'romfs', full=True) == files")
    if not (sha(program / "romfs/manifest.tsv") == sha(romfs / "manifest.tsv")):
        raise ValueError("Packaged resource identity changed")
    if not (sha(program / "exefs/main") == sha(package / "exefs/main")):
        raise ValueError(
            "Verification failed: sha(program / 'exefs/main') == sha(package / 'exefs/main')"
        )
    final_npdm = (program / "exefs/main.npdm").read_bytes()
    aci, _, acid, _ = struct.unpack_from("<IIII", final_npdm, 0x70)
    if not (
        all(
            (
                struct.unpack_from("<Q", final_npdm, p)[0] == title_id
                for p in (aci + 16, acid + 528, acid + 536)
            )
        )
    ):
        raise ValueError(
            "Verification failed: all((struct.unpack_from('<Q', final_npdm, p)[0] == title_id for p in (aci + 16, acid + 528, acid + 536)))"
        )
    # hacBrewPack replaces only ACID public key/signature; capabilities stay intact.
    expected = bytearray(original_npdm)
    expected[acid : acid + 0x200] = final_npdm[acid : acid + 0x200]
    if not (final_npdm == expected):
        raise ValueError("Unexpected NPDM permission/ABI changes")
    control = content["Control"]["dir"] / "romfs"
    if not (
        sha(control / "icon_AmericanEnglish.dat") == sha(package / "control/icon_AmericanEnglish.dat")
    ):
        raise ValueError(
            "Verification failed: sha(control / 'icon_AmericanEnglish.dat') == sha(package / 'control/icon_AmericanEnglish.dat')"
        )
    nacp = (control / "control.nacp").read_bytes()
    if not (len(nacp) == 16384):
        raise ValueError("Verification failed: len(nacp) == 16384")
    if not (nacp[:512].split(b"\x00")[0].decode() == "崩壊3rd 2017"):
        raise ValueError(
            "Verification failed: nacp[:512].split(b'\\x00')[0].decode() == '崩壊3rd 2017'"
        )
    cnmt = next((content["Meta"]["dir"] / "section0").glob("*.cnmt")).read_bytes()
    if not (struct.unpack_from("<Q", cnmt)[0] == title_id and cnmt[12] == 128):
        raise ValueError(
            "Verification failed: struct.unpack_from('<Q', cnmt)[0] == title_id and cnmt[12] == 128"
        )
    ext, count = struct.unpack_from("<HH", cnmt, 0xE)
    if not (count == 2):
        raise ValueError("Verification failed: count == 2")
    for i in range(count):
        row = cnmt[0x20 + ext + i * 0x38 : 0x20 + ext + (i + 1) * 0x38]
        item = content[{1: "Program", 3: "Control"}[row[0x36]]]
        if not (row[:32].hex() == item["sha256"]):
            raise ValueError("Verification failed: row[:32].hex() == item['sha256']")
        if not (row[32:48].hex() == item["name"].split(".")[0]):
            raise ValueError("Verification failed: row[32:48].hex() == item['name'].split('.')[0]")
        if not (int.from_bytes(row[48:54], "little") == item["bytes"]):
            raise ValueError(
                "Verification failed: int.from_bytes(row[48:54], 'little') == item['bytes']"
            )
    for item in content.values():
        item.pop("dir")
    report = dict(
        status="OFFLINE_PASS",
        title_id=f"{title_id:016X}",
        nsp_bytes=nsp.stat().st_size,
        nsp_sha256=sha(nsp),
        payload_files=files,
        content=content,
        caveat="Homebrew signatures require compatible CFW; hardware installation/startup remains untested.",
    )
    (package / "verification.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--keys", type=Path, required=True)
    p.add_argument("--package-dir", default="digital-package")
    p.add_argument("--title-id", type=lambda s: int(s, 16), default=TITLE_ID)
    p.add_argument("--prepared-romfs", type=Path)
    a = p.parse_args()
    build(a.root, a.keys, a.package_dir, a.title_id, a.prepared_romfs)
