#!/usr/bin/env python3
"""Lossless Scaling's library records into the command buffer directly: the recorder's queue is drained before it does."""
import pathlib
import sys

src = (pathlib.Path(__file__).resolve().parent.parent / "gpu/vk/vk_framegen.cpp").read_text()
mark = "::mkwvk::rec::boundary(::mkwvk::rec::B_DIRECT);"
checks = {}
for call in ("lsfgen.be->RecordShared(cmd)", "lsfgen.be->RecordGeneration(cmd, t)"):
    at = src.index(call)
    line_start = src.rfind("\n", 0, at)
    before = src[src.rfind("\n", 0, line_start) + 1:line_start]
    checks["the boundary is the line before " + call] = mark in before
bad = [k for k, v in checks.items() if not v]
for k in bad:
    print("FAIL:", k)
print("%d of %d checks passed" % (len(checks) - len(bad), len(checks)))
sys.exit(1 if bad else 0)
