"""The PS5 build compiles the lift's hot pieces at -O2 and the other lifted chunks at -O1.

- lifted_chunks: every code_*.c of the lift; once code_hot.c is split (code_hot.c.whole beside the pieces) the pieces and not
  the whole file as well; files kept beside a chunk (code_045.c.antes-ocb) are not sources;
- hot_flags: the lifted game's flags with -O1 turned to RX_HOT_OPT (O2 unset), nothing else changed;
- jobs_for: a hot piece's job has the hot flags, a chunk's and the lift's other files' have the game's; with no hot list
  every job is as before.

python -I -B tests/test_ps5_hot_pieces.py
"""
import importlib.util
import os
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load(hot_opt=None):
    if hot_opt is None:
        os.environ.pop("RX_HOT_OPT", None)
    else:
        os.environ["RX_HOT_OPT"] = hot_opt
    spec = importlib.util.spec_from_file_location("ps5_build_under_test", ROOT / "ps5" / "build.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def jobs_of(m, names):
    with tempfile.TemporaryDirectory() as d:
        gen = Path(d) / "gen"
        rt64 = Path(d) / "rt64"
        gen.mkdir(), rt64.mkdir()
        for n in names:
            (gen / n).write_text("")
        m.GEN = str(gen)
        # (the folder made for this call is in the flags' -I: named the same in every call's result, so two calls compare)
        return {os.path.basename(s): [f.replace(d, "<lift>") for f in fl]
                for s, _, fl, _ in m.jobs_for(str(rt64), str(Path(d) / "out-gen")) if s.startswith(str(gen))}


def main():
    m = load()
    lift = ["a64_table.c", "a64_fpx.h", "code_000.c", "code_045.c", "code_045.c.antes-ocb", "functions.txt"]
    split = lift + ["code_hot.c.whole", "code_hot_0.c", "code_hot_1.c", "a64_hot_fp.inc"]
    fl = ["-I/x", "-O1", "-mcx16", "-DA64_POLLING"]
    plain, hot = jobs_of(m, lift), jobs_of(m, split)
    whole = jobs_of(m, lift + ["code_hot.c"])
    both = jobs_of(m, split + ["code_hot.c"])
    o1 = load("O1")
    checks = [
        (m.lifted_chunks(lift) == ["code_000.c", "code_045.c"], "with no hot list the chunks are not the lift's code_*.c"),
        (m.lifted_chunks(split) == ["code_000.c", "code_045.c", "code_hot_0.c", "code_hot_1.c"], "the hot pieces are not among the chunks"),
        (m.lifted_chunks(split + ["code_hot.c"]) == m.lifted_chunks(split), "a split code_hot.c is compiled beside its pieces"),
        (m.lifted_chunks(lift + ["code_hot.c"]) == ["code_000.c", "code_045.c", "code_hot.c"], "an unsplit code_hot.c is left out"),
        (m.hot_piece("code_hot.c") and m.hot_piece("code_hot_7.c") and not m.hot_piece("code_000.c")
         and not m.hot_piece("code_hot.c.whole"), "hot_piece does not tell the hot pieces from the chunks"),
        (m.hot_flags(fl) == ["-I/x", "-O2", "-mcx16", "-DA64_POLLING"], "hot_flags is not the game's flags at -O2"),
        (o1.hot_flags(fl) == fl, "RX_HOT_OPT=O1 does not leave the hot pieces at -O1"),
        (plain["code_000.c"].count("-O1") == 1 and "-O2" not in plain["code_000.c"], "a lifted chunk is not at -O1"),
        ("code_hot_0.c" not in plain and "code_hot.c" not in plain, "a hot piece with no hot list"),
        (hot["code_000.c"] == plain["code_000.c"] and hot["a64_table.c"] == plain["a64_table.c"],
         "the hot list changes the other lifted files' flags"),
        (hot["code_hot_0.c"] == m.hot_flags(plain["code_000.c"]) and hot["code_hot_0.c"].count("-O2") == 1
         and "-O1" not in hot["code_hot_1.c"], "a hot piece is not built at -O2 with the game's other flags"),
        ("-DA64_WRITE_TRACK" in hot["code_hot_0.c"] and "-DA64_POLLING" in hot["code_hot_0.c"],
         "a hot piece lost the lifted game's defines"),
        ("-O2" in whole["code_hot.c"] and "-O1" not in whole["code_hot.c"], "an unsplit code_hot.c is not built at -O2"),
        ("code_hot.c" not in both and "code_hot_0.c" in both, "a split code_hot.c has a job beside its pieces'"),
        ("code_045.c.antes-ocb" not in plain and sorted(n for n in plain if n.startswith("code_")) == ["code_000.c", "code_045.c"],
         "a file kept beside a chunk is compiled"),
    ]
    bad = [why for ok, why in checks if not ok]
    for why in bad:
        print("FAIL: " + why)
    if bad:
        sys.exit(1)
    print("PASS: the PS5 build compiles the lift's hot pieces at -O2, the other chunks at -O1, and a split code_hot.c once")


if __name__ == "__main__":
    main()
