/* (PS5) The upscaler by the GPU's load: the Upscaler row's Auto and the Resolution mode row's Auto (menu/upscaler.cpp), as
   plain functions. A ladder of (upscaler, Render resolution) rungs, best picture first, and a governor that goes a rung down
   while the GPU is what holds the frame rate and back up, slowly, when it has time to spare. No Vulkan, no menu:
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

/// Where (up, res) is on a ladder, or -1
inline int rung_of(const Rung* l, int n, int up, int res) {
    for (int i = 0; i < n; i++)
        if (l[i].up == ur::engine(up) && l[i].res == res) return i;
    return -1;
}

/// The governor's state. A window is 120 of the game's presents (vk_replay.cpp), two to three seconds
struct Gov {
    int rung = 0;
    int over = 0, under = 0;   // (windows in a row over the high line, under the low one)
    int hold = 0;              // (windows left out after a step: targets made again, an engine's first frames)
    int wait = 4;              // (windows under the low line a step up takes: doubled when the last one did not hold)
    int since_up = 1000;       // (windows since the last step up)
};
constexpr int kDown = 2, kUp = 4, kUpMax = 32, kHold = 2, kHeld = 24;
constexpr float kBusyHigh = 0.90f, kBusyLow = 0.65f;

/// One window. gpu_ms: the GPU's own time a frame; frame_ms: the frame time the game ran at; cap_ms: the one it aims for
/// (0: none). room_ok: memory is not short (no step up otherwise: a larger 3D and FSR 4 take some).
/// Down: the GPU busy for 90 % of the frame, the frame rate short of its cap, two windows in a row.
/// Up: the GPU busy for less than 65 %, four windows in a row; a step up that came down again within kHeld windows doubles
/// that wait (to kUpMax), one that held puts it back
inline Gov step(Gov g, int rungs, float gpu_ms, float frame_ms, float cap_ms, bool room_ok) {
    if (g.rung >= rungs) g.rung = rungs - 1;
    if (g.rung < 0) g.rung = 0;
    if (rungs < 2 || !(gpu_ms > 0) || !(frame_ms > 0)) return g;
    if (g.since_up < 1000) g.since_up++;
    if (g.since_up == kHeld) g.wait = kUp;
    if (g.hold > 0) {
        g.hold--;
        return g;
    }
    const float busy = gpu_ms / frame_ms;
    const bool short_of_cap = !(cap_ms > 0) || frame_ms > cap_ms * 1.04f;
    if (busy > kBusyHigh && short_of_cap) {
        g.under = 0;
        if (++g.over >= kDown && g.rung < rungs - 1) {
            g.rung++, g.over = 0, g.hold = kHold;
            if (g.since_up < kHeld) g.wait = g.wait * 2 > kUpMax ? kUpMax : g.wait * 2;
            g.since_up = 1000;
        }
    } else if (busy < kBusyLow && room_ok) {
        g.over = 0;
        if (++g.under >= g.wait && g.rung > 0) g.rung--, g.under = 0, g.hold = kHold, g.since_up = 0;
    } else {
        g.over = g.under = 0;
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
