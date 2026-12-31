"""Prepare scoped story voice stop/seek hooks for the accepted NS library."""

import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REFERENCE = ROOT.parent / "support"
sys.path[:0] = [str(REFERENCE), str(REFERENCE / "analysis-deps")]
import server19_arm_native as arm
from server19_arm_resources import jump, module_base
from server19_arm_story_presentation import add_rw_page

SOURCE = REFERENCE / "generated/weather-guard/libil2cpp.so"
SOURCE_SHA = "0d50fec9b7b9bb792b1575d3fd713350ee74b86e41919a2a1719c27eece1aace"
DIAG = CAPTURE_POST_OBJECT = False
OUTPUT = REFERENCE / "generated/voice/libil2cpp.so"
POST_SITE = 0x1642DC4
STOP_METHOD = 44713
SEEK_METHOD = 44692
HASH_METHOD = 44663
STOP_LIFECYCLE = (79059, 79067, 79068, 79051, 62467)
NEXT_CHAT = 79062
PREFIXES = ("VO_Dialog_", "VO_Weekly_Dialog_", "VO_Extra_Dialog_")


def main():
    image = arm.ArmImage(SOURCE, expected_sha256=SOURCE_SHA)
    original = arm.ArmImage()
    state_va = arm.align(image.append_va + 0x1000000)

    def state(code, reg):
        module_base(code, reg)
        code.immediate(12, state_va)
        code.emit(0xE080000C | (reg << 16) | (reg << 12))

    # The original Post has just returned its playing ID in r0, with the
    # event name in r4. Capture only the three known story event families.
    before = image.read(POST_SITE, 12)
    expected = (
        arm.word(0xE1A06000)
        + arm.word(0xE3560000)
        + arm.arm_branch(POST_SITE + 8, 0x1642DE8, cond="ne")
    )
    if before != expected or before != original.read(POST_SITE, 12):
        raise ValueError("Original Wwise Post return site changed")
    capture = image.allocate_code(
        "capture story voice playing ID", 2048, unwind=arm.unwind_for_push(0x41F0, 16)
    )
    c = arm.ArmCode(capture)
    c.push(0x41FF)
    c.emit(0xE3500000)
    c.branch("restore", cond="eq")
    c.emit(0xE3540000)
    c.branch("restore", cond="eq")
    for index, prefix in enumerate(PREFIXES):
        c.load(0, 4, 8)
        c.immediate(1, len(prefix))
        c.emit(0xE1500001)
        c.branch(f"next{index}", cond="lt")
        raw = prefix.encode("utf-16le")
        for off in range(0, len(raw), 4):
            part = raw[off : off + 4]
            offset = 12 + off
            if len(part) == 4:
                c.load(0, 4, offset)
            else:
                c.emit(0xE1D400B0 | ((offset & 0xF0) << 4) | (offset & 15))
            c.immediate(1, int.from_bytes(part, "little"))
            c.emit(0xE1500001)
            c.branch(f"next{index}", cond="ne")
        state(c, 5)
        c.load(0, 13, 0)
        c.store(0, 5, 0)
        if CAPTURE_POST_OBJECT:
            c.store(8, 5, 4)
        c.branch("restore")
        c.label(f"next{index}")
    c.label("restore")
    c.pop(0x41FF)
    c.mov(6, 0)
    c.emit(0xE3560000)
    c.branch("nonzero", cond="ne")
    jump(c, POST_SITE + 12)
    c.label("nonzero")
    jump(c, 0x1642DE8)
    raw = c.finish()
    image.patch(capture, bytes(len(raw)), raw, "Capture only successful story playing IDs")
    image.patch(
        POST_SITE,
        before,
        arm.word(0xE59FC000) + arm.word(0xE08FF00C) + arm.word(capture - POST_SITE - 12),
        "Capture story ID after original Post; preserve return branches",
    )

    stop = image.allocate_code(
        "stop captured story playing ID only", 256, unwind=arm.unwind_for_push(0x4010)
    )
    c = arm.ArmCode(stop)
    c.push(0x4010)
    state(c, 4)
    c.load(0, 4, 0)
    c.emit(0xE3500000)
    c.branch("done", cond="eq")
    c.mov(1, 0)
    c.immediate(0, 0)
    c.store(0, 4, 0)
    c.immediate(2, 0)
    c.call(image.method(STOP_METHOD))
    c.label("done")
    c.pop(0x8010)
    raw = c.finish()
    image.patch(stop, bytes(len(raw)), raw, "StopPlayingID only; clear before callback")

    def diagnostic_literal(value):
        raw = value.encode() + b"\0"
        va = image.allocate_code(value, len(raw), align_to=4)
        image.patch(va, bytes(len(raw)), raw, "Seek result diagnostic literal")
        return va

    def diagnostic_log(code, va):
        module_base(code, 0)
        code.immediate(12, va)
        code.emit(0xE080000C)
        code.call(image.symbol("il2cpp_string_new"))
        code.mov(1, 0)
        code.immediate(0, 0)
        code.immediate(2, 0)
        code.call(image.method(18021))

    seek_ok = diagnostic_literal("BH3NX_SEEK_RESULT_1") if DIAG else None
    seek_other = diagnostic_literal("BH3NX_SEEK_RESULT_OTHER") if DIAG else None

    # Manual next page shares one audio event across several text pages. Seek
    # using the original positive per-page durations, never StopPlayingID.
    seek = image.allocate_code(
        "seek story voice to next authored page", 1536, unwind=arm.unwind_for_push(0x41F0, 16)
    )
    c = arm.ArmCode(seek)
    c.push(0x41F0)
    c.emit(0xE24DD010)
    c.mov(4, 0)
    c.emit(0xE3540000)
    c.branch("done", cond="eq")
    state(c, 5)
    if CAPTURE_POST_OBJECT:
        c.load(0, 5, 4)
        c.store(0, 13, 12)
    c.load(5, 5, 0)
    c.emit(0xE3550000)
    c.branch("done", cond="eq")
    c.load(6, 4, 0x48)
    c.emit(0xE3560001)
    c.branch("done", cond="lt")
    c.immediate(0, 1024)
    c.emit(0xE1560000)
    c.branch("done", cond="gt")
    c.load(0, 4, 0x4C)
    c.emit(0xE3500000)
    c.branch("done", cond="eq")
    c.load(7, 0, 0x18)
    c.emit(0xE3570000)
    c.branch("done", cond="eq")
    c.load(0, 7, 12)
    c.emit(0xE1560000)
    c.branch("done", cond="ge")
    c.load(7, 7, 8)
    c.emit(0xE3570000)
    c.branch("done", cond="eq")
    c.load(0, 7, 12)
    c.emit(0xE1560000)
    c.branch("done", cond="ge")
    c.emit(0xE2877010)
    c.immediate(8, 0)
    c.label("sum")
    c.emit(0xE4970004)
    c.emit(0xE3500000)
    c.branch("done", cond="eq")
    c.load(0, 0, 12)
    c.emit(0xE3500000)
    c.branch("done", cond="le")
    c.immediate(1, 0x45610000)
    c.emit(0xE1500001)
    c.branch("done", cond="ge")
    c.emit(0xEE008A10)
    c.emit(0xEE000A90)
    c.emit(0xEE300A20)
    c.emit(0xEE108A10)
    c.emit(0xE2566001)
    c.branch("sum", cond="ne")
    c.immediate(1, 0x45610000)
    c.emit(0xE1580001)
    c.branch("done", cond="ge")
    c.immediate(0, 0x447A0000)
    c.emit(0xEE000A90)
    c.emit(0xEE200A20)
    c.emit(0xEEBD0AC0)
    c.emit(0xEE108A10)
    c.load(0, 4, 0x4C)
    c.load(1, 0, 0x1C)
    c.emit(0xE3510000)
    c.branch("done", cond="eq")
    c.immediate(0, 0)
    c.immediate(2, 0)
    c.call(image.method(HASH_METHOD))
    c.emit(0xE3500000)
    c.branch("done", cond="eq")
    c.mov(1, 0)
    c.immediate(0, 0)
    if CAPTURE_POST_OBJECT:
        c.load(2, 13, 12)
    else:
        c.immediate(2, 0)
    c.mov(3, 8)
    c.immediate(12, 0)
    c.store(12, 13, 0)
    c.store(5, 13, 4)
    c.store(12, 13, 8)
    c.call(image.method(SEEK_METHOD))
    if DIAG:
        c.emit(0xE3500001)
        c.branch("seek_other", cond="ne")
        diagnostic_log(c, seek_ok)
        c.branch("done")
        c.label("seek_other")
        diagnostic_log(c, seek_other)
    c.label("done")
    c.emit(0xE28DD010)
    c.pop(0x81F0)
    raw = c.finish()
    image.patch(seek, bytes(len(raw)), raw, "Seek only when authored page timings and active ID exist")

    hooks = []
    for mid in (*STOP_LIFECYCLE, NEXT_CHAT):
        entry = image.method(mid)
        prologue = image.read(entry, 12)
        instructions = image.disasm(va=entry, size=12)
        if len(instructions) != 3 or any(
            "pc" in ins.op_str or ins.mnemonic in ("b", "bl", "blx") for ins in instructions
        ):
            raise ValueError(f"Non-relocatable prologue for {mid}")
        trampoline = image.allocate_code(f"original voice lifecycle {mid}", 32, unwind=1)
        c = arm.ArmCode(trampoline)
        c.emit(prologue)
        jump(c, entry + 12)
        raw = c.finish()
        image.patch(trampoline, bytes(len(raw)), raw, "Preserve original prologue")
        desc = next(row for row in image.exidx if row["function_va"] == entry)
        image.unwinds = [row for row in image.unwinds if row[0] != trampoline]
        if desc["extab_va"] is None:
            image.register_unwind(trampoline, desc["descriptor"])
        else:
            image.register_unwind_external(trampoline, desc["extab_va"])
        hook = image.allocate_code(
            f"voice lifecycle {mid}", 128, unwind=arm.unwind_for_push(0x41F0, 88)
        )
        c = arm.ArmCode(hook)
        c.push(0x41FF)
        c.emit(0xED2D0B12)
        c.call(seek if mid == NEXT_CHAT else stop)
        c.emit(0xECBD0B12)
        c.pop(0x41FF)
        jump(c, trampoline)
        raw = c.finish()
        image.patch(hook, bytes(len(raw)), raw, "Seek next page or stop only on full-dialogue exit")
        image.patch(
            entry,
            prologue,
            arm.word(0xE59FC000) + arm.word(0xE08FF00C) + arm.word(hook - entry - 12),
            "Scoped story voice lifecycle hook",
        )
        hooks.append(
            {
                "method_id": mid,
                "name": arm.metadata.N[mid],
                "entry": entry,
                "hook": hook,
                "trampoline": trampoline,
                "action": "seek" if mid == NEXT_CHAT else "stop",
            }
        )

    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    OUTPUT.parent.mkdir(parents=True)
    image.save(OUTPUT)
    rw = add_rw_page(OUTPUT, state_va)
    checked = arm.ArmImage(OUTPUT, expected_sha256=None)
    if len(checked.program_headers) > 32 or any(p[6] & 3 == 3 for p in checked.loads):
        raise ValueError("Loader header limit or RWX constraint violated")
    report = {
        "source_sha256": SOURCE_SHA,
        "output_sha256": hashlib.sha256(OUTPUT.read_bytes()).hexdigest(),
        "headers": len(checked.program_headers),
        "state_va": state_va,
        "rw_segment": rw,
        "post_site": POST_SITE,
        "capture": capture,
        "stop": stop,
        "seek": seek,
        "stop_method": image.method(STOP_METHOD),
        "seek_method": image.method(SEEK_METHOD),
        "hash_method": image.method(HASH_METHOD),
        "hooks": hooks,
        "prefixes": PREFIXES,
        "skip_dialog_keeps_typewriter": True,
        "no_stop_all": True,
        "human_acceptance": "pending",
    }
    if DIAG:
        report["seek_diagnostic"] = (
            "Log native SeekOnEvent result == 1 versus other; audio may silence during this test"
        )
    if CAPTURE_POST_OBJECT:
        report["post_game_object"] = (
            "Reuse WwiseAudioManager.Post r8 GameObject for SeekOnEvent; same managed conversion path"
        )
    (OUTPUT.parent / "report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
