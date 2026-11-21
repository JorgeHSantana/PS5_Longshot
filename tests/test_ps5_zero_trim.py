"""The console's zero trim, read from the source (game-free): host/ps5/win32_ps5.c.

With HOS_PS5_ZERO_TRIM=1 (off unless set), while less direct memory is free than HOS_PS5_ZERO_TRIM_ROOM_MB, guest units that
hold only zeros are unmapped and their direct memory kept for the window's next commits; a touch backs them again with
zeros. What makes that safe is an order of steps, checked here:
- a run is unmapped before its zeros are trusted: it is read through a mapping of its own after the unmap, and mapped back
  as it was, not zeroed, when it holds anything;
- its units stay committed in the table until then, so a touch is tried again and not committed afresh over them;
- units under a GPU import are left alone, and the renderer is asked before the window's lock is taken, not under it;
- units hos_ps5_commit_now asked for lately are left alone, and it marks them under the lock, committed already or not;
- a unit touched again after a trim is kept from then on.

python -I -B tests/test_ps5_zero_trim.py
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def block(text, signature):
    start = text.index(signature)
    brace = text.index("{", start)
    depth, end = 1, brace + 1
    while depth:
        depth += (text[end] == "{") - (text[end] == "}")
        end += 1
    return text[start:end]


def main():
    host = (ROOT / "host/ps5/win32_ps5.c").read_text(encoding="utf-8")
    failures = []

    def need(ok, what):
        if not ok:
            failures.append(what)

    on = block(host, "static int zero_trim_on(void)")
    need('getenv("HOS_PS5_ZERO_TRIM")' in on and 'strcmp(e, "0") != 0' in on and "return e && *e" in on, "it is off unless HOS_PS5_ZERO_TRIM is set, and off for 0")
    start = block(host, "static void zero_trim_start(void)")
    need(start.index("if (!zero_trim_on()) return;") < start.index("calloc(") < start.index("pthread_create"), "off: no thread, no tables")
    floor = block(host, "void hos_ps5_memory_floor_start(void)")
    need("zero_trim_start();" in floor, "it starts where the floor does, after longshot_env.txt is read")

    cand = block(host, "static int trim_candidate(uint64_t k)")
    need("unit_state[k] != U_COMMITTED" in cand and "unit_trim[k] == 2" in cand, "only committed units, and none touched again after a trim")
    need("trim_pass_no - unit_pin[k] < TRIM_PIN_PASSES" in cand, "a unit hos_ps5_commit_now asked for lately is left alone")
    need("(prot & rw) != rw" in cand, "a unit the game made read-only or unreadable is left alone")

    p = block(host, "static uint64_t zero_trim_pass(uint64_t *changed, uint64_t *held)")
    need(p.index("rx_guest_imported(") < p.index("pthread_mutex_lock(&window_lock)"), "the renderer is asked before the window's lock is taken")
    locked = p[p.index("pthread_mutex_lock(&window_lock)"):p.index("pthread_mutex_unlock(&window_lock)")]
    need("rx_guest_imported(" not in locked, "the renderer is not asked under the window's lock")
    need("imported[(k - u) / TRIM_SPAN] || !trim_candidate(k)" in locked, "a unit under an import is left alone")
    order = [locked.index(s) for s in ("sceKernelMunmap(place, n * UNIT)", "direct_reads_zero(phys, n * UNIT) == 1",
                                       "__atomic_store_n(&unit_state[k + j], U_RESERVED", "free_units[free_count++]")]
    need(order == sorted(order), "unmapped, then read through its own mapping, and only then reserved in the table and given back")
    back = locked[locked.index("} else {"):]
    need("sceKernelMapDirectMemory(&at, n * UNIT" in back and "PS5_KERNEL_MAP_FIXED, phys, UNIT" in back and "memset" not in back,
         "a run that holds anything is mapped back where it was, with what it holds")
    need("unit_trim[k + j] = 1;" in locked, "a trimmed unit is marked")

    commit = block(host, "static int commit_units(uintptr_t lo, uintptr_t hi)")
    need("if (unit_trim && unit_trim[u + k] == 1) unit_trim[u + k] = 2, trim_refaults++;" in commit, "a unit touched again after a trim is kept from then on")
    now = block(host, "int hos_ps5_commit_now(void *addr, size_t size)")
    need(now.index("pthread_mutex_lock(&window_lock)") < now.index("unit_pin[u] = trim_pass_no;") < now.index("commit_units_wait("),
         "hos_ps5_commit_now marks its units under the lock before it commits, committed already or not")

    signal = (ROOT / "host/posix/win32_posix.c").read_text(encoding="utf-8")
    need("if (sig == SIGSEGV && !(uc->uc_mcontext.mc_err & 1) && hos_ps5_unit_backed((uintptr_t)si->si_addr)) return;" in signal,
         "a touch of a unit unmapped for its look is no longer tried again by the signal handler")
    watch = block(host, "static void *zero_trim_watch(void *unused)")
    need(watch.index("if (!__atomic_load_n(&window_reserved, __ATOMIC_ACQUIRE)) continue;") < watch.index("zero_trim_pass("),
         "no pass before the window is reserved (the floor starts before the game reserves it)")
    need("if (room >= line) continue;" in watch and '"HOS_PS5_ZERO_TRIM_ROOM_MB", 1536' in watch, "it only acts while memory is short")
    for f in failures:
        print("FAIL:", f)
    if failures:
        return 1
    print("PASS: the zero trim unmaps before it trusts, maps back what is not zeros, and leaves imports and fresh buffers alone")
    return 0


if __name__ == "__main__":
    sys.exit(main())
