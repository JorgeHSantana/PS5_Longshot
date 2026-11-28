"""HOS_INPUT_RECORD / HOS_INPUT_REPLAY: the player's play written to a tape, and given back to a run with no player.

host/input_tape.h is compiled as it is, with a log spy. One process records an authored play (a press, a held stick
with a pad's noise, a camera tilt, a slow sweep), another replays the file with no input and must see the same
buttons at every read and the sticks within the step a tape line is worth; a third has a script's presses too and
keeps them. A second recording with the same name must not write over the first. The source is read for the call:
after read_input(), before hold-to-toggle, inside the connected pad's branch.

python -I -B tests/test_input_tape.py [--cc cc]
"""
import argparse
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RUN_ALL_ARGS = ["--cc", "gcc"]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cc", default="gcc")
    a = p.parse_args()
    hid = (ROOT / "host" / "nn_hid.c").read_text(encoding="utf-8")
    if '#include "input_tape.h"' not in hid:
        raise SystemExit("host/nn_hid.c does not include input_tape.h")
    call = "input_tape(&buttons, stick, script_elapsed_ms(hos_now_ns()), script_frame_clock);"
    read = hid.find("read_input(&buttons, &taps, stick);")
    tape = hid.find(call)
    toggle = hid.find("hold_toggle_apply(&toggles, buttons")
    if read < 0 or tape < 0 or toggle < 0 or not read < tape < toggle:
        raise SystemExit("the tape is not fed right after read_input() and before hold-to-toggle")
    if hid.count(call) != 1:
        raise SystemExit("the tape is fed more than once a read")
    sw = (ROOT / "gpu" / "vk" / "switches.def").read_text(encoding="utf-8")
    for name in ("HOS_INPUT_RECORD", "HOS_INPUT_REPLAY"):
        if "SW(" + name + "," not in sw:
            raise SystemExit(name + " is not in gpu/vk/switches.def")
    with tempfile.TemporaryDirectory() as d:
        exe = os.path.join(d, "input_tape_test")
        subprocess.run([a.cc, "-std=c11", "-Wall", "-Wextra", "-Werror", "-Wno-unused-function", "-O1", "-o", exe,
                        str(ROOT / "tests" / "input_tape_test.c")], check=True)
        subprocess.run([exe, "units"], check=True)
        tape_file = os.path.join(d, "tape.txt")
        env = {k: v for k, v in os.environ.items() if not k.startswith("HOS_INPUT_")}
        out = subprocess.run([exe, "record", tape_file], env=dict(env, HOS_INPUT_RECORD=tape_file), check=True,
                             capture_output=True, text=True).stdout
        if "is written to " + tape_file + " (HOS_INPUT_RECORD)" not in out:
            raise SystemExit("the recording run did not say where the tape goes: " + out)
        lines = Path(tape_file).read_text().split("\n")
        states = [x for x in lines if x and not x.startswith("#")]
        # (the play has 8 edges of buttons and sticks and a sweep of 30000 in steps of 256: far fewer than its 563 reads)
        if not lines[0].startswith("# longshot input tape 1, wall clock") or not 20 < len(states) < 200:
            raise SystemExit("the tape has %d states (a line a read would be 563)" % len(states))
        out = subprocess.run([exe, "replay", tape_file], env=dict(env, HOS_INPUT_REPLAY=tape_file), check=True,
                             capture_output=True, text=True).stdout
        if "states of " + tape_file + " are given back" not in out or "over at" not in out:
            raise SystemExit("the replaying run did not log the tape and its end: " + out)
        subprocess.run([exe, "both", tape_file], env=dict(env, HOS_INPUT_REPLAY=tape_file), check=True, capture_output=True)
        # (replay set: nothing is recorded, even with both switches)
        before = Path(tape_file).read_bytes()
        out = subprocess.run([exe, "replay", tape_file], env=dict(env, HOS_INPUT_REPLAY=tape_file, HOS_INPUT_RECORD=tape_file),
                             check=True, capture_output=True, text=True).stdout
        if Path(tape_file).read_bytes() != before or "HOS_INPUT_RECORD is left out" not in out:
            raise SystemExit("recording was not left out while replaying")
        # (a second start with the switch still set: the first tape stays, the new one is tape.txt.1)
        out = subprocess.run([exe, "record", tape_file], env=dict(env, HOS_INPUT_RECORD=tape_file), check=True,
                             capture_output=True, text=True).stdout
        if Path(tape_file).read_bytes() != before or not os.path.exists(tape_file + ".1") or tape_file + ".1 (HOS" not in out:
            raise SystemExit("a second recording wrote over the first tape")
        # (a tape that is not there: said, and the run goes on with no input from it)
        gone = os.path.join(d, "none.txt")
        r = subprocess.run([exe, "record", gone], env=dict(env, HOS_INPUT_REPLAY=gone), capture_output=True, text=True)
        if r.returncode or "nothing is given back" not in r.stdout:
            raise SystemExit("a missing tape was not handled: " + r.stdout + r.stderr)
    print("ok: the tape gives the play back, keeps a script's presses, and is never written over")
    return 0


if __name__ == "__main__":
    sys.exit(main())
