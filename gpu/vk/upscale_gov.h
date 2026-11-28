/* (PS5) The upscaler by the GPU's load: the Upscaler row's Auto and the Resolution mode row's Auto (menu/upscaler.cpp), as
   plain functions. A ladder of (upscaler, Render resolution) rungs, best picture first, and a governor that goes a rung down
   while the frame rate is under a line (and the step buys some) and back up, slowly, when it is over another. No Vulkan, no menu:
   tests/test_ps5_upscale_gov.py checks them.

   Why steps and not the game's dynamic resolution alone: on the console FSR 4 costs about 4 ms of GPU time a frame whatever
   the 3D's size (measured 2026-11-27, a base PS5), so in a heavy place a smaller 3D is not enough and the engine itself has to
   give way: FSR 4, then FSR 3.1, then the plain stretch. */
#pragma once

#include "upscaler_rows.h"

namespace mkwvk::upscale_gov {

namespace ur = upscaler_rows;

struct Rung {
    int up, res;   // (opts.dlss and opts.resolution, as the rows save them)
};
constexpr int kMaxRungs = 12;

/// The ladder, best first. algo: the Upscaler row at Auto (FSR 4 where it runs, FSR 3.1 where it runs, then Off: the plain
/// stretch); else the engine chosen alone. mode: the Resolution mode at Auto (Quality 67 %, Balanced 58 %, Performance 50 %,
/// each as the engine's nearest stop; FSR 3.1 under an Auto Upscaler goes on to Ultra Performance, and Off has its smallest
/// alone); else the Render resolution chosen (0, the game's dynamic size, too). Returns the number of rungs, 1 at least
inline int ladder(bool algo, bool mode, int up, int res, unsigned available, Rung* out) {
    int engines[3], ne = 0;
    if (algo) {
        if (available & ur::bit(ur::FSR4)) engines[ne++] = ur::FSR4;
        if (available & ur::bit(ur::FSR3)) engines[ne++] = ur::FSR3;
        engines[ne++] = ur::OFF;
    } else {
        engines[ne++] = ur::engine(up);
    }
    int n = 0;
    const auto push = [&](int e, int r) {
        if (n && out[n - 1].up == e && out[n - 1].res == r) return;   // (two modes on one stop of this engine: one rung)
        if (n < kMaxRungs) out[n++] = {e, r};
    };
    for (int i = 0; i < ne; i++) {
        const int e = engines[i];
        if (!mode) {
            push(e, res);
            continue;
        }
        if (e == ur::OFF && algo) {
            push(e, 4);
            continue;
        }
        for (int m : {3, 5, 4}) push(e, ur::snap_render(e, m));
        if (e == ur::FSR3 && algo) push(e, 6);
    }
    return n;
}

/// Where the next engine's rungs begin after rung at, when at is a smaller 3D under the engine of the rung before it; else -1
inline int next_engine(const Rung* l, int n, int at) {
    if (at < 1 || at >= n || l[at].up != l[at - 1].up) return -1;
    for (int i = at + 1; i < n; i++)
        if (l[i].up != l[at].up) return i;
    return -1;
}

/// Where (up, res) is on a ladder, or -1
inline int rung_of(const Rung* l, int n, int up, int res) {
    for (int i = 0; i < n; i++)
        if (l[i].up == ur::engine(up) && l[i].res == res) return i;
    return -1;
}

/// The governor's state. A window is 120 of the game's presents (vk_replay.cpp), two to four seconds
struct Gov {
    int rung = 0;
    int low = 0, high = 0;     // (windows in a row under the low line, over the high one)
    int hold = 0;              // (windows left out after a step: targets made again, an engine's first frames)
    int wait = 4;              // (windows over the high line a step up takes: doubled when the last one did not hold)
    int since_up = 1000;       // (windows since the last step up)
    float before = 0;          // (the frame rate before the last step down, while that step is still to be judged; else 0)
    int back = -1;             // (the rung to give back to when the engine tried after a smaller 3D buys nothing either)
    int blocked = 0;           // (windows with no step down: the last one bought nothing, the CPU holds the frame rate)
};
constexpr int kDown = 2, kUp = 4, kUpMax = 32, kHold = 1, kHeld = 24, kBlocked = 40;
constexpr float kGain = 1.03f;

/// One window, by the frame rate itself. (The GPU's share of the frame was the first rule and never moved: on a base PS5 at
/// 1080p it read 57 % with FSR 4 at Quality, where FSR 3.1 ran 6 fps faster and the plain stretch 8 to 10: the GPU's time is
/// on the frame's path long before it fills it. 2026-11-28.)
/// fps: the window's. low_fps, high_fps: the lines (menu_upscale_gov_tick: 40 and 50, under the cap when there is one).
/// room_ok: memory is not short (no step up otherwise: a larger 3D and FSR 4 take some).
/// Down: under the low line two windows in a row. The first window measured after it judges the step: less than 3 % faster
/// and the CPU holds the frame rate, so the rung is given back and no step down is tried for kBlocked windows.
/// Up: over the high line four windows in a row; a step up that came down again within kHeld windows doubles that wait (to
/// kUpMax), one that held puts it back
/// skip_to: where the next engine's rungs begin when the rung now is a smaller 3D under the same engine as the one before
/// (next_engine), else -1. A smaller 3D that bought nothing is not yet the CPU's doing: FSR 4's cost does not follow the 3D's
/// size (a base PS5, 2026-11-28: Quality to Performance bought nothing where FSR 3.1 bought 6 fps), so the next engine is
/// tried from the same frame rate before the step is given back
inline Gov step(Gov g, int rungs, float fps, float low_fps, float high_fps, bool room_ok, int skip_to = -1) {
    if (g.rung >= rungs) g.rung = rungs - 1;
    if (g.rung < 0) g.rung = 0;
    if (rungs < 2 || !(fps > 0)) return g;
    if (g.since_up < 1000) g.since_up++;
    if (g.since_up == kHeld) g.wait = kUp;
    if (g.blocked > 0) g.blocked--;
    if (g.hold > 0) {
        g.hold--;
        return g;
    }
    if (g.before > 0) {   // (the step down's verdict)
        const bool gained = fps >= g.before * kGain;
        if (!gained && g.rung > 0 && g.back < 0 && skip_to > g.rung && skip_to < rungs) {
            g.back = g.rung - 1, g.rung = skip_to, g.low = g.high = 0, g.hold = kHold;   // (g.before: still the one to beat)
            return g;
        }
        g.before = 0;
        if (!gained && g.rung > 0) {
            g.rung = g.back >= 0 ? g.back : g.rung - 1;
            g.back = -1, g.low = g.high = 0, g.hold = kHold, g.blocked = kBlocked;
            return g;
        }
        g.back = -1;
    }
    if (fps < low_fps) {
        g.high = 0;
        if (++g.low >= kDown && g.rung < rungs - 1 && !g.blocked) {
            g.rung++, g.low = 0, g.hold = kHold, g.before = fps;
            if (g.since_up < kHeld) g.wait = g.wait * 2 > kUpMax ? kUpMax : g.wait * 2;
            g.since_up = 1000;
        }
    } else if (fps > high_fps && room_ok) {
        g.low = 0;
        if (++g.high >= g.wait && g.rung > 0) g.rung--, g.high = 0, g.hold = kHold, g.since_up = 0;
    } else {
        g.low = g.high = 0;
    }
    return g;
}

/// The Upscaler row's next value with Auto as one more stop, between the last engine and the first (upscaler_rows.h
/// step_engine wraps there). *auto_on: whether Auto is chosen, in and out. Leaving Auto: Right the first engine, Left the last
inline int step_engine_auto(int upscaler, int* auto_on, int dir, unsigned available) {
    constexpr int kEngines[] = {ur::GAME, ur::DLSS, ur::FSR3, ur::FSR4, ur::XESS, ur::OFF};   // (step_engine's order)
    constexpr int n = sizeof kEngines / sizeof kEngines[0];
    const auto at = [&](int u) {
        for (int i = 0; i < n; i++)
            if (kEngines[i] == ur::engine(u)) return i;
        return 0;
    };
    if (*auto_on) {
        *auto_on = 0;
        // (from before the first, or after the last: step_engine from the other end)
        return ur::step_engine(dir > 0 ? ur::OFF : ur::GAME, dir, available);
    }
    const int next = ur::step_engine(upscaler, dir, available);
    const bool wrapped = dir > 0 ? at(next) <= at(upscaler) : at(next) >= at(upscaler);
    if (!wrapped) return next;
    *auto_on = 1;
    return upscaler;   // (the governor picks from here: menu_upscale_gov_tick)
}

} // namespace mkwvk::upscale_gov
