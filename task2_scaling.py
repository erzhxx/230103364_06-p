import math
import time
import statistics
import multiprocessing as mp
from harness import emit_verify_tag
from config import *

N_STRONG = int(1.2e6 * SCALE)
N0 = int(2.0e5 * SCALE)

def stage_a(n):
    """Stage A: 10 sin/sqrt операций на элемент (5 x (sin + sqrt))."""
    acc = 0.0
    for i in range(n):
        x = i * 1e-3
        for _ in range(5):
            x = math.sqrt(abs(math.sin(x)) + 1.0)
        acc += x
    return acc

def stage_b_chunk(se):
    """Stage B: ~30 FMA/trig операций на элемент (10 x (fma, sin, cos)), без общих записей."""
    s, e = se
    acc = 0.0
    for i in range(s, e):
        x = i * 1e-3
        for _ in range(10):
            x = x * 0.9999 + 0.5
            x = math.sin(x) * 1.5 + math.cos(x)
        acc += x
    return acc

def trial(p, N, pool):
    t0 = time.perf_counter()
    stage_a(int(0.05 * N))
    t1 = time.perf_counter()
    step = N // p
    chunks = [(w * step, N if w == p - 1 else (w + 1) * step) for w in range(p)]
    pool.map(stage_b_chunk, chunks, chunksize=1)
    t2 = time.perf_counter()
    return (t1 - t0) * 1e3, (t2 - t0) * 1e3

def bench(p, N):
    pool = mp.Pool(processes=p)               # пул создан ВНЕ измеряемого цикла
    try:
        pool.map(stage_b_chunk, [(0, 50)] * p, chunksize=1)   # прогрев пула
        for _ in range(WARMUP):
            trial(p, N, pool)
        res = [trial(p, N, pool) for _ in range(RUNS)]
    finally:
        pool.close()
        pool.join()
    return (statistics.median(r[0] for r in res), statistics.median(r[1] for r in res))

def main():
    # ---- strong ----
    print(f"## Strong scaling (N = {N_STRONG})\n")
    print(header("p", "T_p ms", "S_p", "E_p"))
    strong = {}
    for p in range(1, P_LOG + 1):
        ta, tt = bench(p, N_STRONG)
        strong[p] = (ta, tt)
        S = strong[1][1] / tt
        print(row(p, f"{tt:.1f}", f"{S:.2f}", f"{S / p:.2f}"))
    s_frac = strong[1][0] / strong[1][1]
    S_strong = strong[1][1] / strong[P_LOG][1]
    print(f"\nserial fraction s = T_A(1)/T_1 = {s_frac:.4f}; Amdahl cap S_inf = {1 / s_frac:.2f}; "
          f"observed S(P_log) = {S_strong:.2f}")

    # ---- weak ----
    print(f"\n## Weak scaling (N0 = {N0} на воркер)\n")
    print(header("p", "N(p)", "T_p ms", "E_weak", "alpha", "S_Gustafson"))
    weak = {}
    for p in range(1, P_LOG + 1):
        ta, tt = bench(p, p * N0)
        weak[p] = (ta, tt)
        alpha = ta / tt
        print(row(p, p * N0, f"{tt:.1f}", f"{weak[1][1] / tt:.2f}", f"{alpha:.4f}",
                  f"{p - alpha * (p - 1):.2f}"))
    a_last = weak[P_LOG][0] / weak[P_LOG][1]
    S_gus = P_LOG - a_last * (P_LOG - 1)

    # ---- inflection ----
    if P_PHYS < P_LOG and P_PHYS >= 2:
        S = lambda p: strong[1][1] / strong[p][1]
        d_before = S(P_PHYS) - S(P_PHYS - 1)
        d_after = S(P_PHYS + 1) - S(P_PHYS)
        print(f"\nMarginal speedup: {P_PHYS - 1}->{P_PHYS}: {d_before:.3f}; "
              f"{P_PHYS}->{P_PHYS + 1}: {d_after:.3f}; "
              f"drop = {100 * (1 - d_after / d_before):.1f}%" if d_before else "")
    print()
    print(emit_verify_tag("PHASE2", STUDENT_ID, S_strong, S_gus))

if __name__ == "__main__":
    main()
