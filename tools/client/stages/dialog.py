"""Reuse accepted GeneralDialogContext deferral on the offline resource library.
No device/save operations. Audio hooks deliberately remain a later batch.
"""

import argparse, sys, json, hashlib, struct
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--reference", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
ref = a.reference.resolve()
out = a.output.resolve()
out.mkdir(parents=True, exist_ok=True)
sys.path[:0] = [str(ref / "analysis-deps"), str(ref)]
import server19_arm_native as n
from server19_arm_resources import module_base, jump
from server19_arm_story_presentation import add_rw_page

image = n.ArmImage(
    ref / "generated/resources/libil2cpp.so",
    expected_sha256="b99a13f7fa28c46cc7a06b1009871957f5b4c27a373a42182418f31012abcf6e",
)
assert image.field_offset("MoleMole.MainUIManager", "<SceneCanvas>k__BackingField") == 0x50
state_va = n.align(image.append_va + 0x1000000)
originals = n.ArmImage()


def state(c, reg=4):
    module_base(c, reg)
    c.immediate(12, state_va)
    c.emit(0xE080000C | (reg << 16) | (reg << 12))


def text(value):
    raw = value.encode() + b"\0"
    va = image.allocate_code("text " + value, len(raw), align_to=4)
    image.patch(va, bytes(len(raw)), raw, "Read-only log/path literal")
    return va


def string(c, va):
    module_base(c, 0)
    c.immediate(12, va)
    c.emit(0xE080000C)
    c.call(image.symbol("il2cpp_string_new"))


def log(c, va):
    string(c, va)
    c.mov(1, 0)
    c.immediate(0, 0)
    c.immediate(2, 0)
    c.call(image.method(18021))


queued = text("BH3ARM_UI_DEFER queued GeneralDialogContext")
replayed = text("BH3ARM_UI_DEFER replayed GeneralDialogContext")


entry = image.method(66343)
before = image.read(entry, 12)
assert before == originals.read(entry, 12)
previous = image.allocate_code("ShowDialog original prologue", 64, unwind=1)
t = n.ArmCode(previous)
t.emit(before)
jump(t, entry + 12)
raw = t.finish()
image.patch(previous, bytes(len(raw)), raw, "Original ShowDialog continuation")
u = next(r for r in originals.exidx if r["function_va"] == entry)
image.unwinds = [r for r in image.unwinds if r[0] != previous]
if u["extab_va"] is None:
    image.register_unwind(previous, u["descriptor"])
else:
    image.register_unwind_external(previous, u["extab_va"])
frame = n.unwind_for_push(0x41F0, 24)  # r0..r8,lr +8 locals =48 bytes
hook = image.allocate_code("defer only evidenced GeneralDialogContext", 2048, unwind=frame)
c = n.ArmCode(hook)
c.push(0x41FF)
c.emit(0xE24DD008)
c.emit(0xE3500000)
c.branch("original", cond="eq")
c.load(2, 0, 0x50)
c.emit(0xE3520000)
c.branch("original", cond="ne")
c.emit(0xE3510000)
c.branch("original", cond="eq")
c.mov(0, 1)
c.call(image.symbol("il2cpp_object_get_class"))
c.call(image.symbol("il2cpp_class_get_name"))
c.mov(6, 0)
c.emit(0xE3560000)
c.branch("original", cond="eq")
for index, byte in enumerate(b"GeneralDialogContext\0"):
    c.load(0, 6, index, byte=True)
    c.emit(0xE3500000 | byte)
    c.branch("original", cond="ne")
state(c)
c.emit(0xE2845040)
c.immediate(6, 8)
c.label("slot")
c.load(0, 5, 0)
c.emit(0xE3500000)
c.branch("found", cond="eq")
c.emit(0xE2855010)
c.emit(0xE2566001)
c.branch("slot", cond="ne")
c.branch("original")
c.label("found")
c.load(0, 13, 8)
c.immediate(1, 0)
c.call(image.symbol("il2cpp_gchandle_new"))
c.store(0, 5, 0)
c.load(0, 13, 12)
c.immediate(1, 0)
c.call(image.symbol("il2cpp_gchandle_new"))
c.store(0, 5, 4)
c.load(0, 13, 16)
c.store(0, 5, 8)
c.load(0, 13, 20)
c.store(0, 5, 12)
log(c, queued)
c.emit(0xE28DD008)
c.pop(0x81FF)
c.label("original")
c.emit(0xE28DD008)
c.pop(0x41FF)
jump(c, previous)
code = c.finish()
assert len(code) <= 2048
image.patch(
    hook, bytes(len(code)), code, "Root context until original canvas is ready; no UI suppression"
)
image.patch(
    entry,
    before,
    n.word(0xE59FC000) + n.word(0xE08FF00C) + n.word(hook - entry - 12),
    "Only defer GeneralDialogContext when SceneCanvas pointer is null",
)

mid = 66338
entry = image.method(mid)
before = image.read(entry, 12)
assert before == originals.read(originals.method(mid), 12)
trampoline = image.allocate_code("SetMainCanvas original prologue", 64, unwind=1)
t = n.ArmCode(trampoline)
t.emit(before)
jump(t, entry + 12)
raw = t.finish()
image.patch(trampoline, bytes(len(raw)), raw, "Original canvas initialization continuation")
# At the relocated prologue, use the original function's unwind descriptor.
old_unwind = next(r for r in originals.exidx if r["function_va"] == originals.method(mid))
image.unwinds = [r for r in image.unwinds if r[0] != trampoline]
if old_unwind["extab_va"] is None:
    image.register_unwind(trampoline, old_unwind["descriptor"])
else:
    image.register_unwind_external(trampoline, old_unwind["extab_va"])
hook = image.allocate_code("replay after original SetMainCanvas completes", 2048, unwind=frame)
c = n.ArmCode(hook)
c.push(0x41FF)
c.emit(0xE24DD008)
c.call(trampoline)
c.load(4, 13, 8)
c.load(0, 4, 0x50)
c.emit(0xE3500000)
c.branch("done", cond="eq")
state(c, 5)
c.emit(0xE2855040)
c.immediate(6, 8)
c.label("next")
c.load(7, 5, 0)
c.emit(0xE3570000)
c.branch("advance", cond="eq")
c.mov(0, 7)
c.call(image.symbol("il2cpp_gchandle_get_target"))
c.emit(0xE1500004)
c.branch("advance", cond="ne")
c.load(8, 5, 4)
c.mov(0, 8)
c.call(image.symbol("il2cpp_gchandle_get_target"))
c.mov(1, 0)
c.mov(0, 4)
c.load(2, 5, 8)
c.load(3, 5, 12)
c.immediate(12, 0)
c.store(12, 5, 0)
c.store(12, 5, 4)
c.call(image.method(66343))
c.mov(0, 7)
c.call(image.symbol("il2cpp_gchandle_free"))
c.mov(0, 8)
c.call(image.symbol("il2cpp_gchandle_free"))
log(c, replayed)
c.label("advance")
c.emit(0xE2855010)
c.emit(0xE2566001)
c.branch("next", cond="ne")
c.label("done")
c.emit(0xE28DD008)
c.pop(0x81FF)
code = c.finish()
image.patch(
    hook, bytes(len(code)), code, "Run original dialog/callbacks after actual canvas initialization"
)
image.patch(
    entry,
    before,
    n.word(0xE59FC000) + n.word(0xE08FF00C) + n.word(hook - entry - 12),
    "Preserve original SetMainCanvas, then drain bounded matching-manager queue",
)

path = out / "libil2cpp.so"
image.save(path)
rw = add_rw_page(path, state_va)
verified = n.ArmImage(path, expected_sha256=None)
assert any(p[0] == 1 and p[2] == state_va and p[6] == 6 for p in verified.program_headers)
assert not any(p[0] == 1 and p[6] & 3 == 3 for p in verified.program_headers)
report = {
    "source_sha256": image.source_sha256,
    "output_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    "extra_rw_segment": rw,
    "changes": image.changes,
    "scope": "GeneralDialogContext only, null SceneCanvas only, original replay after SetMainCanvas",
}
(path.parent / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(report["output_sha256"])
