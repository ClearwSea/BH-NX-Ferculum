"""Offline ABI checks of the trusted framework ELF with mocked platform calls."""

import argparse
import json
import struct
from pathlib import Path
from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)
from inspect_exefs import exefs, elf_read, require


def check_wrappers(elf, container, title_id):
    info, sections = exefs(container)
    require(
        int(info["title_id"], 16) == title_id and info["address_space"] == 2,
        "NPDM identity or address space",
    )
    binary, segments, table = elf_read(elf, sections)
    symbols = {k: v[0] for k, v in table.items()}

    def machine():
        u = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        for seg in segments:
            if seg[0] == 1:
                begin = seg[2] & ~4095
                end = seg[2] + seg[5] + 4095 & ~4095
                u.mem_map(begin, end - begin)
                u.mem_write(seg[2], binary[seg[1] : seg[1] + seg[4]])
        u.mem_map(1879048192, 65536)
        u.mem_map(1895825408, 65536)
        u.mem_map(1912602624, 65536)
        u.reg_write(UC_ARM_REG_SP, 1879080960)
        u.reg_write(UC_ARM_REG_LR, 1912602624)
        return u

    def put(u, name, value):
        u.mem_write(symbols[name], struct.pack("<I", value))

    results = []
    for ready, blocked, enabled in [(1, 0, 1), (0, 0, 1), (1, 1, 1), (1, 0, 0)]:
        u = machine()
        p = 1895825408
        u.mem_write(p, bytes(256))
        u.mem_write(p + 73, bytes([ready]))
        u.mem_write(p + 64, bytes([blocked]))
        put(u, "login_ui", 1912606720)
        put(u, "background_click", 1912610816)
        put(u, "auto_continue", enabled)
        u.reg_write(UC_ARM_REG_R0, p)
        u.reg_write(UC_ARM_REG_R1, 4660)
        calls = []
        before = bytes(u.mem_read(p, 256))

        def hook(u, address, size, _):
            if address in [1912606720, 1912610816, symbols["debugPrintf"] & ~1] + [
                symbols[n] & ~1 for n in ("m3_boot_finish", "m3_boot_mark") if n in symbols
            ]:
                if address == 1912606720:
                    if not (u.reg_read(UC_ARM_REG_R0) == p and u.reg_read(UC_ARM_REG_R1) == 4660):
                        raise ValueError(
                            "Check failed: u.reg_read(UC_ARM_REG_R0) == p and u.reg_read(UC_ARM_REG_R1) == 4660"
                        )
                    calls.append("setup")
                if address == 1912610816:
                    if not calls == ["setup"]:
                        raise ValueError("Check failed: calls == ['setup']")
                    if not (
                        u.reg_read(UC_ARM_REG_R0) == p
                        and u.reg_read(UC_ARM_REG_R1) == u.reg_read(UC_ARM_REG_R2) == 0
                    ):
                        raise ValueError(
                            "Check failed: u.reg_read(UC_ARM_REG_R0) == p and u.reg_read(UC_ARM_REG_R1) == u.reg_read(UC_ARM_REG_R2) == 0"
                        )
                    calls.append("continue")
                u.reg_write(UC_ARM_REG_R0, 0)
                u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

        u.hook_add(UC_HOOK_CODE, hook)
        u.emu_start(symbols["show_login"], 1912602624, count=10000)
        if not (u.reg_read(UC_ARM_REG_PC) == 1912602624 and u.reg_read(UC_ARM_REG_SP) == 1879080960):
            raise ValueError(
                "Check failed: u.reg_read(UC_ARM_REG_PC) == 1912602624 and u.reg_read(UC_ARM_REG_SP) == 1879080960"
            )
        if not calls == (["setup", "continue"] if ready and (not blocked) and enabled else ["setup"]):
            raise ValueError(
                "Check failed: calls == (['setup', 'continue'] if ready and (not blocked) and enabled else ['setup'])"
            )
        if not bytes(u.mem_read(p, 256)) == before:
            raise ValueError("Check failed: bytes(u.mem_read(p, 256)) == before")
        results.append(dict(ready=ready, blocked=blocked, enabled=enabled, calls=calls))
    for wrapper, original, argc in [
        ("open_world", "goto_world", 4),
        ("receive_world", "world_reply", 3),
        ("receive_goto", "goto_reply", 3),
        ("setup_stub", "stub_setup", 2),
    ]:
        u = machine()
        put(u, original, 1912606720)
        regs = [UC_ARM_REG_R0, UC_ARM_REG_R1, UC_ARM_REG_R2, UC_ARM_REG_R3]
        args = [1895825408, 1, 1895825664, 4660][:argc]
        calls = []
        for reg, val in zip(regs, args):
            u.reg_write(reg, val)

        def hook(u, address, size, _):
            if address in [1912606720, symbols["debugPrintf"] & ~1] + [
                symbols[n] & ~1 for n in ("m3_boot_finish", "m3_boot_mark") if n in symbols
            ] + [
                symbols[n] & ~1
                for n in ("m3_asset_load_begin", "m3_asset_load_end", "m3_asset_load_phase")
                if n in symbols
            ]:
                if address == 1912606720:
                    if not [u.reg_read(r) for r in regs[:argc]] == args:
                        raise ValueError("Check failed: [u.reg_read(r) for r in regs[:argc]] == args")
                    calls.append("original")
                u.reg_write(UC_ARM_REG_R0, 7 if address == 1912606720 else 0)
                u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

        u.hook_add(UC_HOOK_CODE, hook)
        u.emu_start(symbols[wrapper], 1912602624, count=10000)
        if not (calls == ["original"] and u.reg_read(UC_ARM_REG_SP) == 1879080960):
            raise ValueError(
                "Check failed: calls == ['original'] and u.reg_read(UC_ARM_REG_SP) == 1879080960"
            )
        if wrapper == "receive_world":
            if not u.reg_read(UC_ARM_REG_R0) == 7:
                raise ValueError("Check failed: u.reg_read(UC_ARM_REG_R0) == 7")
        results.append(dict(wrapper=wrapper, arguments_and_result_preserved=True))
    if "setup_wheel" in symbols:
        for local, simple, command in [(1, 1, 502), (0, 1, 502), (1, 1, 503), (1, 0, 502)]:
            u = machine()
            p = 1895825408
            u.mem_write(p + 48, bytes([simple]))
            u.mem_write(p + 50, struct.pack("<H", command))
            put(u, "m3_net_local", local)
            put(u, "wheel_setup", 1912606720)
            put(u, "wheel_wait", 1912610816)
            u.reg_write(UC_ARM_REG_R0, p)
            u.reg_write(UC_ARM_REG_R1, 4660)
            calls = []

            def hook(u, address, size, _):
                if address in [1912606720, 1912610816, symbols["debugPrintf"] & ~1] + [
                    symbols[n] & ~1 for n in ("m3_boot_finish", "m3_boot_mark") if n in symbols
                ]:
                    if address == 1912610816:
                        if not u.reg_read(UC_ARM_REG_R0) == p:
                            raise ValueError("Check failed: u.reg_read(UC_ARM_REG_R0) == p")
                        if (
                            not u.reg_read(UC_ARM_REG_R1)
                            == struct.unpack("<I", struct.pack("<f", 90.0))[0]
                        ):
                            raise ValueError(
                                "Check failed: u.reg_read(UC_ARM_REG_R1) == struct.unpack('<I', struct.pack('<f', 90.0))[0]"
                            )
                        if not u.reg_read(UC_ARM_REG_R2) == 0:
                            raise ValueError("Check failed: u.reg_read(UC_ARM_REG_R2) == 0")
                        calls.append("wait90")
                    if address == 1912606720:
                        if not (u.reg_read(UC_ARM_REG_R0) == p and u.reg_read(UC_ARM_REG_R1) == 4660):
                            raise ValueError(
                                "Check failed: u.reg_read(UC_ARM_REG_R0) == p and u.reg_read(UC_ARM_REG_R1) == 4660"
                            )
                        calls.append("setup")
                    u.reg_write(UC_ARM_REG_R0, 0)
                    u.reg_write(UC_ARM_REG_PC, u.reg_read(UC_ARM_REG_LR))

            u.hook_add(UC_HOOK_CODE, hook)
            u.emu_start(symbols["setup_wheel"], 1912602624, count=10000)
            if not calls == (
                ["wait90", "setup"] if local and simple and (command == 502) else ["setup"]
            ):
                raise ValueError(
                    "Check failed: calls == (['wait90', 'setup'] if local and simple and (command == 502) else ['setup'])"
                )
            if not u.reg_read(UC_ARM_REG_SP) == 1879080960:
                raise ValueError("Check failed: u.reg_read(UC_ARM_REG_SP) == 1879080960")
            results.append(dict(local=local, simple=simple, command=command, calls=calls))

    return results


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--elf", type=Path, required=True)
    parser.add_argument("--exefs", type=Path, required=True)
    parser.add_argument("--title-id", type=lambda x: int(x, 16), default=0x01000C4015030000)
    args = parser.parse_args()
    print(json.dumps(check_wrappers(args.elf, args.exefs, args.title_id), indent=2))
