"""The console's upscaler by the GPU's load (gpu/vk/upscale_gov.h): the Upscaler row's Auto and the Resolution mode's Auto.

FSR 4 costs about 4 ms of GPU time a frame on the console whatever the 3D's size, so in a heavy place the engine gives way
(FSR 4, FSR 3.1, the plain stretch) by the frame rate, and comes back, slowly, when it is high again.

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

    // the governor: 8 rungs, the lines at 40 and 50 fps
    Gov g;
    g = step(g, 8, 35.0f, 40.0f, 50.0f, true);
    CHECK("one window under the line: nothing yet", g.rung == 0 && g.low == 1);
    g = step(g, 8, 35.0f, 40.0f, 50.0f, true);
    CHECK("two: a rung down, the frame rate kept to judge it", g.rung == 1 && g.hold == kHold && g.before == 35.0f);
    g = step(g, 8, 20.0f, 40.0f, 50.0f, true);
    CHECK("the window after a step is left out", g.rung == 1 && g.before == 35.0f);
    g = step(g, 8, 38.0f, 40.0f, 50.0f, true);
    CHECK("it bought 8 %: kept, and still under the line", g.rung == 1 && g.before == 0 && g.low == 1 && !g.blocked);
    g = step(g, 8, 38.0f, 40.0f, 50.0f, true);
    CHECK("so another", g.rung == 2);
    g = step(g, 8, 38.0f, 40.0f, 50.0f, true);
    g = step(g, 8, 38.5f, 40.0f, 50.0f, true);
    CHECK("that one bought nothing: given back, and no step down for a while", g.rung == 1 && g.blocked == kBlocked);
    for (int i = 0; i < 10; i++) g = step(g, 8, 38.0f, 40.0f, 50.0f, true);
    CHECK("the CPU holds the frame rate: it stays", g.rung == 1);
    for (int i = 0; i < kBlocked; i++) g = step(g, 8, 45.0f, 40.0f, 50.0f, true);
    CHECK("between the lines: no step, either way", g.rung == 1 && g.low == 0 && g.high == 0 && !g.blocked);
    for (int i = 0; i < 3; i++) g = step(g, 8, 55.0f, 40.0f, 50.0f, true);
    CHECK("three windows over the high line: not yet", g.rung == 1 && g.high == 3);
    g = step(g, 8, 55.0f, 40.0f, 50.0f, true);
    CHECK("four: a rung up", g.rung == 0 && g.since_up == 0);
    g = step(g, 8, 36.0f, 40.0f, 50.0f, true);   // (held out)
    for (int i = 0; i < 2; i++) g = step(g, 8, 36.0f, 40.0f, 50.0f, true);
    CHECK("it did not hold: down again, and the next step up waits twice as long", g.rung == 1 && g.wait == 8);
    g = step(g, 8, 55.0f, 40.0f, 50.0f, true);   // (held out)
    for (int i = 0; i < 7; i++) g = step(g, 8, 55.0f, 40.0f, 50.0f, true);
    CHECK("seven windows over: not yet", g.rung == 1);
    g = step(g, 8, 55.0f, 40.0f, 50.0f, true);
    CHECK("eight: up", g.rung == 0 && g.wait == 8);
    for (int i = 0; i < kHeld; i++) g = step(g, 8, 45.0f, 40.0f, 50.0f, true);
    CHECK("it held: the wait is four again", g.rung == 0 && g.wait == kUp);
    Gov m;
    m.rung = 3;
    for (int i = 0; i < 40; i++) m = step(m, 8, 58.0f, 40.0f, 50.0f, false);
    CHECK("memory short: no step up", m.rung == 3);
    Gov b;
    b.rung = 7;
    for (int i = 0; i < 10; i++) b = step(b, 8, 20.0f, 40.0f, 50.0f, true);
    CHECK("the last rung: no further", b.rung == 7);
    Gov u;
    float f = 20.0f;
    for (int i = 0; i < 60; i++) {
        const int was = u.rung;
        u = step(u, 8, f, 40.0f, 50.0f, true);
        if (u.rung > was) f *= 1.06f;
    }
    CHECK("each step buying 6 %, still under the line: down to the last rung", u.rung == 7);
    Gov o;
    o.rung = 5;
    o = step(o, 3, 45.0f, 40.0f, 50.0f, true);
    CHECK("a shorter ladder: the rung is cut to it", o.rung == 2);
    o = step(o, 1, 20.0f, 40.0f, 50.0f, true);
    CHECK("one rung: nothing to do", o.rung == 0);
    Gov z;
    z = step(z, 8, 0.0f, 40.0f, 50.0f, true);
    CHECK("no frame rate measured: nothing", z.rung == 0 && z.low == 0);

    // a smaller 3D that buys nothing: the next engine is tried before the step is given back
    n = ladder(true, true, ur::GAME, 0, all, l);
    CHECK("next_engine", next_engine(l, n, 1) == 3 && next_engine(l, n, 2) == 3 && next_engine(l, n, 0) == -1 &&
          next_engine(l, n, 3) == -1 && next_engine(l, n, 4) == 7 && next_engine(l, n, 7) == -1);
    Gov s;
    s = step(s, 8, 30.0f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));
    s = step(s, 8, 30.0f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));
    s = step(s, 8, 30.0f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));   // (held out)
    s = step(s, 8, 30.2f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));
    CHECK("FSR 4 at Balanced bought nothing: FSR 3.1 at Quality, to beat the same frame rate", s.rung == 3 && s.back == 0 &&
          s.before == 30.0f && !s.blocked);
    Gov s2 = s;
    s = step(s, 8, 36.0f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));   // (held out)
    s = step(s, 8, 36.0f, 40.0f, 50.0f, true, next_engine(l, n, s.rung));
    CHECK("it bought 6 fps: kept", s.rung == 3 && s.back == -1 && s.before == 0 && !s.blocked);
    s2 = step(s2, 8, 30.0f, 40.0f, 50.0f, true, next_engine(l, n, s2.rung));   // (held out)
    s2 = step(s2, 8, 30.1f, 40.0f, 50.0f, true, next_engine(l, n, s2.rung));
    CHECK("nor did the engine: back to where it was, and no step down for a while", s2.rung == 0 && s2.back == -1 &&
          s2.blocked == kBlocked);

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
