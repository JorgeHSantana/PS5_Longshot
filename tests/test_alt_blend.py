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
lock = (root / "gpu/vk/shaders/alt_lock.comp").read_text()
lock_spv = (root / "gpu/vk/shaders/alt_lock_comp_spv.h").read_text()
lf = src[src.index("static void alt_lock("):]
lf = lf[:lf.index("\n}\n")]
follow = (root / "gpu/vk/shaders/alt_follow.comp").read_text()
ff = src[src.index("static void alt_follow("):]
ff = ff[:ff.index("\n}\n")]
checks = {
    "the row's Strong is mode 5": "row == kStrong ? 5" in (root / "gpu/vk/alt_filter.h").read_text(),
    "mode 5 is alt_follow's": "if (mode == 5) {" in fn and "alt_follow(cmd, rw, rh, reset, strength, floor_);" in fn,
    "mode 5: the history is read where the texel was, between texels": "const vec2 at = vec2(g) + imageLoad(motion, g).xy;" in follow and "const vec3 p = BETWEEN(prev, q, f).rgb;" in follow and "const vec4 was = BETWEEN(est_in, q, f);" in follow,
    "mode 5: the estimate read is never the one written": "uniform readonly image2D est_in;" in follow and "s.alt_hist[1 + (slot ^ 1)].view" in ff and "s.alt_hist[1 + slot].view" in ff,
    "mode 5: the last colour is written by the second pass alone, the colour by the third alone": follow.count("imageStore(cur,") == 2 and follow.count("imageStore(prev,") == 1 and follow.index("imageStore(prev, g, imageLoad(cur, g));") < follow.index("if ((pc.flags & 32) != 0) {") < follow.index("imageStore(cur, g, vec4(max(c.rgb - off") < follow.index("const vec2 at ="),
    "mode 5: the neighbourhood test reads the colour as it came": "const vec3 n = AT(prev, g + ivec2(dx, dy)).rgb;" in follow,
    "mode 5: three passes, flagged": ff.count("vkCmdDispatch(") == 1 and "for (int32_t pass : {0, 16, 32}) {" in ff and "pc.flags = flags | pass;" in ff,
    "mode 5: a texel that was outside the picture starts over": "any(lessThan(at, vec2(0.0))) || any(greaterThan(at, vec2(pc.size - 1)))" in follow,
    "mode 5: the push constants are 36 bytes on both sides": "types, 5, 36," in ff and "float floor_; int flags; float peak; } pc;" in follow and "int32_t flags; float peak; } pc{" in ff,
    "mode 5: it needs the chain's motion and no more than mode 4's three images": "!s.motion.image" in ff and "for (uint32_t i = 0; i < 3; i++)" in ff and "Image alt_hist[3];" in src,
    "mode 5: a difference alone is kept out of the mean only with the switch": "const bool alone = pc.peak > 0.0 && size > pc.peak * was.a + pc.floor_;" in follow and 'atof(getenv("RX_VK_ALT_BLEND_PEAK")) : 0.0f' in ff,
    "mode 5: the header is its shader's": "ALT_FOLLOW_COMP_SPV" in (root / "gpu/vk/shaders/alt_follow_comp_spv.h").read_text(),
    "mode 4 is alt_lock's": "if (mode == 4) {" in fn and "alt_lock(cmd, rw, rh, reset, strength, floor_);" in fn,
    "mode 4: the sign is the frame's parity": "(frame & 1) ? -1.0f : 1.0f" in lf,
    "mode 4: history starts over at a new size, a reset or a frame left out": "if (fresh || reset || frame != s.alt_frame + 1) s.alt_have = 0;" in lf,
    "mode 4: the push constants are 32 bytes on both sides": "types, 4, 32," in lf and "ivec2 size; int have; float sign_; float rate; float strength; float floor_; int flags;" in lock,
    "mode 4: the last colour is kept as it came": lock.index("imageStore(prev, g, c);") < lock.index("if (pc.have < 1)"),
    "mode 4: the estimate is the running mean of sign times half the difference": "const vec3 x = pc.sign_ * 0.5 * (c.rgb - p);" in lock and "const vec3 e = mix(was.rgb, xin, pc.rate);" in lock,
    "mode 4: it is weighed by how much of the change keeps step": "clamp((amp / max(m, 1e-5) - 0.5) / 0.3, 0.0, 1.0)" in lock,
    "mode 4: nothing is taken off before four frames": "if (pc.have >= 4 && amp > pc.floor_) {" in lock,
    "mode 4: a difference enters the mean only as far as the frames before confirm it": "xin = same ? x * (least / max(abs(xs), 1e-6)) : vec3(0.0);" in lock and "bool same = xs * old.r > 0.0;" in lock and "same = same && xs * old.g > 0.0" in lock,
    "mode 4: two frames confirm without the switch": 'atoi(getenv("RX_VK_ALT_BLEND_CONFIRM")) : 2, 0, 2)' in lf,
    "mode 4: the two earlier differences are kept in a third image": "imageStore(aux, g, vec4(xs, old.r, most(abs(off)), 0.0));" in lock and "for (uint32_t i = 0; i < 3; i++)" in lf,
    "mode 4: shown, the colour is left as it came and painted by a second pass": "if (w > 0.0 && (pc.flags & 8) == 0) imageStore(cur," in lock and "pc.flags |= 16;" in lf,
    "mode 4: the estimate is taken off with the frame's sign": "const vec3 off = pc.sign_ * e * (w * pc.strength);" in lock and "max(c.rgb - off, vec3(0.0))" in lock,
    "mode 4: the header is its shader's": "ALT_LOCK_COMP_SPV" in lock_spv,
    "off without the switch": "if (mode <= 0) return;" in fn,
    "on the console it is on at 2 without the switch, elsewhere off": "alt_filter::mode_now(forced, alt_filter::row_now(opts.flicker_filter, cycle, texture_frame_no()))" in fn and "constexpr int kDefault = kMild;" in (root / "gpu" / "vk" / "alt_filter.h").read_text(encoding="utf-8"),
    "history starts over at a new size, a reset or a frame left out": "if (fresh || reset || frame != s.alt_frame + 1) s.alt_have = 0;" in fn,
    "the slot of two frames ago is the frame's parity, the other is the last frame's": "mode == 3 ? s.alt_hist[(ring + 2) % 3] : s.alt_hist[slot ^ 1];" in fn and "mode == 3 ? s.alt_hist[(ring + 1) % 3] : s.alt_hist[slot];" in fn,
    "modes 1 and 2 write this frame over the slot of two frames ago, mode 3 to the image that is neither read": "const Image& h_keep = mode == 3 ? s.alt_hist[ring] : s.alt_hist[slot];" in fn,
    "mode 3 alone makes the third history image": "const uint32_t kept = mode == 3 ? 3 : 2;" in fn and "for (uint32_t i = 0; i < kept; i++)" in fn,
    "the chain's motion is bound": "{VK_NULL_HANDLE, s.motion.view, VK_IMAGE_LAYOUT_GENERAL}" in fn and "!s.motion.image" in fn,
    "mode 3 reads the last frame at the motion and the one before at twice it": "gl = g + ivec2(round(m)), gb = g + ivec2(round(2.0 * m));" in comp and "if (pc.mode == 3) {" in comp,
    "a texel that was outside the picture is not blended": "if (pc.have < 2 || !inside) return;" in comp,
    "history is read only: no texel is written where another reads": "uniform readonly image2D before;" in comp and "uniform readonly image2D last;" in comp and "uniform writeonly image2D keep;" in comp,
    "mode 3 keeps mode 2's neighbourhood test": "if (pc.mode >= 2) {" in comp,
    "it runs before the engine is given the colour": src.index("alt_blend(cmd, rw, rh, reset);") < src.index("f.color = s.color.shown()"),
    "its images go with the chain's": "&s.alt_hist[0], &s.alt_hist[1], &s.alt_hist[2]}) drop_image(*im);" in src,
    "the shader keeps the colour as it came, not the mean": comp.index("imageStore(keep, g, c);") < comp.index("if (pc.have < 2 || !inside) return;"),
    "nothing is blended before two frames are kept": "if (pc.have < 2 || !inside) return;" in comp,
    "a steady change is left alone (twice the frame before's distance)": "a - 2.0 * s - pc.floor_" in comp,
    "the mean of the two frames": "0.5 * (c.rgb + l)" in comp,
    "the header is this shader's": "ALT_BLEND_COMP_SPV" in spv,
    "the push constants are 24 bytes on both sides": "types, 5, 24," in fn and "ivec2 size; int have; int mode; float strength; float floor_;" in comp,
}
bad = [k for k, v in checks.items() if not v]
for k in bad:
    print("FAIL:", k)
print("%d of %d checks passed" % (len(checks) - len(bad), len(checks)))
sys.exit(1 if bad else 0)
