"""Compose reviewed offline combat/UI repairs without Android deployment code.
Generated adapters preserve upstream patch bodies and exact preimage checks.
Only image creation/finalization is shared; no original project files are edited.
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

image = n.ArmImage(
    ref / "generated/dialog/libil2cpp.so",
    expected_sha256="ed7ed6de71aa2cd3422dac4be00d82a225501a728860528916c1808b4bb8fe91",
)
KEY = "Server19_MaxShieldValue"


# Adapted from server19_arm_shield_cap.py::build
def install_0(image):
    original = n.ArmImage()
    site = 6912888
    before = bytes.fromhex("008a80ee0b0a84ed0c0a84ed")
    assert image.read(site, 12) == before == original.read(site, 12)
    base = 11249840 + struct.unpack("<i", original.read(11249884, 4))[0]
    got = base + struct.unpack("<i", original.read(11249888, 4))[0]
    assert got == 54859392
    contains = 27453812
    text = (KEY + "\x00").encode()
    text_va = image.allocate_code("shield cap Special key", len(text), align_to=4)
    image.patch(text_va, bytes(len(text)), text, "Original dictionary parameter name")
    hook = image.allocate_code("tagged source shield clamp", 2048, unwind=n.unwind_for_push(16880, 40))
    c = n.ArmCode(hook)
    c.push(16895)
    c.emit(3979152130)
    c.emit(3796750352)
    c.load(5, 4, 16)
    c.emit(3813998592)
    c.branch("restore", cond="eq")
    module_base(c, 0)
    c.immediate(12, text_va)
    c.emit(3766485004)
    c.call(image.symbol("il2cpp_string_new"))
    c.mov(6, 0)
    c.mov(0, 5)
    c.mov(1, 6)
    c.immediate(2, 0)
    c.call(image.method(49382))
    c.emit(3813670912)
    c.branch("evaluate", cond="ne")
    c.load(7, 5, 96)
    c.emit(3814129664)
    c.branch("restore", cond="eq")
    c.load(7, 7, 24)
    c.emit(3814129664)
    c.branch("restore", cond="eq")
    module_base(c, 2)
    c.immediate(12, got)
    c.emit(3766624268)
    c.load(2, 2)
    c.load(2, 2)
    c.mov(0, 7)
    c.mov(1, 6)
    c.call(contains)
    c.emit(3813670912)
    c.branch("restore", cond="eq")
    c.label("evaluate")
    c.mov(0, 5)
    c.mov(1, 6)
    c.immediate(2, 0)
    c.call(image.method(49383))
    c.mov(3, 0)
    c.immediate(0, 0)
    c.load(1, 13, 16)
    c.immediate(2, 0)
    c.store(2, 13, 0)
    c.call(image.method(17449))
    c.store(0, 13, 16)
    c.label("restore")
    c.emit(3800944656)
    c.emit(3971812098)
    c.pop(16895)
    c.emit(before)
    jump(c, site + 12)
    code = c.finish()
    assert len(code) <= 2048
    image.patch(
        hook, bytes(len(code)), code, "Preserve original state; cap only explicitly tagged abilities"
    )
    image.patch(
        site,
        before,
        n.word(3852451840) + n.word(3767529484) + n.word(hook - site - 12),
        "Restore source Clamp before shield/maxShield initialization",
    )


install_0(image)


# Adapted from server19_arm_lock_acceleration.py::build
def install_1(image):
    before = bytes.fromhex("c08ab5ee10faf1ee0600001a")
    assert image.read(SITE, 12) == before
    texts = {}
    for name in (KEY, STATE):
        raw = (name + "\x00").encode()
        va = image.allocate_code(name, len(raw), align_to=4)
        image.patch(va, bytes(len(raw)), raw, "Original ability parameter name")
        texts[name] = va

    def string(c, key, reg):
        module_base(c, 0)
        c.immediate(12, texts[key])
        c.emit(3766485004)
        c.call(image.symbol("il2cpp_string_new"))
        c.mov(reg, 0)

    def push(c):
        c.push(16895)
        c.emit(3979152146)
        c.emit(3796750368)

    def pop(c):
        c.emit(3800944672)
        c.emit(3971812114)
        c.pop(16895)

    def guard(c, missing):
        c.load(4, 8, 16)
        c.emit(3813933056)
        c.branch(missing, cond="eq")
        string(c, KEY, 7)
        c.mov(0, 4)
        c.mov(1, 7)
        c.immediate(2, 0)
        c.call(image.method(49382))
        c.load(0, 4, 96)
        c.emit(3813670912)
        c.branch(missing, cond="eq")
        c.load(0, 0, 24)
        c.emit(3813670912)
        c.branch(missing, cond="eq")
        module_base(c, 2)
        c.immediate(12, 54859392)
        c.emit(3766624268)
        c.load(2, 2, 0)
        c.load(2, 2, 0)
        c.mov(1, 7)
        c.call(27453812)
        c.emit(3813670912)
        c.branch(missing, cond="eq")
        c.mov(0, 4)
        c.mov(1, 7)
        c.immediate(2, 0)
        c.call(image.method(49383))
        c.mov(6, 0)
        string(c, STATE, 5)

    def set_state(c, value_reg):
        c.store(value_reg, 13, 20)
        c.mov(0, 4)
        c.immediate(1, 0)
        c.call(image.method(49388))
        c.mov(0, 4)
        c.mov(1, 5)
        c.load(2, 13, 20)
        c.immediate(3, 0)
        c.call(image.method(49384))

    unwind = n.unwind_for_push(16880, 120)
    hook = image.allocate_code("source lock-forward acceleration Core", 4096, unwind=unwind)
    c = n.ArmCode(hook)
    push(c)
    guard(c, "unmarked")
    c.store(6, 13, 8)
    c.emit(3986491928)
    c.emit(4004842176)
    c.emit(4008835600)
    c.branch("reset", cond="ne")
    c.load(0, 13, 124)
    c.load(0, 0, 8, byte=True)
    c.emit(3813670912)
    c.branch("reset", cond="eq")
    c.load(0, 8, 36)
    c.load(0, 0, 28)
    c.store(0, 13, 16)
    c.mov(0, 4)
    c.mov(1, 5)
    c.immediate(2, 0)
    c.call(image.method(49383))
    c.store(0, 13, 12)
    c.immediate(0, 0)
    c.immediate(1, 0)
    c.call(image.method(18442))
    c.store(0, 13, 4)
    c.load(0, 8, 52)
    c.immediate(1, 0)
    c.call(image.method(61585))
    c.store(0, 13, 0)
    c.emit(3986491906)
    c.emit(3990686209)
    c.emit(3995077152)
    c.emit(3990686208)
    c.emit(3995077152)
    c.emit(3990686211)
    c.emit(3996125728)
    c.immediate(0, 0)
    c.load(1, 13, 16)
    c.emit(3994036752)
    c.immediate(3, 0)
    c.call(image.method(17431))
    set_state(c, 0)
    c.load(0, 13, 20)
    c.store(0, 13, 96)
    c.branch("marked")
    c.label("reset")
    c.immediate(0, 0)
    set_state(c, 0)
    c.label("marked")
    pop(c)
    jump(c, NEXT)
    c.label("unmarked")
    pop(c)
    c.emit(before[:8])
    c.branch("nonzero", cond="ne")
    jump(c, SITE + 12)
    c.label("nonzero")
    jump(c, NEXT)
    code = c.finish()
    image.patch(
        hook,
        bytes(len(code)),
        code,
        "min(defaultSpeed,currentSpeed+acceleration*deltaTime*entityTimeScale); reset on other motion/input",
    )
    image.patch(
        SITE,
        before,
        n.word(3852451840) + n.word(3767529484) + n.word(hook - SITE - 12),
        "Opt-in original lock-forward speed ramp",
    )
    entry = image.method(48536)
    old = image.read(entry, 12)
    assert old.hex() == "30482de908b08de20040a0e1"
    added = image.allocate_code(
        "reset tagged acceleration state on actual mixin OnAdded", 2048, unwind=unwind
    )
    c = n.ArmCode(added)
    push(c)
    c.mov(8, 0)
    guard(c, "resume")
    c.immediate(0, 0)
    set_state(c, 0)
    c.label("resume")
    pop(c)
    c.emit(old)
    jump(c, entry + 12)
    body = c.finish()
    image.patch(
        added,
        bytes(len(body)),
        body,
        "Use original ActorAbility override map lifecycle, no external object cache",
    )
    image.patch(
        entry,
        old,
        n.word(3852451840) + n.word(3767529484) + n.word(added - entry - 12),
        "Reset the marked state before original OnAdded",
    )


KEY = "Server19_DefaultAcceleration"
STATE = "Server19_LockForwardCurrentSpeed"
SITE = 0x92FEE0
NEXT = 0x92FF08
install_1(image)


# Adapted from server19_arm_face_prewarm.py::build
def install_2(image):
    im = image
    assert im.field_offset("MoleMole.AtlasMatInfoProvider", "items") == 20
    hook = im.method(82598)
    before = im.read(hook, 12)
    assert before.hex() == "f04f2de91cb08de204d04de2"
    trampoline = im.allocate_code(
        "Original face provider fetch prologue", 32, unwind=n.unwind_for_push(20464, 4)
    )
    t = n.ArmCode(trampoline)
    t.emit(before)
    jump(t, hook + 12)
    code = t.finish()
    im.patch(trampoline, bytes(len(code)), code, "Replay original non-PC-relative prologue")
    wrapper = im.allocate_code(
        "Face atlas native texture prewarm", 256, unwind=n.unwind_for_push(16880, 24)
    )
    c = n.ArmCode(wrapper)
    c.push(16880)
    c.emit(3796750360)
    c.call(trampoline)
    c.mov(4, 0)
    c.emit(3813670912)
    c.branch("done", cond="eq")
    c.load(6, 4, 20)
    c.emit(3814064128)
    c.branch("done", cond="eq")
    c.load(6, 6, 12)
    c.immediate(5, 0)
    c.label("loop")
    c.emit(3780444166)
    c.branch("done", cond="hs")
    c.mov(0, 13)
    c.mov(1, 4)
    c.mov(2, 5)
    c.immediate(3, 0)
    c.call(im.method(82600))
    c.emit(3800387585)
    c.branch("loop")
    c.label("done")
    c.mov(0, 4)
    c.emit(3800944664)
    c.pop(33264)
    code = c.finish()
    im.patch(
        wrapper, bytes(len(code)), code, "Use original GetFaceMatInfo and its texture retention list"
    )
    im.patch(
        hook,
        before,
        n.word(3852451840) + n.word(3767529484) + n.word(wrapper - (hook + 12)),
        "Prewarm before native face provider is consumed",
    )


install_2(image)


# Adapted from server19_arm_extra_entry.py::build
def install_3(image):
    site = 21331644
    image.patch(
        21331600, n.word(3818930176), n.word(3818930177), "Default ordinary Extra entry visible"
    )
    image.patch(
        site,
        n.arm_branch(site, 21331676, cond="eq"),
        n.arm_branch(site, 21331668, cond="eq"),
        "Return visible for absent ShortStoryData",
    )
    image.patch(
        21331664, n.word(318783489), n.word(60833792), "Registered challenge chapter remains hidden"
    )


install_3(image)


# Adapted from server19_arm_extra_entry.py::build_map
def install_4(image):
    image.patch(
        16205112,
        n.arm_branch(16205112, 16205692, cond="eq"),
        n.arm_branch(16205112, 16205144, cond="eq"),
        "Skip challenge team reset only when no short-story data exists",
    )
    image.patch(
        16205164,
        n.word(3850653940),
        n.word(3850637556),
        "Initialize current map state independently of optional team reset",
    )


install_4(image)


# Adapted from server19_arm_extra_entry.py::build_widgets
def install_5(image):
    from server19_arm_resources import jump

    for site, old, target in (
        (16213884, 16215068, 16213896),
        (16215652, 16215700, 16215664),
        (16215016, 16215068, 16215028),
    ):
        image.patch(
            site,
            n.arm_branch(site, old, cond="eq"),
            n.arm_branch(site, target, cond="eq"),
            "Ordinary Extra chapter has no challenge mode",
        )
    site = 16215272
    hook = image.allocate_code("Short-story entry eligibility", 256, unwind=n.unwind_for_push(19568))
    before = n.word(3851681832) + n.word(3813670912) + n.arm_branch(16215280, 16215700, cond="eq")
    c = n.ArmCode(hook)
    c.mov(0, 4)
    c.call(16184672)
    c.emit(3813670912)
    c.emit(3818938368)
    c.emit(329277441)
    c.load(0, 4, 40)
    c.emit(3813670912)
    c.branch("null", cond="eq")
    jump(c, 16215284)
    c.label("null")
    jump(c, 16215700)
    raw2 = c.finish()
    image.patch(hook, bytes(len(raw2)), raw2, "Preserve canvas-null error path")
    image.patch(
        site,
        before,
        n.word(3852451840) + n.word(3767529484) + n.word(hook - site - 12),
        "Resolve whether short-story controls apply",
    )
    for address in (16215388, 16215516):
        image.patch(
            address,
            n.word(3818917889),
            n.word(3785363462),
            "Only show short-story buttons for registered chapters",
        )


install_5(image)

path = out / "libil2cpp.so"
image.save(path)
verified = n.ArmImage(path, expected_sha256=None)
assert not any(p[0] == 1 and p[6] & 3 == 3 for p in verified.program_headers)
sources = [
    {
        "file": "server19_arm_shield_cap.py",
        "function": "build",
        "sha256": "b5f6f5accb54c7794a7b136c47acf5d27c00df636b38746d64455a0a4ff2961f",
    },
    {
        "file": "server19_arm_lock_acceleration.py",
        "function": "build",
        "sha256": "beabd21094068d341e73684e52e5f980022c29edd9a645557682b611a14ee4e7",
    },
    {
        "file": "server19_arm_face_prewarm.py",
        "function": "build",
        "sha256": "087d8e6cca519e94d4796b76c760fc438b9f1cd7548bd6b7ad050e51c4092d11",
    },
    {
        "file": "server19_arm_extra_entry.py",
        "function": "build",
        "sha256": "8bd7e96d67ef7682c8c615d60b07acffd40de2fde06e118c79ded793cd3e4a8c",
    },
    {
        "file": "server19_arm_extra_entry.py",
        "function": "build_map",
        "sha256": "8bd7e96d67ef7682c8c615d60b07acffd40de2fde06e118c79ded793cd3e4a8c",
    },
    {
        "file": "server19_arm_extra_entry.py",
        "function": "build_widgets",
        "sha256": "8bd7e96d67ef7682c8c615d60b07acffd40de2fde06e118c79ded793cd3e4a8c",
    },
]
report = {
    "source_sha256": image.source_sha256,
    "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    "sources": sources,
    "changes": image.changes,
    "scope": "dialog + shield cap + lock acceleration + face prewarm + ordinary Extra entry/map/widgets; no Fuka/Android network",
}
(out / "components.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
print(report["sha256"])
