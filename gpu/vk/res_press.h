// (PS5) The Render resolution gives way as the console's free memory runs out, after the textures and frame generation.
// SPDX-License-Identifier: GPL-3.0-or-later
//
// The 3D's share of the output is the largest thing left to give once new textures are small and no frames are made: in
// Castle Town at 3840x2160 the driver's buffers were 4,280 MiB with the 3D at 100 %, 4,031 at 67 % and 3,551 at 33 %, the
// frame rate the same from 67 % down (2026-11-20). The memory floor (host/ps5/win32_ps5.c) closes the title under 192 MiB
// free; these steps come before it, by the textures' reserve (vk_texture.cpp ps5_tex_reserve, 1024 MiB):
//   level 1, under half the reserve free:      the 3D at 50 % at most
//   level 2, under a quarter of it:            at 33 % at most
// A share the row already has under a level's is the row's; the row's Auto (the game's dynamic resolution) is left alone.
// Up one level at a time, from 2 at one reserve free and from 1 at twice it, and only once asked kUpHold times running, as
// frame generation's steps (fg_by.h): the free memory comes and goes within seconds, and each change of the share is a
// change of the picture.
// Pure, for tests/test_ps5_res_press.py.
#pragma once

namespace mkwvk::res_press {

inline constexpr int kUpHold = 10;
inline constexpr int kMost[] = {0, 50, 33};   // (a level's largest share, in percent; level 0: the row's own)

constexpr int level_next(int level, unsigned long long room, unsigned long long line) {
    if (room < line / 4) return 2;
    if (level >= 2) return room >= line ? 1 : 2;
    if (level == 1) return room >= line * 2 ? 0 : 1;
    return room < line / 2 ? 1 : 0;
}
/// level_next with the wait for a step up: *ups counts the askings in a row that wanted one
constexpr int level_held(int level, unsigned long long room, unsigned long long line, int* ups) {
    const int next = level_next(level, room, line);
    if (next >= level) return *ups = 0, next;   // (down, or as it is: at once)
    return ++*ups >= kUpHold ? (*ups = 0, next) : level;
}
/// The share to draw at, in percent: own is the row's (0: Auto, left alone)
constexpr int percent_at(int own, int level) {
    if (own <= 0 || level <= 0) return own;
    const int most = kMost[level > 2 ? 2 : level];
    return own > most ? most : own;
}

}   // namespace mkwvk::res_press
