"""Offline ExeFS checks for a trusted local test build. Requires lz4.
Optional --elf checks segment bytes and symbols. --cpu uses Unicorn to execute
specific C functions with bounded file I/O test doubles, never an OS or game.
"""

import argparse
import hashlib
import json
from pathlib import Path
import struct
import lz4.block


def sha(data):
    return hashlib.sha256(data).hexdigest()


def require(cond, message):
    if not cond:
        raise ValueError(message)


def exefs(path):
    data = path.read_bytes()
    magic, count, names, _ = struct.unpack_from("<4sIII", data)
    require(magic == b"PFS0" and count == 2, "Expected two-file ExeFS")
    table = 16 + 24 * count
    start = table + names
    entries = {}
    for i in range(count):
        off, size, name, _ = struct.unpack_from("<QQII", data, 16 + 24 * i)
        end = data.index(b"\0", table + name, start)
        key = data[table + name : end].decode("ascii")
        require(start + off + size <= len(data), "Entry bounds")
        entries[key] = data[start + off : start + off + size]
    npdm = entries["main.npdm"]
    program = entries["main"]
    require(npdm[:4] == b"META" and program[:4] == b"NSO0", "Invalid ExeFS member")
    aci, _, acid, _ = struct.unpack_from("<IIII", npdm, 0x70)
    require(
        npdm[aci : aci + 4] == b"ACI0" and npdm[acid + 512 : acid + 516] == b"ACID", "NPDM sections"
    )
    ids = {struct.unpack_from("<Q", npdm, o)[0] for o in (aci + 16, acid + 528, acid + 536)}
    require(len(ids) == 1 and not (npdm[12] & 1), "Title fields or ABI inconsistent")
    flags = struct.unpack_from("<I", program, 12)[0]
    sections = []
    for i in range(3):
        off, addr, length, _ = struct.unpack_from("<IIII", program, 16 + 16 * i)
        stored = struct.unpack_from("<I", program, 0x60 + i * 4)[0]
        require(length < 128 * 1024**2 and off + stored <= len(program), "NSO segment bounds")
        block = program[off : off + stored]
        if flags & (1 << i):
            block = lz4.block.decompress(block, uncompressed_size=length)
        require(len(block) == length, "NSO size")
        require(
            flags & (8 << i) and bytes.fromhex(sha(block)) == program[0xA0 + i * 32 : 0xC0 + i * 32],
            "NSO hash",
        )
        sections.append((addr, block))
    return (
        {
            "size": len(data),
            "sha256": sha(data),
            "npdm_sha256": sha(npdm),
            "title_id": "%016X" % ids.pop(),
            "address_space": (npdm[12] >> 1) & 7,
            "nso_checked_segments": [{"size": len(v), "sha256": sha(v)} for _, v in sections],
        },
        sections,
    )


def elf_read(path, sections):
    binary = path.read_bytes()
    h = struct.unpack_from("<16sHHIIIIIHHHHHH", binary)
    require(h[0][:6] == b"\x7fELF\x01\x01" and h[2] == 40, "Expected ARM ELF32")
    segments = [struct.unpack_from("<8I", binary, h[5] + i * h[9]) for i in range(h[10])]
    loads = [s for s in segments if s[0] == 1]
    for addr, data in sections:
        s = next(s for s in loads if s[2] == addr)
        require(data == binary[s[1] : s[1] + s[4]], "ELF differs from uncompressed NSO")
    sh = [struct.unpack_from("<10I", binary, h[6] + i * h[11]) for i in range(h[12])]
    syms = {}
    for sec in sh:
        if sec[1] != 2:
            continue
        names = sh[sec[6]]
        strings = binary[names[4] : names[4] + names[5]]
        for pos in range(sec[4], sec[4] + sec[5], sec[9]):
            idx, val, size, info, _, ndx = struct.unpack_from("<IIIBBH", binary, pos)
            if not ndx or not idx:
                continue
            name = strings[idx : strings.index(b"\0", idx)].decode("utf-8", errors="replace")
            syms[name] = (val, size)
    return binary, loads, syms


def inspect(nsp, elf=None, ident=None, cpu=False):
    report, sections = exefs(nsp)
    if ident is not None:
        require(
            len(ident) == 64 and any(ident.encode() + b"\0" in b for _, b in sections),
            "Identity not in NSO",
        )
        report["identity_literal"] = ident
    if elf is not None:
        binary, loads, syms = elf_read(elf, sections)
        names = (
            "main",
            "m3_package_prepare",
            "m3_net_init",
            "so_load",
            "m3_local_start",
            "Py_InitializeFromConfig",
            "PyInit__multiarray_umath",
            "m3_entry_flow_install",
        )
        report["elf_sha256"] = sha(binary)
        report["elf_matches_all_nso_segments"] = True
        report["symbol_sizes"] = {s: syms[s][1] for s in names}
        if cpu:
            require(ident is not None, "Specify --identity")
            report["cpu"] = cpu_tests(binary, loads, syms, ident)
    return report


def cpu_tests(binary, loads, symbols, identity):
    """Only OS boundaries are represented by test doubles. Never run game code.
    Stop before mounting RomFS, allocating load pages or starting the server.
    """
    from unicorn import Uc, UC_ARCH_ARM, UC_MODE_ARM, UC_HOOK_CODE
    from unicorn import arm_const as arm

    def run(target, phnum=0, contents=None):
        machine = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        data_base = 0x70000000
        stop = 0x72000000
        for _, off, va, _, size, mem, _, _ in loads:
            lo = va & ~4095
            machine.mem_map(lo, ((va + mem + 4095) & ~4095) - lo)
            machine.mem_write(va, binary[off : off + size])
        machine.mem_map(data_base, 0x40000)
        machine.mem_map(stop, 4096)
        machine.reg_write(arm.UC_ARM_REG_C1_C0_2, 0xF00000)
        machine.reg_write(arm.UC_ARM_REG_FPEXC, 0x40000000)
        machine.reg_write(arm.UC_ARM_REG_SP, data_base + 0x3F000)
        machine.reg_write(arm.UC_ARM_REG_LR, stop)
        regs = (arm.UC_ARM_REG_R0, arm.UC_ARM_REG_R1, arm.UC_ARM_REG_R2, arm.UC_ARM_REG_R3)

        def text_at(ptr):
            return bytes(machine.mem_read(ptr, 128)).split(b"\0")[0]

        if target == "so_load":
            # Small ARM ELF metadata specimen with one loadable page and PT_NULLs.
            size = 4096
            ident = b"\x7fELF\x01\x01\x01" + b"\0" * 9
            header = struct.pack(
                "<16sHHIIIIIHHHHHH", ident, 3, 40, 1, 0, 52, 0, 0, 52, 32, phnum, 40, 0, 0
            )
            first = struct.pack("<8I", 1, 0, 0, 0, size, size, 5, size)
            contents = (header + first).ljust(size, b"\0")
            filename = data_base + 0x8000
            machine.mem_write(filename, b"sample.so\0")
            for reg, v in zip(regs, (data_base + 0x2000, filename, 0, 0xA000000)):
                machine.reg_write(reg, v)
        stops = {"memalign", "romfsMountFromCurrentProcess", "m3_local_start"}
        functions = (
            set(
                "fopen fseek ftell fread fgetc fclose malloc free mutexLock mutexUnlock debugPrintf dcr_game_root snprintf fscanf".split()
            )
            | stops
        )
        trap = {symbols[n][0] & ~1: n for n in functions}
        paths = []
        event = []

        def on_code(u, address, size, ignored):
            name = trap.get(address)
            if not name:
                return
            if name in stops:
                event.append(name)
                u.emu_stop()
                return
            a, b, c, d = (u.reg_read(reg) for reg in regs)
            result = 0
            if name == "fopen":
                paths.append(text_at(a).decode())
                result = 0 if contents is None else data_base + 0x600
            elif name == "fread":
                require(b * c == len(contents), "Unexpected read size")
                u.mem_write(a, contents)
                result = c
            elif name == "fgetc":
                result = -1
            elif name == "ftell":
                result = len(contents)
            elif name == "malloc":
                require(a == len(contents), "Unexpected allocation")
                result = data_base + 0x10000
            elif name == "dcr_game_root":
                result = data_base + 0x9000
                u.mem_write(result, b"/switch/bh3_2017\0")
            elif name == "snprintf":
                require(text_at(c) == b"%s/server.txt", "Unexpected network path")
                value = text_at(c) % text_at(d)
                u.mem_write(a, value + b"\0")
                result = len(value)
            elif name == "fscanf":
                require(text_at(b) == b"%63s", "Unexpected mode format")
                u.mem_write(c, contents.split()[0] + b"\0")
                result = 1
            u.reg_write(regs[0], result & 0xFFFFFFFF)
            u.reg_write(arm.UC_ARM_REG_PC, u.reg_read(arm.UC_ARM_REG_LR))

        machine.hook_add(UC_HOOK_CODE, on_code)
        try:
            machine.emu_start(symbols[target][0], stop, count=50000)
        except Exception as exc:
            raise RuntimeError(
                f"{target} at {machine.reg_read(arm.UC_ARM_REG_PC):x}, paths={paths}"
            ) from exc
        if event:
            result = event[0]
        else:
            require(machine.reg_read(arm.UC_ARM_REG_PC) == stop, "Instruction limit")
            require(machine.reg_read(arm.UC_ARM_REG_SP) == data_base + 0x3F000, "Unbalanced stack")
            result = struct.unpack("<i", struct.pack("<I", machine.reg_read(regs[0])))[0]
        return result, paths

    loader = {str(n): run("so_load", n)[0] for n in (8, 21, 32, 33, 39)}
    require(
        loader == {"8": "memalign", "21": "memalign", "32": "memalign", "33": -4, "39": -4},
        "Loader threshold changed",
    )
    net = {k: run("m3_net_init", contents=c) for k, c in [("missing", None), ("local", b"local\n")]}
    require(net["missing"][0] == 0 and net["local"][0] == "m3_local_start", "Network selection")
    marker = {
        k: run("m3_package_prepare", contents=c)
        for k, c in [
            ("match", identity.encode()),
            ("absent", None),
            ("different", b"0" * 64 if identity != "0" * 64 else b"1" * 64),
        ]
    }
    require(
        marker["match"][0] == 0
        and all(marker[k][0] == "romfsMountFromCurrentProcess" for k in ("absent", "different")),
        "Marker selection",
    )
    return {
        "loader_before_allocation": loader,
        "network_before_backend": net,
        "marker_before_mount": marker,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("exefs", type=Path)
    parser.add_argument("--elf", type=Path)
    parser.add_argument("--identity")
    parser.add_argument("--cpu", action="store_true")
    args = parser.parse_args()
    if args.cpu and not args.elf:
        parser.error("--cpu needs --elf")
    print(json.dumps(inspect(args.exefs, args.elf, args.identity, args.cpu), indent=2))
