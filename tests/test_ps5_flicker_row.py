"""The console's Flicker filter row: Off, Mild or Strong, the alternation blend's mode (gpu/vk/alt_filter.h).

The filter that evens out OoT's water and window glass was a launch switch alone (RX_VK_ALT_BLEND). The row names its two
useful modes for a player: Mild is mode 2 (as it was on the console), Strong mode 5. It is read each frame, so the menu's
change applies at once; what one mode kept is not another's history, so a change starts the history over, and Off lets
the history images go. The switch, set, is over the row for the run.

python -I -B tests/test_ps5_flicker_row.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "alt_filter.h"
using namespace mkwvk::alt_filter;
// the row's three values are modes 0, 2 and 4; a value from a damaged options file is off
static_assert(mode_of(kOff) == 0 && mode_of(kMild) == 2 && mode_of(kStrong) == 5);
static_assert(mode_of(-1) == 0 && mode_of(3) == 0);
// out of the box: Mild on the console (as before the row), off elsewhere
#ifdef __PROSPERO__
static_assert(kDefault == kMild && mode_of(kDefault) == 2);
#else
static_assert(kDefault == kOff && mode_of(kDefault) == 0);
#endif
// the switch, set, is over the row; unset (-1) the row decides
static_assert(mode_now(-1, kStrong) == 5 && mode_now(-1, kOff) == 0);
static_assert(mode_now(0, kStrong) == 0 && mode_now(3, kOff) == 3 && mode_now(1, kMild) == 1);
// a test's cycle steps Off, Mild, Strong and around, whatever the row; without it the row's own value
static_assert(row_now(kStrong, 0, 12345) == kStrong && row_now(kMild, -5, 7) == kMild);
static_assert(row_now(kStrong, 100, 0) == kOff && row_now(kOff, 100, 99) == kOff && row_now(kOff, 100, 100) == kMild);
static_assert(row_now(kOff, 100, 250) == kStrong && row_now(kOff, 100, 300) == kOff);
int main() {}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "row.cpp"
        src.write_text(FIXTURE, encoding="utf-8")
        for define in ([], ["-D__PROSPERO__"]):
            subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Wextra", "-Werror", "-fsyntax-only", *define, "-I", str(ROOT / "gpu" / "vk"), str(src)], check=True)
    read = lambda *p: ROOT.joinpath(*p).read_text(encoding="utf-8")
    menu, head, temporal = read("gpu", "vk", "vk_menu.cpp"), read("gpu", "vk", "vk_menu.h"), read("gpu", "vk", "vk_temporal.cpp")
    i18n, switches, build = read("gpu", "vk", "menu_i18n.h"), read("gpu", "vk", "switches.def"), read("ps5", "build.py")
    fn = temporal[temporal.index("void alt_blend("):]
    fn = fn[:fn.index("\n}\n")]
    change = fn[fn.index("if (mode != mode_was) {"):fn.index("mode_was = mode;")] if "if (mode != mode_was) {" in fn and "mode_was = mode;" in fn else ""
    row = menu[menu.index('"Flicker filter"'):] if '"Flicker filter"' in menu else ""
    checks = [
        ('{TAB_GRAPHICS, "Flicker filter", &opts.flicker_filter, 0, 2, 1, tx_flicker_filter,' in menu, "no row for it on the Graphics tab"),
        (row[:row.find("#endif")].rstrip().endswith("nullptr, false, true},"), "the row is not exempt from the Quality preset, or asks for a restart"),
        ("int flicker_filter = alt_filter::kDefault;" in head, "the option does not start at the filter's default"),
        ("alt_filter::mode_now(forced, alt_filter::row_now(opts.flicker_filter, cycle, texture_frame_no()))" in fn, "the filter's mode does not follow the row"),
        ("static const int mode" not in fn, "the mode is still read once"),
        ("s.alt_have = 0;" in change, "a change of mode does not start the history over"),
        ("if (mode <= 0)" in change and "drop_image(im);" in change, "Off does not let the history images go"),
        (fn.index("mode_was = mode;") < fn.index("if (mode <= 0) return;") if change else False, "off returns before the change is seen"),
        ("This can leave trails behind what moves on screen: if you see them, choose Mild or Off." in menu and "A stopgap: it hides the flicker" in menu and "Isto pode deixar rastros atrás do que se move na tela: se aparecerem, escolha Suave ou Desligado." in i18n, "the row's help does not warn of trails, in English and pt-BR"),
        ('{"Flicker filter", "Filtro de cintilação"}' in i18n and '{"Mild", "Suave"}' in i18n and '{"Strong", "Forte"}' in i18n, "the row has no pt-BR texts"),
        ("SW(RX_VK_ALT_BLEND_CYCLE," in switches and "over the console's Flicker filter row" in switches, "the switch table does not name the row or the cycle"),
        ('tree_digest(VK, ext=(".def",))' in build, "switches.def is not in the console build's key"),
    ]
    bad = [why for ok, why in checks if not ok]
    if bad:
        raise SystemExit("FAIL: " + "; ".join(bad))
    print("PASS: the console's Flicker filter row: Off, Mild (mode 2, as it was) or Strong (mode 5), applied at once")


if __name__ == "__main__":
    main()
