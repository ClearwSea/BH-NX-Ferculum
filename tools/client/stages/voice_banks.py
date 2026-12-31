"""Install external audio bank loading only."""

import hashlib, json, struct, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT.parent / "support"
sys.path[:0] = [str(REF), str(REF / "analysis-deps")]
import server19_arm_native as n
from server19_arm_resources import module_base, jump
from server19_arm_story_presentation import add_rw_page

OUT = ROOT / "out/voice-banks"
SOURCE = ROOT / "out/cg/libil2cpp.cg-flip.so"
SHA = "fc518eb3e01eeeec49b3705bcce8413de7cd504c36b34c3ff980682a6e838a71"

OUT.mkdir(parents=True, exist_ok=True)
assert not (OUT / "libil2cpp.so").exists()
image = n.ArmImage(SOURCE, SHA)
# Compose the accepted native bank-loading behavior with all three event families.
# Existing NX playing-ID capture and exit-only StopPlayingID hooks are untouched.
state_va = n.align(image.append_va + 0x1000000)


def state(c):
    module_base(c, 4)
    c.immediate(12, state_va)
    c.emit(0xE084400C)


def literal(value):
    raw = value.encode() + b"\0"
    va = image.allocate_code(value, len(raw), align_to=4)
    image.patch(va, bytes(len(raw)), raw, "External bank path/name")
    return va


def string(c, va):
    module_base(c, 0)
    c.immediate(12, va)
    c.emit(0xE080000C)
    c.call(image.symbol("il2cpp_string_new"))


bank_path = literal("/sdcard/bh3-server19-audio/")
bank_name = literal("server19_story_voice.bnk")
entry = image.method(66659)
before = image.read(entry, 12)
assert before == n.ArmImage().read(entry, 12)
frame = n.unwind_for_push(0x41F0, 24)
hook = image.allocate_code("NX story weekly extra bank loader", 2048, unwind=frame)
c = n.ArmCode(hook)
c.push(0x41FF)
c.emit(0xE24DD008)
c.emit(0xE3510000)
c.branch("original", cond="eq")
prefixes = ("VO_Dialog_", "VO_Weekly_Dialog_", "VO_Extra_Dialog_")
for i, prefix in enumerate(prefixes):
    c.load(0, 1, 8)
    c.immediate(2, len(prefix))
    c.emit(0xE1500002)
    c.branch("next" + str(i), cond="lt")
    raw = prefix.encode("utf-16le")
    for off in range(0, len(raw), 4):
        part = raw[off : off + 4]
        offset = 12 + off
        if len(part) == 4:
            c.load(0, 1, offset)
        else:
            c.emit(0xE1D100B0 | ((offset & 0xF0) << 4) | (offset & 15))
        c.immediate(2, int.from_bytes(part, "little"))
        c.emit(0xE1500002)
        c.branch("next" + str(i), cond="ne")
    c.branch("load")
    c.label("next" + str(i))
c.branch("original")
c.label("load")
state(c)
c.load(0, 4, 16)
c.emit(0xE3500000)
c.branch("original", cond="ne")
c.immediate(0, 2)
c.store(0, 4, 16)
string(c, bank_path)
c.mov(1, 0)
c.immediate(0, 0)
c.immediate(2, 0)
c.call(image.method(44877))
string(c, bank_name)
c.mov(1, 0)
c.immediate(0, 0)
c.store(0, 13, 0)
c.emit(0xE28D3004)
c.immediate(2, 0xFFFFFFFF)
c.call(image.method(44723))
c.emit(0xE3500001)
c.branch("original", cond="ne")
c.immediate(0, 1)
c.store(0, 4, 16)
c.label("original")
c.emit(0xE28DD008)
c.pop(0x41FF)
replay = c.pc
c.emit(before)
jump(c, entry + 12)
raw = c.finish()
image.patch(
    hook, bytes(len(raw)), raw, "Accepted AddBasePath/LoadBank; original Post and arguments retained"
)
image.patch(
    entry,
    before,
    n.word(0xE59FC000) + n.word(0xE08FF00C) + n.word(hook - entry - 12),
    "Supply external bank for three story families",
)
# Restore original function unwind at the replayed prologue boundary.
u = next(x for x in image.exidx if x["function_va"] == entry)
if u["extab_va"] is None:
    image.register_unwind(replay, u["descriptor"])
else:
    image.register_unwind_external(replay, u["extab_va"])
image.finalize()
(OUT / "libil2cpp.so").write_bytes(image.data)
(OUT / "native-manifest.json").write_text(json.dumps(image.manifest(), indent=2), encoding="utf-8")
rw = add_rw_page(OUT / "libil2cpp.so", state_va)
verified = n.ArmImage(OUT / "libil2cpp.so", None)
assert len(verified.loads) <= 16
assert not any(p[6] & 3 == 3 for p in verified.loads)
r = dict(
    source_sha256=SHA,
    sha256=hashlib.sha256((OUT / "libil2cpp.so").read_bytes()).hexdigest(),
    voice=dict(
        entry=entry,
        hook=hook,
        replay=replay,
        state_va=state_va,
        prefixes=prefixes,
        path="/sdcard/bh3-server19-audio/",
    ),
    rw=rw,
    load_segments=len(verified.loads),
    human_acceptance="pending",
)
(OUT / "migration.json").write_text(json.dumps(r, indent=2), encoding="utf-8")
print("BUILT", r["sha256"], "load segments", r["load_segments"])
