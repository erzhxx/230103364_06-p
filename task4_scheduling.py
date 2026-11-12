import math
import time
import multiprocessing as mp
from harness import emit_verify_tag
from config import *

N = max(100, int(8000 * SCALE))

def work(i):
    x = 0.5
    for _ in range(1 + int((i / 40) ** 2)):
        x = math.sin(x) + math.cos(x)
        x = math.sqrt(abs(x) + 1.0)
    return x

def block_worker(t, p, tw):
    t0 = time.perf_counter()
    for i in range(t * N // p, (t + 1) * N // p):
        work(i)
    tw[t] = time.perf_counter() - t0

def cyclic_worker(t, p, tw):
    t0 = time.perf_counter()
    for i in range(t, N, p):
        work(i)
    tw[t] = time.perf_counter() - t0

def dyn_worker(t, p, tw, counter, C):
    t0 = time.perf_counter()
    while True:
        with counter.get_lock():
            s = counter.value
            counter.value = s + C
        if s >= N:
            break
        for i in range(s, min(s + C, N)):
            work(i)
    tw[t] = time.perf_counter() - t0

def run(kind, C=0):
    p = P_PHYS
    tw = mp.Array("d", p)
    counter = mp.Value("i", 0)
    if kind == "block":
        procs = [mp.Process(target=block_worker, args=(t, p, tw)) for t in range(p)]
    elif kind == "cyclic":
        procs = [mp.Process(target=cyclic_worker, args=(t, p, tw)) for t in range(p)]
    else:
        procs = [mp.Process(target=dyn_worker, args=(t, p, tw, counter, C)) for t in range(p)]
    t0 = time.perf_counter()
    for pr in procs:
        pr.start()
    for pr in procs:
        pr.join()
    wall = (time.perf_counter() - t0) * 1e3
    ts = list(tw)
    lam = max(ts) / (sum(ts) / p)
    return wall, lam

def median_run(kind, C=0, runs=min(RUNS, 3)):
    res = sorted(run(kind, C) for _ in range(runs))
    return res[len(res) // 2]       # прогон с медианным T_wall

def main():
    print(f"## Scheduling (N = {N}, p = {P_PHYS})\n")
    print(header("strategy", "T_wall ms", "lambda"))
    wb, lb = median_run("block")
    print(row("block static", f"{wb:.1f}", f"{lb:.3f}"))
    wc, lc = median_run("cyclic")
    print(row("cyclic static", f"{wc:.1f}", f"{lc:.3f}"))
    dyn = {}
    for C in (1, 8, 64, 512):
        w, l = median_run("dynamic", C)
        dyn[C] = w
        print(row(f"dynamic C={C}", f"{w:.1f}", f"{l:.3f}"))
    Cb = min(dyn, key=dyn.get)
    print(f"\nC* = {Cb}")
    print()
    print(emit_verify_tag("PHASE4", STUDENT_ID, wb, dyn[Cb]))

if __name__ == "__main__":
    main()
