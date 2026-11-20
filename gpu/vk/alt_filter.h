// The console's Flicker filter row (vk_menu.cpp) and the alternation blend's mode it stands for (vk_temporal.cpp alt_blend,
// RX_VK_ALT_BLEND): Off, Mild (mode 2: the last two frames' mean where the colour goes back and forth, which holds with the
// camera still) and Strong (mode 5: the alternating part estimated over several frames, each texel followed by the chain's
// motion, and taken off, which holds with the camera turning too. Mode 4, the same at each texel's own place, left trails
// behind everything that moved).
// Pure, for tests/test_ps5_flicker_row.py.
#pragma once

namespace mkwvk::alt_filter {
enum : int { kOff = 0, kMild = 1, kStrong = 2 };
#ifdef __PROSPERO__   // (the console: AMD FSR 3.1 draws the upscale there, and shows what the game's own network averages away)
constexpr int kDefault = kMild;
#else
constexpr int kDefault = kOff;
#endif
/// alt_blend's mode for the row's value
constexpr int mode_of(int row) { return row == kStrong ? 5 : row == kMild ? 2 : 0; }
/// The row's value on a frame of a test's cycle (RX_VK_ALT_BLEND_CYCLE=<frames>: Off, Mild, Strong and around), or the row's
constexpr int row_now(int row, long long cycle, unsigned long long frame) {
    return cycle > 0 ? (int)(frame / (unsigned long long)cycle % 3) : row;
}
/// The mode this frame: the switch's for the run when it is set (forced >= 0), or the row's
constexpr int mode_now(int forced, int row) { return forced >= 0 ? forced : mode_of(row); }
}   // namespace mkwvk::alt_filter
