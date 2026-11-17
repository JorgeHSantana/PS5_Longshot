// (PS5) The Frame generation by row on the console: which of its generators makes a set's frames. Nothing of Vulkan here:
// tests/test_framegen_by.py compiles it alone.
#pragma once

namespace mkwvk::fg_by {

// (the row's values, the options file's frame_generation_by. 0 and 1 are the PC's two. The console adds its own and its
// row has no Auto: beside the Frame generation row's a player read the two as one. A file's 0 is kDefault there)
enum : int { kAuto = 0, kBuiltIn = 1, kMihawk = 2, kLossless = 3 };
#ifdef __PROSPERO__
inline constexpr int kLeast = kBuiltIn, kMost = kLossless, kDefault = kMihawk;
#else
inline constexpr int kLeast = kAuto, kMost = kBuiltIn, kDefault = kAuto;
#endif

constexpr const char* name(int by) {
    return by == kBuiltIn ? "Built-in" : by == kMihawk ? "MihawkGen" : by == kLossless ? "Lossless Scaling" : "Auto";
}

/// Lossless Scaling's chain is asked for: at its own value only (it needs the player's own Lossless.dll)
constexpr bool wants_lossless(int by) { return by == kLossless; }

/// PS5_MihawkGen's network is asked for: at Auto and at its own value, and at Lossless Scaling's while that chain is not
/// there (no Lossless.dll, or it was not made), so a player without the file still has the network's frames.
/// Never both at once: each holds its own images, and the console's memory is the game's first
constexpr bool wants_network(int by, bool lossless_there) {
    return by == kAuto || by == kMihawk || (by == kLossless && !lossless_there);
}

/// Frame generation by the memory left on the console, three steps: 0 the row's generator, 1 the renderer's own (it holds
/// no images of its own: the light one), 2 none (its frames' images are let go). level: as it is; room: the console's free
/// memory; line: what is kept for the game (the textures' reserve). Down to 1 under the line and to 2 under half of it;
/// up from 2 at the line and from 1 at twice the line, a step at a time: what a step up takes again (the frames' images,
/// about a quarter of the line at 3840x2160; a generator's, less) leaves it above the line it would go down at
constexpr int level_next(int level, unsigned long long room, unsigned long long line) {
    if (room < line / 2) return 2;
    if (level >= 2) return room >= line ? 1 : 2;
    if (level == 1) return room >= line * 2 ? 0 : 1;
    return room < line ? 1 : 0;
}

}   // namespace mkwvk::fg_by
