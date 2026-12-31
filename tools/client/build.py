"""Build the experimental ARMv7 compatibility library in a fresh Windows workspace."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import re
import subprocess
import sys
import zipfile

HERE = Path(__file__).resolve().parent
MEMBERS = {
    "lib/armeabi-v7a/libil2cpp.so": "original/armeabi-v7a/libil2cpp.so",
    "lib/x86/libil2cpp.so": "1.9.0-official/lib__x86__libil2cpp.so",
    "assets/bin/Data/Managed/Metadata/global-metadata.dat": "1.9.0-official/global-metadata.dat",
}


def digest(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def verify(path, expected):
    actual = digest(path)
    if expected != actual:
        raise ValueError(f"{path.name}: expected {expected}, got {actual}")


def unpack(archive, name, target):
    target.parent.mkdir(exist_ok=True, parents=True)
    with archive.open(name) as src, target.open("xb") as dst:
        shutil.copyfileobj(src, dst)


def check_original_paths(original, candidate):
    # Compare the actual input instructions at the damage, reward and page-turn entry points.
    def read_site(path, address, size):
        with path.open("rb") as f:
            header = f.read(52)
            f.seek(struct.unpack_from("<I", header, 28)[0])
            count = struct.unpack_from("<H", header, 44)[0]
            if not 0 < count <= 32:
                raise ValueError("Unsupported program header count")
            for entry in struct.iter_unpack("<8I", f.read(32 * count)):
                kind, offset, va, _, length, _, _, _ = entry
                if kind == 1 and va <= address and address + size <= va + length:
                    f.seek(offset + address - va)
                    return f.read(size)
        raise ValueError(f"Unmapped site {address:#x}")

    checked = 0
    for filename in ("entry_flow.c", "serializer_profile.c", "table_profile.c"):
        table = (HERE.parents[1] / "poc/m3_boot/source" / filename).read_text(encoding="utf8")
        for address, word1, word2 in re.findall(
            r"\{\s*0x([\da-fA-F]{6,8})\s*,\s*0x([\da-fA-F]{8})\s*,\s*0x([\da-fA-F]{8})", table
        ):
            if read_site(candidate, int(address, 16), 8) != struct.pack(
                "<II", int(word1, 16), int(word2, 16)
            ):
                raise ValueError(f"Unexpected {filename} preimage at 0x{address}")
            checked += 1
    if checked != 21:
        raise ValueError("Review changes to the native hook tables")
    for address, size in ((0x9E1F64, 12), (0x10C13A4, 4), (0xBDBAE4, 12)):
        if read_site(original, address, size) != read_site(candidate, address, size):
            raise ValueError(f"Unexpected modification at {address:#x}")


def build(apk, zig, wheel, root):
    recipe = json.loads((HERE / "recipe.json").read_text(encoding="utf8"))
    for file, key in [(apk, "apk"), (zig, "zig"), (wheel, "capstone")]:
        verify(file, recipe[key])
    if sys.platform != "win32" or sys.version_info < (3, 11):
        raise RuntimeError("This recipe targets Windows x64 and CPython 3.11+")
    root = root.resolve()
    if root.is_relative_to(HERE.parents[1]):
        raise ValueError("Use a new work directory outside this repository")
    root.mkdir()
    ref = root / "support"
    nx = root / "adapter"
    for folder, dst, extensions in [
        (HERE / "support", ref, {".py", ".c"}),
        (HERE / "stages", nx / "tools", {".py"}),
    ]:
        dst.mkdir(parents=True)
        for path in folder.iterdir():
            if path.suffix in extensions and path.is_file():
                shutil.copyfile(path, dst / path.name)
    with zipfile.ZipFile(apk) as z:
        for name, rel in MEMBERS.items():
            if z.namelist().count(name) != 1:
                raise ValueError(f"Expected one {name}")
            unpack(z, name, ref / rel)
            verify(ref / rel, recipe["members"][name])
        for name, expected in recipe["libraries"].items():
            member = "lib/armeabi-v7a/" + name
            unpack(z, member, root / name)
            verify(root / name, expected)
    # Extract only the pinned tool distributions. No game output is accepted as input.
    for archive, prefix, dest in [
        (zig, "zig-x86_64-windows-0.15.2/", ref / "sdk"),
        (wheel, "capstone/", ref / "analysis-deps/capstone"),
    ]:
        with zipfile.ZipFile(archive) as z:
            for entry in z.infolist():
                if entry.is_dir() or not entry.filename.startswith(prefix):
                    continue
                rel = entry.filename[len(prefix) :]
                if (
                    archive == zig
                    and "/" in rel
                    and not (
                        rel.startswith(
                            ("lib/c/", "lib/include/", "lib/compiler/", "lib/std/", "lib/compiler_rt/")
                        )
                        or (rel.startswith("lib/") and rel.count("/") == 1)
                    )
                ):
                    continue
                target = (dest / rel).resolve()
                if not target.is_relative_to(dest):
                    raise ValueError(entry.filename)
                unpack(z, entry, target)
    env = {
        k: os.environ[k]
        for k in (
            "SystemRoot",
            "WINDIR",
            "COMSPEC",
            "SystemDrive",
            "PROCESSOR_ARCHITECTURE",
            "NUMBER_OF_PROCESSORS",
        )
        if k in os.environ
    }
    env["PATH"] = os.pathsep.join([str(Path(env["SystemRoot"]) / "System32"), env["SystemRoot"]])
    env["LIBCAPSTONE_PATH"] = str(ref / "analysis-deps/capstone/lib")
    for key in (
        "USERPROFILE",
        "HOME",
        "TEMP",
        "TMP",
        "LOCALAPPDATA",
        "APPDATA",
        "ZIG_LOCAL_CACHE_DIR",
        "ZIG_GLOBAL_CACHE_DIR",
    ):
        path = root / "env" / key
        path.mkdir(parents=True)
        env[key] = str(path)
    (nx / "out/guard").mkdir(parents=True)
    before = ref / MEMBERS["lib/armeabi-v7a/libil2cpp.so"]
    records = []
    for rec in recipe["steps"]:
        name = rec["stage"]
        base = (
            nx / "out"
            if name in {"cg", "voice-banks", "item-guard", "sprite-guard"}
            else ref / "generated"
        )
        target = base / name / ("libil2cpp.cg-flip.so" if name == "cg" else "libil2cpp.so")
        args = []
        if name == "resources":
            args = ["--offline-root", str(ref), "--output-name", name]
        if name in {"dialog", "combat", "ui"}:
            args = ["--reference", str(ref), "--output", str(base / name)]
        script = nx / "tools" / rec["script"]
        print("Building", name, flush=True)
        parent = digest(before)
        if target.exists():
            raise FileExistsError(target)
        with (root / (name + ".log")).open("xb") as log:
            subprocess.run(
                [sys.executable, "-I", "-S", "-B", "-X", "utf8", script, *args],
                cwd=nx,
                env=env,
                stdout=log,
                stderr=subprocess.STDOUT,
                check=True,
            )
        verify(before, parent)
        verify(target, rec["sha256"])
        records.append({"stage": name, "sha256": digest(target), "bytes": target.stat().st_size})
        before = target
    check_original_paths(ref / MEMBERS["lib/armeabi-v7a/libil2cpp.so"], before)
    final = root / "libil2cpp.so"
    shutil.copyfile(before, final)
    verify(final, records[-1]["sha256"])
    (root / "result.json").write_text(json.dumps(records, indent=2), encoding="utf8")
    print("Experimental library only", final, digest(final))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for item in ("apk", "zig", "capstone", "work"):
        parser.add_argument("--" + item, type=Path, required=True)
    a = parser.parse_args()
    build(a.apk, a.zig, a.capstone, a.work)
