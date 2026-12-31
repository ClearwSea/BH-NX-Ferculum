"""Hash an external payload and generate the matching program resource identity."""

import argparse
import hashlib
from pathlib import Path

import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "packaging"))
from check_inputs import check_payload, inventory, MUTABLE


def prepare(romfs, header, seeds, local=False):
    payload = romfs / "payload"
    records = inventory(payload)
    if local:
        seeds = seeds.union(MUTABLE.intersection(records))
        check_payload(payload, records, seeds)
    rows = [
        f"{'S' if n in seeds else 'R'}\t{size}\t{digest}\t{n}\n"
        for n, (size, digest) in records.items()
    ]
    seen = set(records)
    if not rows or not seeds <= seen:
        raise ValueError("Empty payload or missing seed path")
    raw = "".join(rows).encode("utf-8")
    identity = hashlib.sha256(raw).hexdigest()
    if header.is_relative_to(payload):
        raise ValueError("Header must be outside the payload")
    for p, data in [
        (romfs / "manifest.tsv", raw),
        (romfs / "package.id", (identity + "\n").encode()),
        (
            header,
            ('/* Generated resource identity. */\n#define M3_PACKAGE_ID "' + identity + '"\n').encode(),
        ),
    ]:
        with p.open("xb") as f:
            f.write(data)
    print("Package ID:", identity, "files:", len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--romfs", type=lambda s: Path(s).resolve(), required=True)
    p.add_argument("--header", type=lambda s: Path(s).resolve(), required=True)
    p.add_argument(
        "--seed",
        action="append",
        default=[],
        help="Relative payload path initialized only when missing",
    )
    p.add_argument(
        "--local",
        action="store_true",
        help="Check standalone local profile and protect known user data",
    )
    a = p.parse_args()
    prepare(a.romfs, a.header, set(a.seed), a.local)
