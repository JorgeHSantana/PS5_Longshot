/* (ps5 fork) The player's own play as a test run.

   HOS_INPUT_RECORD=<file>: what the game is given from the player's devices (the buttons and the two sticks, as
   read_input() hands them over, before hold-to-toggle) is written to that file, one line each time it changes:
   "<ms> <buttons, hex> <lx> <ly> <rx> <ry>", the time on the input script's clock (wall, or game frames with
   HOS_INPUT_FRAME_CLOCK=1). A file that is there already is kept: the tape goes to <file>.1, <file>.2 and so on, so
   a second start with the switch still set does not write over the first.

   HOS_INPUT_REPLAY=<file>: that tape is given back at the same times: its buttons add to what the devices and the
   input script give, and a stick axis the tape tilts is the tape's. A run with no player then plays as the player
   did. After the tape's last line its state holds for TAPE_TAIL_MS and then lets go.

   It is not a deterministic replay: the game's loading times and frame rate differ from run to run, so a long walk
   drifts from the recorded one. A run that uses it should be checked by a screenshot.

   The host's own presses (the taps: the game's menus' mouse, the Skip title screen row) are not on the tape: the host
   makes them again in the replayed run. */
#ifndef HOS_INPUT_TAPE_H
#define HOS_INPUT_TAPE_H
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

typedef struct { int64_t ms; uint64_t buttons; int32_t stick[4]; } TapeState;
enum { TAPE_STICK_STEP = 256, TAPE_TAIL_MS = 2000, TAPE_FLUSH_MS = 500 };

/* one line of a tape; 1 if it is a state (0: a comment, an empty or a broken line) */
static int tape_parse_line(const char *line, TapeState *s) {
    long long ms;
    unsigned long long b;
    int a[4];
    if (sscanf(line, "%lld %llx %d %d %d %d", &ms, &b, &a[0], &a[1], &a[2], &a[3]) != 6) return 0;
    s->ms = ms, s->buttons = b;
    for (int k = 0; k < 4; k++) s->stick[k] = a[k] > 32767 ? 32767 : a[k] < -32767 ? -32767 : a[k];
    return 1;
}
static int tape_format_line(char *out, size_t n, const TapeState *s) {
    return snprintf(out, n, "%lld %llx %d %d %d %d\n", (long long)s->ms, (unsigned long long)s->buttons,
                    (int)s->stick[0], (int)s->stick[1], (int)s->stick[2], (int)s->stick[3]);
}
/* whether b is a new line after a: other buttons, a stick axis moved by TAPE_STICK_STEP or more, or one that came to
   rest or left it (a pad's noise around a tilt is not a line each read) */
static int tape_changed(const TapeState *a, const TapeState *b) {
    if (a->buttons != b->buttons) return 1;
    for (int k = 0; k < 4; k++) {
        const int32_t d = a->stick[k] - b->stick[k];
        if (d >= TAPE_STICK_STEP || d <= -TAPE_STICK_STEP || !a->stick[k] != !b->stick[k]) return 1;
    }
    return 0;
}
/* the state that holds at ms: the last one at or before it (-1: before the first). *cursor is where the last lookup
   ended: a run's times go forward, so the next starts there; an earlier time starts over */
static int tape_at(const TapeState *t, int n, int64_t ms, int *cursor) {
    int i = *cursor;
    if (i < 0 || i >= n || t[i].ms > ms) i = -1;
    while (i + 1 < n && t[i + 1].ms <= ms) i++;
    *cursor = i < 0 ? 0 : i;
    return i;
}
/* the tape's states, in the file's order; lines whose time goes back are left out. *n: how many */
static TapeState *tape_load(const char *path, int *n) {
    *n = 0;
    FILE *f = fopen(path, "rb");
    if (!f) return NULL;
    TapeState *t = NULL;
    int cap = 0;
    char line[256];
    while (fgets(line, sizeof line, f)) {
        TapeState s;
        if (!tape_parse_line(line, &s) || (*n && s.ms < t[*n - 1].ms)) continue;
        if (*n == cap) {
            cap = cap ? cap * 2 : 4096;
            TapeState *grown = (TapeState *)realloc(t, (size_t)cap * sizeof *t);
            if (!grown) break;
            t = grown;
        }
        t[(*n)++] = s;
    }
    fclose(f);
    return t;
}
/* the file a new tape is written to: path, or the first of path.1 to path.99 that is not there yet */
static FILE *tape_create(const char *path, char *used, size_t n) {
    for (int i = 0; i < 100; i++) {
        if (i) snprintf(used, n, "%s.%d", path, i);
        else snprintf(used, n, "%s", path);
        FILE *f = fopen(used, "rb");
        if (f) { fclose(f); continue; }
        return fopen(used, "wb");
    }
    return NULL;
}

/* called with what read_input() gave and the input script's clock; frame_clock: that clock counts game frames */
static void input_tape(uint64_t *buttons, int32_t stick[4], int64_t ms, int frame_clock) {
    static int looked, ntape, cursor, ended, lines;
    static FILE *rec;
    static TapeState *tape, last;
    static int64_t flushed_ms;
    if (!looked) {
        looked = 1;
        const char *r = getenv("HOS_INPUT_REPLAY"), *w = getenv("HOS_INPUT_RECORD");
        if (r && *r) {
            tape = tape_load(r, &ntape);
            if (tape && ntape)
                hos_log("hid: input tape: %d states of %s are given back (last at %.1f s on the %s clock; HOS_INPUT_REPLAY)",
                        ntape, r, tape[ntape - 1].ms / 1000.0, frame_clock ? "frame" : "wall");
            else
                hos_log("hid: input tape: %s was not read or has no state: nothing is given back", r), tape = NULL;
            if (w && *w) hos_log("hid: input tape: HOS_INPUT_RECORD is left out while HOS_INPUT_REPLAY is set");
        } else if (w && *w) {
            char used[512];
            rec = tape_create(w, used, sizeof used);
            if (rec) {
                fprintf(rec, "# longshot input tape 1, %s clock: ms buttons(hex) lx ly rx ry\n", frame_clock ? "frame" : "wall");
                hos_log("hid: input tape: the player's input is written to %s (HOS_INPUT_RECORD)", used);
            } else
                hos_log("hid: input tape: %s could not be made: nothing is written", w);
        }
    }
    if (tape) {
        const int i = tape_at(tape, ntape, ms, &cursor);
        if (i < 0) return;
        if (i == ntape - 1 && ms > tape[i].ms + TAPE_TAIL_MS) {
            if (!ended) ended = 1, hos_log("hid: input tape: over at %.1f s; the player's devices alone from here", ms / 1000.0);
            return;
        }
        *buttons |= tape[i].buttons;
        for (int k = 0; k < 4; k++)
            if (tape[i].stick[k]) stick[k] = tape[i].stick[k];
        return;
    }
    if (rec) {
        TapeState now;
        now.ms = ms, now.buttons = *buttons;
        memcpy(now.stick, stick, sizeof now.stick);
        if (!lines || tape_changed(&last, &now)) {
            char line[128];
            tape_format_line(line, sizeof line, &now);
            fputs(line, rec);
            last = now, lines++;
        }
        if (ms - flushed_ms >= TAPE_FLUSH_MS) fflush(rec), flushed_ms = ms;
    }
}
#endif
