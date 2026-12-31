"""Compose accepted poster/recharge hooks for NX; no device/save operations."""

import argparse, hashlib, json, struct, sys
from pathlib import Path

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("--reference", type=Path, required=True)
p.add_argument("--output", type=Path, required=True)
a = p.parse_args()
ref, out = a.reference.resolve(), a.output.resolve()
assert out.is_relative_to(ref) and not out.exists()
pins = {
    "server19_arm_gacha_recharge.py": "6af036f4ab0be1b4ae449c175e5015a8f48840a1db2171c71c82462c74ab719a",
    "server19_gacha_images.c": "72e9b14e4171f854ac8cb56df6d585cf52406bc4974d3cc8fd3122bcf8363a8d",
    "server19_recharge_client.c": "55d5a2d4c8635fc353f11a64bb7fd2ea78bd896667c9cb78562027c471a6da70",
}
for name, digest in pins.items():
    assert hashlib.sha256((ref / name).read_bytes()).hexdigest() == digest, name
source = ref / "generated/combat/libil2cpp.so"
assert (
    hashlib.sha256(source.read_bytes()).hexdigest()
    == "5e6382c54b498ea41de8221a52a11ea2f8479aa9e27e95ef5e77dc90ae30f6e6"
)
out.mkdir(parents=True)
sys.path[:0] = [str(ref / "analysis-deps"), str(ref)]
import server19_arm_gacha_recharge as upstream
import server19_arm_native as native

# Layout ratio only. The image itself is supplied by the external resource pack.
width, height = 2170, 725
display_width, display_height = 774.0, 774.0 * height / width

# The accepted Android fix edits prefab objects 112/118 and two local native
# layout reads. Apply the same dimensions to those two RectTransforms at
# image supply time, so NX does not need a full APK replacement for one prefab.
layout = r"""
 if(image && equal(path,"Server19/Announcement/TeaParty")) {
  O* layout_ex=NIL;
  O* rect=API(0x21ec3eb,O*(*)(O*,O*))(image,NIL);
  O* rk=klass(b,"UnityEngine","RectTransform");
  O* tr=klass(b,"UnityEngine","Transform");
  float size[2]={774.0f,DISPLAY_HEIGHT}; void* args[1]={size};
  if(rect) {
   invoke(b,rk,"set_sizeDelta",1,rect,args,&layout_ex);
   O* parent=invoke(b,tr,"get_parent",0,rect,NIL,&layout_ex);
   O* frame_name=API(0x29549a0,O*(*)(const char*))("Frame");
   void* find_args[1]={frame_name};
   O* frame=parent ? invoke(b,tr,"FindChild",1,parent,find_args,&layout_ex) : NIL;
   size[0]=780.0f; size[1]=DISPLAY_FRAME_HEIGHT;
   if(frame) invoke(b,rk,"set_sizeDelta",1,frame,args,&layout_ex);
  }
 }
""".replace("DISPLAY_FRAME_HEIGHT", f"{display_height + 6:.9f}f").replace(
    "DISPLAY_HEIGHT", f"{display_height:.9f}f"
)
c = (ref / "server19_gacha_images.c").read_text(encoding="utf-8")
assert c.count(" O* ex=NIL;") == 1
(out / "images.c").write_text(c.replace(" O* ex=NIL;", layout + " O* ex=NIL;"), encoding="utf-8")

# Compile the local helper against the generated layout with PIC veneers.
upstream.build(source, out / "compiled", images=out / "images.c")

im = native.ArmImage(out / "compiled/libil2cpp.so", expected_sha256=None)
for site, getter, value in [
    (0x81964C, 0x25C8AB4, display_height),
    (0x819694, 0x25C8A94, display_width),
]:
    expected = native.arm_branch(site, getter, link=True) + native.word(0xE1A0A000)
    bits = struct.unpack("<I", struct.pack("<f", value))[0]

    def move(base, half):
        return native.word(base | ((half & 0xF000) << 4) | (10 << 12) | (half & 0xFFF))

    im.patch(
        site,
        expected,
        move(0xE3000000, bits & 0xFFFF) + move(0xE3400000, bits >> 16),
        "NX announcement layout matches original user bitmap",
    )
assert not im.allocations and len(im.data) == len(im.original)
final = out / "libil2cpp.so"
final.write_bytes(im.data)
native.ArmImage(final, expected_sha256=None)  # Revalidate mapped method/EHABI structures.
report = {
    "source_pins": pins,
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "sha256": hashlib.sha256(final.read_bytes()).hexdigest(),
    "bytes": final.stat().st_size,
    "announcement_display": [display_width, display_height],
    "bitmap": [width, height],
    "layout_patches": im.manifest(),
    "scope": "posters/recharge and announcement layout only",
    "human_acceptance": "pending",
}
(out / "manifest.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print(json.dumps({k: v for k, v in report.items() if k != "layout_patches"}, ensure_ascii=False))
