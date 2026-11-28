// (PS5) How small a decoded ASTC texture is made for the console's free memory, and when one made small is made again.
// The port had one step: under the textures' reserve (1,024 MiB) free a new texture was made at 128 texels across at most
// (32 under half the reserve), and made again at its own size above a reserve and a quarter, two every ten presents. A walk
// through Hyrule Castle Town spent three minutes under the reserve: 6,000 textures made at 128, 36 made again, the picture
// plainly low until the title ran out of memory anyway. In steps the saving starts while there is still memory, and what is
// seen is 512 or 256 before it is 128:
//     two reserves or more free: its own size      one and a half to two: 512
//     one to one and a half: 256                   half to one: 128 (as before)      under half: 32 (as before)
// A texture made under a cap is made again when the cap for the memory left, a quarter of a reserve taken off it so that it
// does not go back and forth at a line, is larger than the one it was made under: a step at a time as memory comes back.
#pragma once

namespace mkwvk::tex_press {

/// The most texels across for room bytes free; 0: no cap (line: the textures' reserve)
constexpr unsigned cap(unsigned long long room, unsigned long long line) {
    if (room >= 2 * line) return 0;
    if (room >= line + line / 2) return 512;
    if (room >= line) return 256;
    return room >= line / 2 ? 128 : 32;
}
/// The cap a texture made small is made again at: that of the room less a quarter of the line
constexpr unsigned cap_back(unsigned long long room, unsigned long long line) {
    return cap(room > line / 4 ? room - line / 4 : 0, line);
}
/// Whether one made under the cap `made` is made again now that the cap is `now`
constexpr bool larger(unsigned now, unsigned made) { return made && (!now || now > made); }


// ---- The governor (RX_VK_TEX_GOV=1), in place of the steps above ----
// The steps go by how much is free, in lines the reserve sets: with the reserve a base PS5 needs to live through the arrival
// in Hyrule Castle Town (1,800 MiB: about 500 MiB of the game's pages and 900 MiB of textures come within seconds), a
// texture is its own size only above 3,600 MiB free and 32 texels under 900, and a base PS5 in play has 900 to 1,800 free:
// 39,600 textures made small in 18 minutes and 13 made again (2026-11-27), the picture low for the whole session over
// memory that was never short. The governor goes by where the memory is headed instead. Its own size while more than
// `low` is free and stays so; a level down each kDownMs while it is under `low`, or will be within kAheadS seconds at the
// rate it has been falling; straight to 128 when that reaches half way to the floor, and to 32 a quarter of the way; a
// level back up each kUpMs once `high` is free and it is not falling. So memory far above the floor is used for the
// picture, and an arrival that takes it fast is answered while there is still room, before the level alone would say so.
struct Gov {
    unsigned level = 0;        // 0: its own size, 1: 512, 2: 256, 3: 128, 4: 32
    long long since_ms = 0;    // when the level last changed, or danger was last seen
};
struct Lines { unsigned long long low, high, floor; };
constexpr long long kAheadS = 2, kDownMs = 300, kUpMs = 3000;
constexpr unsigned cap_of(unsigned level) { return level == 0 ? 0u : level == 1 ? 512u : level == 2 ? 256u : level == 3 ? 128u : 32u; }
/// The governor's next state: room bytes free, falling by `fall` bytes a second (negative: coming back), at now_ms
constexpr Gov step(Gov g, unsigned long long room, long long fall, long long now_ms, Lines l) {
    const unsigned long long drop = fall > 0 ? (unsigned long long)fall * (unsigned long long)kAheadS : 0;
    const unsigned long long ahead = room > drop ? room - drop : 0;   // (where it will be in kAheadS seconds)
    const unsigned long long span = l.low > l.floor ? l.low - l.floor : 0;
    const unsigned long long danger = l.floor + span / 2, last = l.floor + span / 4;
    if (room < last) return Gov{4, now_ms};
    if (ahead < danger) return Gov{g.level < 3 ? 3u : g.level, now_ms};
    if (room < l.low || ahead < l.low) {
        if (g.level < 3 && now_ms - g.since_ms >= kDownMs) return Gov{g.level + 1, now_ms};
        return g;
    }
    if (g.level == 4 && now_ms - g.since_ms >= kUpMs) return Gov{3, now_ms};   // (out of the last quarter: 128 again)
    if (g.level > 0 && g.level < 4 && room >= l.high && fall <= 0 + (long long)(span / 64) && now_ms - g.since_ms >= kUpMs)
        return Gov{g.level - 1, now_ms};
    return g;
}
/// Whether a texture of `bytes` made under `made` (0: its own size) is made again smaller now that the cap is `now`: only
/// one that is plainly larger than the cap allows (twice a square of it, a layer), so that one made under it is left
constexpr bool smaller(unsigned now, unsigned made, unsigned long long bytes, unsigned layers) {
    return now && (!made || made > now) && bytes > 2ull * 4 * now * now * (layers ? layers : 1);
}

}   // namespace mkwvk::tex_press
