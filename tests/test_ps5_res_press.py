"""On the console the Render resolution gives way as the free memory runs out (gpu/vk/res_press.h).

The rule is compiled and checked with static_asserts: the levels by the textures' reserve, the wait before a step up,
and the share a level leaves (never above the row's own, Auto left alone). Then the source: the game is given the held
share, the level is asked on the replay thread each present, and a switch turns it off.

python -I -B tests/test_ps5_res_press.py [--cxx c++]
"""
import argparse
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = ["--cxx", "{cxx}"]

CHECK = r"""
#include "res_press.h"
using namespace mkwvk::res_press;
constexpr unsigned long long M = 1ull << 20, L = 1024 * M;
// down at once: level 1 under half the line, level 2 under a quarter
static_assert(level_next(0, 600 * M, L) == 0);
static_assert(level_next(0, 511 * M, L) == 1);
static_assert(level_next(0, 255 * M, L) == 2);
static_assert(level_next(1, 255 * M, L) == 2);
// up one level at a time: from 2 at one line free, from 1 at twice it
static_assert(level_next(2, 1023 * M, L) == 2);
static_assert(level_next(2, 4096 * M, L) == 1);
static_assert(level_next(1, 2047 * M, L) == 1);
static_assert(level_next(1, 2048 * M, L) == 0);
// what a step down gives back (about 290 and 570 MiB) does not undo it
static_assert(level_next(1, (511 + 290) * M, L) == 1);
static_assert(level_next(2, (255 + 570) * M, L) == 2);
// a step up waits kUpHold askings running; a step down does not, and breaks the count
constexpr int held_ups(int n, bool dip) {
    int level = 1, ups = 0;
    for (int i = 0; i < n; i++) {
        if (dip && i == 4) level = level_held(level, 1500 * M, L, &ups);
        level = level_held(level, 3000 * M, L, &ups);
    }
    return level;
}
static_assert(held_ups(kUpHold - 1, false) == 1);
static_assert(held_ups(kUpHold, false) == 0);
static_assert(held_ups(kUpHold, true) == 1);
// the share: the level's at most, never above the row's own; Auto (0) is the game's
static_assert(percent_at(67, 0) == 67 && percent_at(67, 1) == 50 && percent_at(67, 2) == 33);
static_assert(percent_at(100, 1) == 50 && percent_at(42, 1) == 42 && percent_at(42, 2) == 33 && percent_at(33, 2) == 33);
static_assert(percent_at(0, 2) == 0);
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="c++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory(prefix="ps5-res-press-") as tmp:
        src = Path(tmp) / "check.cpp"
        src.write_text(CHECK, encoding="utf-8")
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", "-I", str(ROOT / "gpu" / "vk"), str(src)],
                       check=True)
    menu = (ROOT / "gpu" / "vk" / "vk_menu.cpp").read_text(encoding="utf-8")
    replay = (ROOT / "gpu" / "vk" / "vk_replay.cpp").read_text(encoding="utf-8")
    scale = menu[menu.index("int resolution_scale() {"):]
    scale = scale[:scale.index("\n}\n")]
    tick = menu[menu.index("void menu_res_press_tick() {"):]
    tick = tick[:tick.index("\n}\n")]
    checks = [
        ("res_press::percent_at(percent, res_press_level.load(" in scale, "the game is not given the held share"),
        ("res_press::level_held(level, room, set ? set : reserve, &ups)" in tick, "the level does not go by the rule and the reserve"),
        ('env_int("RX_VK_RES_PRESS", 0) != 0' in tick, "it is not off unless asked for (a step in play gives next to nothing back yet)"),
        ("samplers_changed();" in tick, "the texture LOD bias does not follow the held share"),
        ("        framegen_memory_tick();\n        menu_res_press_tick();" in replay, "the level is not asked each present of the game"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's Render resolution gives way by the memory left, and comes back once it has stayed free")


if __name__ == "__main__":
    main()
