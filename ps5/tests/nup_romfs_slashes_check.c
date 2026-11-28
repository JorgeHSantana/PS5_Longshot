/* host/ps5/nup_romfs.c on the PC: a path with repeated slashes names the same node as the path without them, as on a
   real file system. The game asks for its dubbed lines as "Voice/Resource//Stream/<file>.bwav" (a doubled slash in the
   middle); matched letter by letter, each of them was "not found" on the console and the line went silent after the
   second of sound its .bars file holds. ps5/tests/nup_romfs_slashes_check.sh <your game.nup> */
#include "nup_romfs.h"
#include <stdio.h>
#include <string.h>

#define R NUP_ROMFS_ROOT
#define LINE "USpt_EventFlowMsg-_Dm_Kokiri_0000--Dm_Kokiri_0000_Text_000_b.bwav"
static int bad;
static void same(const char *what, const char *plain, const char *odd, int want_dir) {
    int d1 = -1, d2 = -1;
    uint64_t s1 = 0, s2 = 0;
    const int64_t a = nup_romfs_find(plain, &d1, &s1), b = nup_romfs_find(odd, &d2, &s2);
    const int ok = a >= 0 && a == b && d1 == want_dir && d2 == want_dir && s1 == s2;
    printf("%s %s: %s -> node %lld, size %llu (plain: node %lld, size %llu)\n", ok ? "ok  " : "FAIL", what, odd,
           (long long)b, (unsigned long long)s2, (long long)a, (unsigned long long)s1);
    bad += !ok;
}
static void none(const char *what, const char *path) {
    const int64_t n = nup_romfs_find(path, 0, 0);
    printf("%s %s: %s -> %lld\n", n < 0 ? "ok  " : "FAIL", what, path, (long long)n);
    bad += n >= 0;
}
int main(int argc, char **argv) {
    if (argc < 2 || !nup_romfs_open(argv[1])) return 2;
    same("a doubled slash in the middle (the game's dubbed lines)", R "/Voice/Resource/Stream/" LINE,
         R "/Voice/Resource//Stream/" LINE, 0);
    same("as the game sends it: doubled at the start and in the middle", R "/Voice/Resource/Stream/" LINE,
         R "//Voice/Resource//Stream/" LINE, 0);
    same("doubled at the start only (the music's path, found before too)", R "/Sound/Resource/Stream/Dm_Kokiri_0000.bwav",
         R "//Sound/Resource/Stream/Dm_Kokiri_0000.bwav", 0);
    same("three slashes", R "/Voice/Resource/Stream/" LINE, R "/Voice///Resource/Stream/" LINE, 0);
    same("a folder, doubled and with a slash at its end", R "/Voice/Resource/Stream", R "/Voice//Resource//Stream//", 1);
    same("a line every language shares (no language before its name)",
         R "/Voice/Resource/Stream/EventFlowMsg-_Dm_Kokiri_0000--Dm_Kokiri_0000_Text_007_b.bwav",
         R "//Voice/Resource//Stream/EventFlowMsg-_Dm_Kokiri_0000--Dm_Kokiri_0000_Text_007_b.bwav", 0);
    none("a file that is not there stays not found", R "/Voice/Resource//Stream/USpt_EventFlowMsg-_Dm_Kokiri_0000--Dm_Kokiri_0000_Text_999_b.bwav");
    none("a name is not found by its end alone", R "/Voice/Resource//Stream/x" LINE);
    none("slashes are not dropped inside a name", R "/Voice/Reso/urce/Stream/" LINE);
    {   /* the file opens and reads through the doubled path: a BWAV of the listed size */
        const int64_t h = nup_romfs_open_file(R "//Voice/Resource//Stream/" LINE);
        char magic[4] = "";
        const uint64_t size = h >= 0 ? nup_romfs_size(h) : 0;
        const int64_t got = h >= 0 ? nup_romfs_pread(h, magic, 4, 0) : -1;
        const int ok = h >= 0 && got == 4 && !memcmp(magic, "BWAV", 4) && size > 1000;
        printf("%s the line opens and reads: handle %lld, %llu bytes, magic %.4s\n", ok ? "ok  " : "FAIL", (long long)h,
               (unsigned long long)size, got == 4 ? magic : "none");
        bad += !ok;
        if (h >= 0) nup_romfs_close(h);
    }
    printf("nup_romfs slashes: %d failed\n", bad);
    return bad ? 1 : 0;
}
