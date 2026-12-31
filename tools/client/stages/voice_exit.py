"""Disable the failed page Seek hook while retaining scoped full-dialogue stops."""

import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT.parent / "support"
SOURCE = REF / "generated/voice/libil2cpp.so"
SOURCE_SHA = "2ffb1b015cde4b9738d2bddb1e256e89a2ed31ebae217746e7529fbd83358d5d"
BASE = REF / "generated/weather-guard/libil2cpp.so"
OUTPUT = REF / "generated/voice-exit/libil2cpp.so"
ENTRY = 12434148  # InLevelPlotPageContext.ShowNextChat


def file_offset(blob, va):
    header = struct.unpack_from("<16sHHIIIIIHHHHHH", blob)
    for i in range(header[10]):
        typ, off, virtual, _, filesz, _, _, _ = struct.unpack_from("<8I", blob, header[5] + i * 32)
        if typ == 1 and virtual <= va and va + 12 <= virtual + filesz:
            return off + va - virtual
    raise ValueError(f"VA unmapped: {va:#x}")


def main():
    if hashlib.sha256(SOURCE.read_bytes()).hexdigest() != SOURCE_SHA:
        raise ValueError("Source changed")
    candidate = bytearray(SOURCE.read_bytes())
    accepted = BASE.read_bytes()
    site = file_offset(candidate, ENTRY)
    old = file_offset(accepted, ENTRY)
    expected = struct.pack("<III", 0xE59FC000, 0xE08FF00C, 76984896 - ENTRY - 12)
    if candidate[site : site + 12] != expected:
        raise ValueError("Unexpected Seek hook")
    candidate[site : site + 12] = accepted[old : old + 12]
    if OUTPUT.exists():
        raise FileExistsError(OUTPUT)
    OUTPUT.parent.mkdir(parents=True)
    OUTPUT.write_bytes(candidate)
    report = {
        "source_sha256": SOURCE_SHA,
        "output_sha256": hashlib.sha256(candidate).hexdigest(),
        "restored_method": "ShowNextChat",
        "restored_bytes": accepted[old : old + 12].hex(),
        "retained_stop_methods": [79059, 79067, 79068, 79051, 62467],
        "manual_page_voice": "original playback; no SeekOnEvent",
        "human_acceptance": "pending",
    }
    (OUTPUT.parent / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
