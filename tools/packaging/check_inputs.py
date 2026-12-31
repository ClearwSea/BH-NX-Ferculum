"""Offline checks for the standalone local profile. Never execute supplied backend code."""

import argparse
import ast
import hashlib
import json
from pathlib import Path
import struct

ROOT = Path(__file__).resolve().parents[2]
HOST = ROOT / "references/bh3-1.9/python-server-host"
HISTORICAL = "3c47c6774dcceee5d54b4cdcc6c2d4eb3f0da87cbbf8d0b0ee08a5729023b867"
MUTABLE = {
    "server-stage3/data/account.json",
    "server-stage3/data/nx-stage3-owned.json",
    "player-prefs.bin",
    "controller-map.txt",
    "auto-login.txt",
}
REQUIRED = (
    "server.txt",
    "server-stage3/nx_server.py",
    "server-stage3/nx_boot_profile.py",
    "server-stage3/nx_backend.py",
    "python/stdlib/encodings/__init__.py",
    "python/numpy/__init__.py",
    "sdcard/bh3-server19-baked/_baked/stringmap.txt",
    "sdcard/bh3-server19-baked/metaconfig.txt",
    "sdcard/bh3-server19-audio/server19_story_voice.bnk",
)
DIRECTORIES = (
    "python/runtime",
    "sdcard/bh3-server19-resources",
    "sdcard/bh3-server19-metadata",
    "Video",
)


def sha(path):
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def inventory(root):
    if not root.is_dir() or root.is_symlink() or getattr(root, "is_junction", lambda: False)():
        raise ValueError("Expected a regular payload directory")
    seen = set()
    result = {}
    for p in sorted(root.rglob("*")):
        name = p.relative_to(root).as_posix()
        if p.is_symlink() or getattr(p, "is_junction", lambda: False)():
            raise ValueError("Link in payload: " + name)
        if name.casefold() in seen:
            raise ValueError("Case collision: " + name)
        seen.add(name.casefold())
        if p.is_dir():
            continue
        if (
            not p.is_file()
            or len(name.encode()) > 350
            or ":" in name
            or "\\" in name
            or any(ord(c) < 32 for c in name)
        ):
            raise ValueError("Unsupported path: " + name)
        result[name] = (p.stat().st_size, sha(p))
    if not result:
        raise ValueError("Empty payload")
    return result


def arm_info(file):
    with file.open("rb") as f:
        h = f.read(52)
        if len(h) != 52 or h[:6] != b"\x7fELF\x01\x01" or struct.unpack_from("<HH", h, 16) != (3, 40):
            raise ValueError("expected a little-endian ARM32 ELF shared object")
        offset = struct.unpack_from("<I", h, 28)[0]
        size, count = struct.unpack_from("<HH", h, 42)
        if size != 32 or not 1 <= count <= 32:
            raise ValueError(f"program header count {count} (limit 32), size {size}")
        f.seek(offset)
        entries = f.read(size * count)
        if len(entries) != size * count:
            raise ValueError("truncated program headers")
        loads = [e for e in struct.iter_unpack("<8I", entries) if e[0] == 1]
        if not 1 <= len(loads) <= 16:
            raise ValueError("unsupported PT_LOAD count")
        if any(e[1] + e[4] > file.stat().st_size or e[4] > e[5] for e in loads):
            raise ValueError("invalid PT_LOAD bounds")
        return count, len(loads)


def check_payload(root, records, seeds):
    recipe = json.loads((ROOT / "tools/client/recipe.json").read_text(encoding="utf8"))
    hashes = {"game.apk": recipe["apk"], **recipe["libraries"]}
    allowed = {HISTORICAL: "historical-private-layout", recipe["steps"][-1]["sha256"]: "experimental"}
    errors = []
    profile = None
    for name in (*REQUIRED, *hashes, "libil2cpp.so"):
        if not records.get(name, (0,))[0]:
            errors.append("missing or empty: " + name)
            continue
        path = root / name
        digest = records[name][1]
        if name.endswith(".so"):
            try:
                arm_info(path)
            except ValueError as e:
                errors.append(f"{name}: {e}")
        if name == "libil2cpp.so":
            profile = allowed.get(digest)
            if profile is None:
                errors.append(f"{name}: unsupported {digest}. Generate with tools/client/build.py")
        if name in hashes and digest != hashes[name]:
            errors.append(f"{name}: expected {hashes[name]}, got {digest}")
    for directory in DIRECTORIES:
        if not any(k.startswith(directory + "/") and row[0] for k, row in records.items()):
            errors.append("missing runtime content: " + directory)
    for name in sorted(MUTABLE.intersection(records) - set(seeds)):
        errors.append("must be initialize-only (S): " + name)
    if "server.txt" in records and (root / "server.txt").read_bytes().split()[:1] != [b"local"]:
        errors.append("server.txt: this packaging profile requires local")
    backend = root / "server-stage3/nx_backend.py"
    if backend.is_file():
        try:
            data = backend.read_text(encoding="utf-8-sig")
            tree = ast.parse(data, filename=backend.name)
            demo = ast.parse((HOST / "nx_backend.example.py").read_text(encoding="utf8"))
            if ast.dump(tree) == ast.dump(demo) or not any(
                isinstance(f, ast.FunctionDef) and f.name == "configure" for f in tree.body
            ):
                errors.append(
                    "provide a real nx_backend.configure(runtime, data), not the HTTP demonstration"
                )
        except (SyntaxError, UnicodeError) as exc:
            errors.append("nx_backend.py: " + str(exc))
    if errors:
        raise ValueError("Local profile preflight failed\n- " + "\n- ".join(errors))
    return profile


def verify_tree(root, *, full=False):
    raw = (root / "manifest.tsv").read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    if (root / "package.id").read_bytes() not in (identity.encode(), identity.encode() + b"\n"):
        raise ValueError("Package ID differs from manifest")
    actual = inventory(root / "payload")
    seen = set()
    seeds = set()
    for row in raw.decode("utf8").splitlines():
        mode, size, digest, name = row.split("\t")
        if mode not in ("R", "S") or name in seen or actual.get(name) != (int(size), digest):
            raise ValueError("Invalid or mismatched manifest entry: " + name)
        seen.add(name)
        if mode == "S":
            seeds.add(name)
    if seen != set(actual):
        raise ValueError("Unlisted payload content")
    if full:
        check_payload(root / "payload", actual, seeds)
    return len(actual)


def check_program(exefs, root, title):
    from inspect_exefs import inspect

    identity = (root / "package.id").read_text(encoding="ascii").strip()
    result = inspect(exefs, ident=identity)
    if result["address_space"] != 2 or int(result["title_id"], 16) != title:
        raise ValueError("Wrong program ID or address space. Rebuild ExeFS with matching NPDM.")
    return identity


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--romfs", type=Path, required=True)
    parser.add_argument("--exefs", type=Path)
    parser.add_argument("--title-id", type=lambda s: int(s, 16), default=0x01000C4015030000)
    args = parser.parse_args()
    count = verify_tree(args.romfs, full=True)
    if args.exefs:
        check_program(args.exefs, args.romfs, args.title_id)
    print("Static input checks passed:", count, "files. Backend behavior and hardware not tested.")
