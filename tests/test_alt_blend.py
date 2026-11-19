#!/usr/bin/env python3
"""RX_VK_ALT_BLEND: the temporal engine's colour is evened out where it alternates frame by frame (alt_blend.comp)."""
import pathlib
import sys

root = pathlib.Path(__file__).resolve().parent.parent
src = (root / "gpu/vk/vk_temporal.cpp").read_text()
comp = (root / "gpu/vk/shaders/alt_blend.comp").read_text()
spv = (root / "gpu/vk/shaders/alt_blend_comp_spv.h").read_text()
fn = src[src.index("void alt_blend("):]
fn = fn[:fn.index("\n}\n")]
checks = {
    "off without the switch": "if (mode <= 0) return;" in fn,
    "on the console it is on at 2 without the switch, elsewhere off": "constexpr int kDefault = 2;" in fn and "constexpr int kDefault = 0;" in fn and ": kDefault;" in fn,
    "history starts over at a new size, a reset or a frame left out": "if (fresh || reset || frame != s.alt_frame + 1) s.alt_have = 0;" in fn,
    "the slot of two frames ago is the frame's parity, the other is the last frame's": "s.alt_hist[slot ^ 1].view" in fn and "s.alt_hist[slot].view" in fn,
    "it runs before the engine is given the colour": src.index("alt_blend(cmd, rw, rh, reset);") < src.index("f.color = s.color.shown()"),
    "its images go with the chain's": "&s.alt_hist[0], &s.alt_hist[1]}) drop_image(*im);" in src,
    "the shader keeps the colour as it came, not the mean": comp.index("imageStore(before, g, c);") < comp.index("if (pc.have < 2) return;"),
    "nothing is blended before two frames are kept": "if (pc.have < 2) return;" in comp,
    "a steady change is left alone (twice the frame before's distance)": "a - 2.0 * s - pc.floor_" in comp,
    "the mean of the two frames": "0.5 * (c.rgb + l)" in comp,
    "the header is this shader's": "ALT_BLEND_COMP_SPV" in spv,
    "the push constants are 24 bytes on both sides": "types, 3, 24," in fn and "ivec2 size; int have; int mode; float strength; float floor_;" in comp,
}
bad = [k for k, v in checks.items() if not v]
for k in bad:
    print("FAIL:", k)
print("%d of %d checks passed" % (len(checks) - len(bad), len(checks)))
sys.exit(1 if bad else 0)
