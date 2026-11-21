"""oot_patches.patch_file keeps no patch's copy of the text once it is the current text.

Each patch that changes a file returns a new text. patch_file held every one in a local of its own until it returned:
on code_hot.c (96 MB, 13 patches) 1,380 MiB at the peak, and the lift was killed for memory on an 8 GiB machine. Here:

- every local that becomes the text (`out = name`, `out = name[0]`) is set to None after its last read, before the next
  patch is made;
- a text no patch finds anything in comes back as the same object, with no line said.

python -I -B tests/test_patch_file_memory.py
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    sys.path.insert(0, str(ROOT / "nx2"))
    import kit  # noqa: F401
    import oot_patches
    src = (ROOT / "nx2" / "oot_patches.py").read_text(encoding="utf-8")
    a = src.index("def patch_file(s, name, protect_hearts=False):")
    body = src[a:src.index("\ndef ", a + 10)].split("\n")
    held = []
    taken = 0
    for i, line in enumerate(body):
        m = re.match(r"^\s+out = ([a-z_]+)(\[0\])?$", line)
        if not m or m.group(1) in ("out", "s"):
            continue
        taken += 1
        name = m.group(1)
        let_go = False
        for later in body[i + 1:]:
            if re.match(r"^\s+%s = None\b" % name, later):
                let_go = True
                break
            if re.match(r"^\s+[a-z_]+(, \w+)? = (patch_\w+|fixed_scale)\(", later) or re.match(r"^\s+return\b", later):
                break   # (the next patch is made, or the function ends, with this copy still held)
        if not let_go:
            held.append(name)
    text = '#include "a64.h"\nvoid f_80000000(Ctx *__restrict A64_NOESC c) {\n}\n'
    out, counts, lines = oot_patches.patch_file(text, "code_000.c", True)
    checks = [
        (taken >= 30, "patch_file's patches were not found in its source (%d)" % taken),
        (not held, "a patch's copy of the text is held past the next patch: " + ", ".join(held)),
        (out is text and not lines and not any(counts.values()), "a text with nothing to patch does not come back as it was"),
    ]
    bad = [why for ok, why in checks if not ok]
    for why in bad:
        print("FAIL: " + why)
    if bad:
        sys.exit(1)
    print("PASS: patch_file lets each of its %d patches' copies of the text go before the next patch" % taken)


if __name__ == "__main__":
    main()
