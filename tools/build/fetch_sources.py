"""Fetch the eight source archives listed in the checked-in build lock."""

import argparse
import hashlib
import json
from pathlib import Path
import shutil
import tempfile
import urllib.request

ROOT = Path(__file__).resolve().parents[2]


def fetch(dest):
    sources = json.loads((ROOT / "manifests/source-urls.json").read_text(encoding="utf8"))
    dest.mkdir(parents=True, exist_ok=True)
    for line in (ROOT / "manifests/sources.sha256").read_text(encoding="ascii").splitlines():
        wanted, name = line.split()
        path = dest / name
        if not path.exists():
            with tempfile.TemporaryDirectory(dir=dest) as work:
                part = Path(work) / name
                with (
                    urllib.request.urlopen(sources[name], timeout=180) as response,
                    part.open("xb") as out,
                ):
                    shutil.copyfileobj(response, out)
                with part.open("rb") as f:
                    if hashlib.file_digest(f, "sha256").hexdigest() != wanted:
                        raise ValueError("Downloaded archive does not match lock: " + name)
                part.rename(path)
        with path.open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != wanted:
                raise ValueError("Existing archive does not match lock: " + name)
        print("Verified", name, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    fetch(parser.parse_args().directory)
