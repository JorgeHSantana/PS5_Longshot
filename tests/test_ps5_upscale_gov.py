"""The console's upscaler by the GPU's load (gpu/vk/upscale_gov.h): the Upscaler row's Auto and the Resolution mode's Auto.

FSR 4 costs about 4 ms of GPU time a frame on the console whatever the 3D's size, so in a heavy place the engine gives way
(FSR 4, FSR 3.1, the plain stretch) and comes back, slowly, when the GPU has time to spare.

python -I -B tests/test_ps5_upscale_gov.py [--cxx g++]
"""
import argparse
import subprocess
import tempfile
from pathlib import Path

RUN_ALL_ARGS = ["--cxx", "{cxx}"]

ROOT = Path(__file__).resolve().parents[1]

FIXTURE = r"""#include "upscale_gov.h"
#include <cstdio>
using namespace mkwvk::upscale_gov;
static int fails;
#define CHECK(what, ok) do { if (!(ok)) { std::printf("FAIL: %s\n", what); fails++; } } while (0)
int main() {
    const unsigned all = ur::bit(ur::GAME) | ur::bit(ur::OFF) | ur::bit(ur::FSR3) | ur::bit(ur::FSR4) | ur::bit(ur::FSR4_AA);
    const unsigned no4 = ur::bit(ur::GAME) | ur::bit(ur::OFF) | ur::bit(ur::FSR3);
    Rung l[kMaxRungs];
    // the ladders
    int n = ladder(true, true, ur::GAME, 0, all, l);
    CHECK("both Auto: FSR 4 Q B P, FSR 3.1 Q B P UP, the stretch", n == 8 && l[0].up == ur::FSR4 && l[0].res == 3 &&
          l[1].res == 5 && l[2].res == 4 && l[3].up == ur::FSR3 && l[3].res == 3 && l[5].res == 4 && l[6].up == ur::FSR3 &&
          l[6].res == 6 && l[7].up == ur::OFF && l[7].res == 4);
    n = ladder(true, true, ur::FSR4, 3, no4, l);
    CHECK("no FSR 4 here: the ladder starts at FSR 3.1", n == 5 && l[0].up == ur::FSR3 && l[4].up == ur::OFF);
    n = ladder(true, false, ur::FSR4, 3, all, l);
    CHECK("the Upscaler alone at Auto: the mode chosen under each engine", n == 3 && l[0].up == ur::FSR4 && l[1].up == ur::FSR3 &&
          l[2].up == ur::OFF && l[0].res == 3 && l[1].res == 3 && l[2].res == 3);
    n = ladder(true, false, ur::FSR4, 0, all, l);
    CHECK("with the game's dynamic size, kept", n == 3 && l[0].res == 0 && l[2].res == 0);
    n = ladder(false, true, ur::FSR4, 9, all, l);
    CHECK("the mode alone at Auto: Quality to Performance under the engine chosen", n == 3 && l[0].up == ur::FSR4 &&
          l[2].up == ur::FSR4 && l[0].res == 3 && l[1].res == 5 && l[2].res == 4);
    n = ladder(false, true, ur::FSR4_AA, 9, all, l);
    CHECK("from FSR 4's native AA: FSR 4's modes", n == 3 && l[0].up == ur::FSR4);
    n = ladder(false, true, ur::GAME, 2, all, l);
    CHECK("the game's own has no 58 %: two rungs", n == 2 && l[0].res == 3 && l[1].res == 4);
    n = ladder(false, false, ur::FSR3, 5, all, l);
    CHECK("neither: what is chosen, one rung", n == 1 && l[0].up == ur::FSR3 && l[0].res == 5);
    n = ladder(true, true, ur::GAME, 0, all, l);
    CHECK("rung_of", rung_of(l, n, ur::FSR3, 5) == 4 && rung_of(l, n, ur::FSR4_AA, 3) == 0 && rung_of(l, n, ur::GAME, 2) == -1);

    // the governor: 8 rungs, a cap of 16.7 ms
    Gov g;
    g = step(g, 8, 20.0f, 21.0f, 16.7f, true);
    CHECK("one busy window: nothing yet", g.rung == 0 && g.over == 1);
    g = step(g, 8, 20.0f, 21.0f, 16.7f, true);
    CHECK("two: a rung down", g.rung == 1 && g.hold == kHold);
    g = step(g, 8, 20.0f, 21.0f, 16.7f, true);
    g = step(g, 8, 20.0f, 21.0f, 16.7f, true);
    CHECK("the two windows after a step are left out", g.rung == 1 && g.over == 0 && g.hold == 0);
    g = step(g, 8, 16.5f, 16.7f, 16.7f, true);
    g = step(g, 8, 16.5f, 16.7f, 16.7f, true);
    g = step(g, 8, 16.5f, 16.7f, 16.7f, true);
    CHECK("busy but at the cap: no step", g.rung == 1);
    g = step(g, 8, 17.0f, 22.0f, 16.7f, true);
    CHECK("the CPU holds the frame rate (the GPU at 77 %): no step, either way", g.rung == 1 && g.over == 0 && g.under == 0);
    for (int i = 0; i < 3; i++) g = step(g, 8, 9.0f, 22.0f, 16.7f, true);
    CHECK("three windows with time to spare: not yet", g.rung == 1 && g.under == 3);
    g = step(g, 8, 9.0f, 22.0f, 16.7f, true);
    CHECK("four: a rung up", g.rung == 0 && g.since_up == 0);
    for (int i = 0; i < 2; i++) g = step(g, 8, 21.0f, 22.0f, 16.7f, true);   // (held out)
    for (int i = 0; i < 2; i++) g = step(g, 8, 21.0f, 22.0f, 16.7f, true);
    CHECK("it did not hold: down again, and the next step up waits twice as long", g.rung == 1 && g.wait == 8);
    for (int i = 0; i < 2 + 7; i++) g = step(g, 8, 9.0f, 22.0f, 16.7f, true);
    CHECK("seven windows to spare: not yet", g.rung == 1);
    g = step(g, 8, 9.0f, 22.0f, 16.7f, true);
    CHECK("eight: up", g.rung == 0 && g.wait == 8);
    for (int i = 0; i < kHeld; i++) g = step(g, 8, 15.0f, 22.0f, 16.7f, true);
    CHECK("it held: the wait is four again", g.rung == 0 && g.wait == kUp);
    Gov w;
    w.wait = kUpMax;
    w.rung = 1, w.since_up = 0;
    for (int i = 0; i < 4; i++) w = step(w, 8, 21.0f, 22.0f, 16.7f, true);
    CHECK("the wait stops at its most", w.rung == 2 && w.wait == kUpMax);
    Gov m;
    m.rung = 3;
    for (int i = 0; i < 40; i++) m = step(m, 8, 9.0f, 22.0f, 16.7f, false);
    CHECK("memory short: no step up", m.rung == 3);
    Gov b;
    b.rung = 7;
    for (int i = 0; i < 10; i++) b = step(b, 8, 21.0f, 22.0f, 16.7f, true);
    CHECK("the last rung: no further", b.rung == 7);
    Gov u;
    for (int i = 0; i < 40; i++) u = step(u, 8, 21.0f, 22.0f, 0.0f, true);
    CHECK("no cap: busy alone takes it down, to the last rung", u.rung == 7);
    Gov o;
    o.rung = 5;
    o = step(o, 3, 10.0f, 22.0f, 16.7f, true);
    CHECK("a shorter ladder: the rung is cut to it", o.rung == 2);
    o = step(o, 1, 21.0f, 22.0f, 16.7f, true);
    CHECK("one rung: nothing to do", o.rung == 0);
    Gov z;
    z = step(z, 8, 0.0f, 22.0f, 16.7f, true);
    CHECK("no GPU time measured: nothing", z.rung == 0 && z.over == 0);

    // the Upscaler row with Auto as a stop
    int a = 0;
    CHECK("Right from the game's own: FSR 3.1", step_engine_auto(ur::GAME, &a, 1, all) == ur::FSR3 && !a);
    CHECK("Right from Off, the last: Auto, the value kept", step_engine_auto(ur::OFF, &a, 1, all) == ur::OFF && a == 1);
    CHECK("Right from Auto: the first engine", step_engine_auto(ur::OFF, &a, 1, all) == ur::GAME && !a);
    CHECK("Left from the game's own: Auto", step_engine_auto(ur::GAME, &a, -1, all) == ur::GAME && a == 1);
    CHECK("Left from Auto: the last engine", step_engine_auto(ur::FSR4, &a, -1, all) == ur::OFF && !a);
    CHECK("Left from FSR 4: FSR 3.1", step_engine_auto(ur::FSR4, &a, -1, all) == ur::FSR3 && !a);
    if (!fails) std::puts("upscale governor: ok");
    return fails ? 1 : 0;
}
"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--cxx", default="g++")
    args = ap.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "t.cpp"
        src.write_text(FIXTURE)
        exe = Path(tmp) / "t"
        subprocess.run([args.cxx, "-std=c++20", "-Wall", "-Werror", "-I", str(ROOT / "gpu" / "vk"), str(src), "-o", str(exe)],
                       check=True)
        out = subprocess.run([str(exe)], capture_output=True, text=True)
        print(out.stdout, end="")
        if out.returncode:
            raise SystemExit("upscale governor: failed")


if __name__ == "__main__":
    main()
