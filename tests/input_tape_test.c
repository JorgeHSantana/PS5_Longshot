/* Authored inputs and a log spy; host/input_tape.h is the production file, unmodified. */
#include <stdarg.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#define CHECK(x) do { if (!(x)) { fprintf(stderr, "FAIL:%d %s\n", __LINE__, #x); exit(1); } } while (0)
static char logged[4096];
static void hos_log(const char *fmt, ...) {
    va_list ap;
    va_start(ap, fmt);
    const size_t n = strlen(logged);
    vsnprintf(logged + n, sizeof logged - n, fmt, ap);
    va_end(ap);
    strncat(logged, "\n", sizeof logged - strlen(logged) - 1);
}
#include "../host/input_tape.h"

/* the play: at each read (every 16 ms) the buttons and sticks the devices give */
static void play(int64_t ms, uint64_t *b, int32_t s[4]) {
    *b = 0, memset(s, 0, 4 * sizeof *s);
    if (ms >= 1000 && ms < 1200) *b |= 1;                       /* A */
    if (ms >= 2000 && ms < 5000) s[1] = 20000 + (int)(ms % 64);  /* the left stick up, with a pad's noise */
    if (ms >= 3000 && ms < 3500) *b |= 4, s[2] = -9000;          /* X, and the camera to the left */
    if (ms >= 4000 && ms < 5000) s[0] = (int)((ms - 4000) * 30); /* a slow sweep to the right */
}

static void units(void) {
    TapeState a = {1234, 0x8005, {1, -2, 32767, -32767}}, b;
    char line[128];
    CHECK(tape_format_line(line, sizeof line, &a) > 0);
    CHECK(tape_parse_line(line, &b) && b.ms == a.ms && b.buttons == a.buttons && !memcmp(a.stick, b.stick, sizeof a.stick));
    CHECK(!tape_parse_line("# longshot input tape 1, wall clock", &b));
    CHECK(!tape_parse_line("\n", &b) && !tape_parse_line("12 zz", &b));
    CHECK(tape_parse_line("5 0 99999 -99999 0 0", &b) && b.stick[0] == 32767 && b.stick[1] == -32767);   /* (out of range: the edge) */
    TapeState c = a;
    CHECK(!tape_changed(&a, &c));
    c.stick[0] += TAPE_STICK_STEP - 1;
    CHECK(!tape_changed(&a, &c));   /* (noise) */
    c.stick[0] += 1;
    CHECK(tape_changed(&a, &c));
    c = a, c.stick[0] = 0;
    CHECK(tape_changed(&a, &c));    /* (came to rest, a step of 1) */
    c = a, c.buttons ^= 2;
    CHECK(tape_changed(&a, &c));
    const TapeState t[3] = {{100, 1, {0}}, {200, 2, {0}}, {900, 0, {0}}};
    int cur = 0;
    CHECK(tape_at(t, 3, 0, &cur) == -1 && tape_at(t, 3, 99, &cur) == -1);
    CHECK(tape_at(t, 3, 100, &cur) == 0 && tape_at(t, 3, 199, &cur) == 0 && tape_at(t, 3, 200, &cur) == 1);
    CHECK(tape_at(t, 3, 5000, &cur) == 2 && cur == 2);
    CHECK(tape_at(t, 3, 150, &cur) == 0);   /* (a time before the cursor starts over) */
    CHECK(tape_at(t, 0, 150, &cur) == -1);
}

int main(int argc, char **argv) {
    if (argc == 2 && !strcmp(argv[1], "units")) { units(); return 0; }
    CHECK(argc == 3);
    const int replaying = !strcmp(argv[1], "replay"), both = !strcmp(argv[1], "both");
    /* record: the play goes in, and the tape file is the outcome. replay: nothing goes in (no player) and what comes
       out is compared with the play. both: a script's press is there too and stays */
    int64_t last_ms = 0;
    for (int64_t ms = 0; ms <= 9000; ms += 16) {
        uint64_t want_b, b = 0;
        int32_t want_s[4], s[4] = {0};
        play(ms, &want_b, want_s);
        if (!replaying && !both) b = want_b, memcpy(s, want_s, sizeof s);
        if (both && ms >= 6000 && ms < 6100) b = 0x100;   /* (the input script's own press, after the tape's play) */
        if (both && ms >= 1000 && ms < 1100) b = 0x200;   /* (and one during it) */
        input_tape(&b, s, ms, 0);
        if (replaying || both) {
            /* the tape's lines are from reads 16 ms apart, read back at the same times: the same buttons, and the
               sticks within the step a line is worth (TAPE_STICK_STEP) */
            const uint64_t extra = both && ms >= 6000 && ms < 6100 ? 0x100 : both && ms >= 1000 && ms < 1100 ? 0x200 : 0;
            if (b != (want_b | extra)) { fprintf(stderr, "FAIL at %lld ms: buttons %llx, the play's %llx\n", (long long)ms, (unsigned long long)b, (unsigned long long)(want_b | extra)); return 1; }
            for (int k = 0; k < 4; k++) {
                const int d = s[k] - want_s[k];
                if (d >= TAPE_STICK_STEP || d <= -TAPE_STICK_STEP || !s[k] != !want_s[k]) {
                    fprintf(stderr, "FAIL at %lld ms: stick %d is %d, the play's %d\n", (long long)ms, k, s[k], want_s[k]);
                    return 1;
                }
            }
        }
        last_ms = ms;
    }
    (void)last_ms;
    fputs(logged, stdout);
    return 0;
}
