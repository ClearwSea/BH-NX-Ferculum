from pathlib import Path
import sys, json, hashlib

r = Path("../support").resolve()
sys.path[:0] = [str(r), str(r / "analysis-deps")]
import server19_arm_native as n

src = r / "generated/ui/libil2cpp.so"
im = n.ArmImage(src, expected_sha256="bb253cde28e9f2b827078a6de7e3e5a408236b52c092b4d2957ed58864bd21c3")
site = 0x11B2200
before = im.read(site, 16)
assert before == n.word(0xE1A01005) + n.arm_branch(site + 4, 0x11B28C0, link=True) + n.word(
    0xE1A06000
) + n.word(0xE3560000)
h = im.allocate_code("weather chapter-list readiness guard", 96, unwind=n.unwind_for_push(0x4FF0, 60))
code = n.word(0xE3550000) + n.arm_branch(h + 4, h + 24, cond="ne") + n.arm_pic_jump(h + 8, 0x11B24D4)
code += n.word(0xE1A01005) + n.word(0xE28FE00C) + n.arm_pic_jump(h + 32, 0x11B28C0)
code += n.word(0xE1A06000) + n.word(0xE3560000) + n.arm_pic_jump(h + 56, site + 16)
im.patch(
    h,
    bytes(len(code)),
    code,
    "Null chapter list returns false without caching; original call and result restored when ready",
)
im.patch(site, before, n.arm_pic_jump(site, h), "Guard weather chapter-list readiness")
out = r / "generated/weather-guard/libil2cpp.so"
out.parent.mkdir(exist_ok=True)
im.save(out)
Path("out/guard/guard-manifest.json").write_text(json.dumps(im.manifest(), indent=2), "utf-8")
print(hashlib.sha256(out.read_bytes()).hexdigest())
