"""Validate program identity, ARM wrappers and the three marker branches offline."""

import argparse
import json
from pathlib import Path
from check_entry_flow import check_wrappers
from inspect_exefs import inspect


def check(elf, exefs, package_id, title_id):
    identity = package_id.read_text(encoding="ascii").strip()
    report = inspect(exefs, elf, identity, cpu=True)
    report["entry_cases"] = check_wrappers(elf, exefs, title_id)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--exefs", type=Path, required=True)
    parser.add_argument("--package-id", type=Path, required=True)
    parser.add_argument("--title-id", type=lambda x: int(x, 16), default=0x01000C4015030000)
    args = parser.parse_args()
    print(json.dumps(check(args.elf, args.exefs, args.package_id, args.title_id), indent=2))
