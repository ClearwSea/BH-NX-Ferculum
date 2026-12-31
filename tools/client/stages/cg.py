"""Tell AVPro's existing UI to flip the FFmpeg texture vertically.

Only the AndroidMediaPlayer RequiresVerticalFlip return value changes. No
frame copies, decoder changes, added ELF segments or unrelated game patches.
"""

import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT.parent / "support/generated/voice-exit/libil2cpp.so"
SHA = "f762c701b894614b3a96821670ffa26d177b46e63a10ef90d4300c6d93d12c9a"
OUTPUT = ROOT / "out/cg/libil2cpp.cg-flip.so"
VA = 0x58496C  # AndroidMediaPlayer.RequiresVerticalFlip, method 38135


def main():
    original = SOURCE.read_bytes()
    assert hashlib.sha256(original).hexdigest() == SHA, "Source preimage changed"
    header = struct.unpack_from("<16sHHIIIIIHHHHHH", original)
    site = None
    for i in range(header[10]):
        typ, off, va, _, size, _, _, _ = struct.unpack_from("<8I", original, header[5] + i * header[9])
        if typ == 1 and va <= VA and VA + 8 <= va + size:
            site = off + VA - va
            break
    assert site is not None
    assert original[site : site + 8] == struct.pack("<II", 0xE3A00000, 0xE12FFF1E)
    result = bytearray(original)
    result[site : site + 4] = struct.pack("<I", 0xE3A00001)  # mov r0,#1
    assert result[:site] == original[:site] and result[site + 4 :] == original[site + 4 :]
    assert not OUTPUT.exists(), "Do not overwrite a candidate"
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_bytes(result)
    report = {
        "method": "AndroidMediaPlayer.RequiresVerticalFlip",
        "method_id": 38135,
        "va": hex(VA),
        "file_offset": site,
        "before": "mov r0,#0; bx lr",
        "after": "mov r0,#1; bx lr",
        "source_sha256": SHA,
        "output_sha256": hashlib.sha256(result).hexdigest(),
        "file_size_unchanged": True,
        "program_headers_unchanged": True,
        "human_acceptance": "pending",
    }
    (OUTPUT.parent / "candidate.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
