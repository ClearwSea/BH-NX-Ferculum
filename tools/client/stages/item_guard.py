"""Preserve unavailable sign-in rewards without dereferencing absent item data."""

import sys, json, hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT.parent / "support"
sys.path[:0] = [str(REF), str(REF / "analysis-deps")]
import server19_arm_native as n

OUT = ROOT / "out/item-guard"
OUT.mkdir(exist_ok=True)
SOURCE = ROOT / "out/voice-banks/libil2cpp.so"
SHA = "a3a1d8dc266363d6adf69e248623fe21629395546d49524a96681ad60eff831c"
im = n.ArmImage(SOURCE, SHA)
# Reward itself was checked before each block. Keep its count even if the
# original storage factory cannot construct an unavailable item; never invent it.
sites = [0x10C2350, 0x10C23FC, 0x10C24A8, 0x10C2554, 0x10C2600]
for slot, site in enumerate(sites):
    count_offset = 0x30 + 12 * slot
    original = (
        b"".join(
            n.word(x)
            for x in [0xE3500000, 0x15911000 | count_offset, 0x15801020, 0x15940014, 0x13500000]
        )
        + n.arm_branch(site + 20, 0x10C2630, cond="eq")
        + b"".join(n.word(x) for x in [0xE5900000 | count_offset, 0xE584001C, 0xE8BD8C70])
    )
    assert im.read(site, 36) == original
    replacement = b"".join(
        n.word(x)
        for x in [0xE3500000, 0xE5911000 | count_offset, 0x15801020, 0xE584101C, 0xE8BD8C70]
        + [0xE1A00000] * 4
    )
    im.patch(
        site, original, replacement, "Preserve reward quantity for missing item slot " + str(slot + 1)
    )
# Null item: use original count renderer; skip only item-specific detail/badges.
# UIUtil returns null for missing icon; the original sprite setter accepts null.
site = 0x10C184C
im.patch(
    site,
    n.arm_branch(site, 0x10C1FDC, cond="eq"),
    n.arm_branch(site, 0x10C1928, cond="eq"),
    "Missing item uses original quantity renderer",
)
# In-place edits: no new segments, relocation, unwind or other structural change.
data = bytes(im.data)
target = OUT / "libil2cpp.so"
target.write_bytes(data)
allowed = set()
for c in im.changes:
    off = im.va_to_offset(c["va"])
    allowed.update(range(off, off + len(bytes.fromhex(c["after"]))))
assert all(a == b or i in allowed for i, (a, b) in enumerate(zip(im.original, data)))
result = dict(
    source_sha256=SHA,
    sha256=hashlib.sha256(data).hexdigest(),
    patches=im.changes,
    sites=sites,
    loads=len(im.loads),
    bytes=len(data),
)
(OUT / "patch.json").write_text(json.dumps(result, indent=2))
print(json.dumps(result))
