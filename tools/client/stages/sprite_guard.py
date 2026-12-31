"""Fix the downstream null-path crash; use Image.sprite=null explicitly."""

import sys, json, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT.parent / "support"
sys.path[:0] = [str(REF), str(REF / "analysis-deps")]
import server19_arm_native as n

O = ROOT / "out/sprite-guard"
O.mkdir(exist_ok=True)
S = ROOT / "out/item-guard/libil2cpp.so"
SHA = "d8d29d5ea7d682e806f4b740dff998966044b37df85f09fc91109c4d9863cb53"
im = n.ArmImage(S, SHA)
# Use only verified unreachable padding following unconditional return from v1.
a, b, c = 0x10C2364, 0x10C2410, 0x10C24BC
blocks = {
    a: n.word(0xE3520000)
    + n.arm_branch(a + 4, 0x163D86C, cond="ne")
    + n.arm_branch(a + 8, b)
    + n.word(0xE1A00000),
    b: n.word(0xE3510000) + n.word(0x012FFF1E) + n.word(0xE1A00001) + n.arm_branch(b + 12, c),
    c: n.word(0xE3A01000)
    + n.word(0xE3A02000)
    + n.arm_branch(c + 8, im.method(29311))
    + n.word(0xE1A00000),
}
for va, data in blocks.items():
    im.patch(va, n.word(0xE1A00000) * 4, data, "Null-path sprite adapter in unreachable v1 padding")
site = 0x10C1754
im.patch(
    site,
    n.arm_branch(site, 0x163D86C, link=True),
    n.arm_branch(site, a, link=True),
    "Sign-in null icon bypasses string-path loader",
)
data = bytes(im.data)
(O / "libil2cpp.so").write_bytes(data)
allowed = {i for p in im.changes for i in range(p["offset"], p["offset"] + p["size"])}
assert all(x == y or i in allowed for i, (x, y) in enumerate(zip(im.original, data)))
r = dict(
    source_sha256=SHA,
    sha256=hashlib.sha256(data).hexdigest(),
    patches=im.changes,
    helper=a,
    safe_set=0x163D86C,
    set_sprite=im.method(29311),
    bytes=len(data),
)
(O / "patch.json").write_text(json.dumps(r, indent=2))
print(r["sha256"])
