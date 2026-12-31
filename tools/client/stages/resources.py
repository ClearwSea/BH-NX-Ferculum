"""复用既有原版资源供应修复 / Reuse the pinned offline resource-only adapter.

Writes a new candidate in the offline project's designated generated-output area.
Does not modify its source, formal saves or deployed clients.
"""

import argparse
import hashlib
import json
from pathlib import Path
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--offline-root", type=Path, required=True)
p.add_argument("--output-name", required=True)
a = p.parse_args()
root = a.offline_root.resolve()
out = root / "generated" / a.output_name
if out.parent != root / "generated" or out.exists():
    raise SystemExit("Use a fresh named generated-output directory")
sys.path.insert(0, str(root))
import server19_arm_native as native
import server19_arm_resources as resources

image = native.ArmImage()
report = resources.install(image, out)
target = out / "libil2cpp.so"
image.save(target)
print(
    json.dumps(
        {
            "candidate": str(target),
            "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
            "scope": report["supplier_scope"],
            "formal_account_modified": False,
        },
        indent=2,
    )
)
