import multiprocessing as mp
from multiprocessing import shared_memory
from harness import run_benchmark, emit_verify_tag
from config import *

BUF = 64 * 10 ** 6
FLOPS_PER_WORKER = int(6.0e7 * SCALE)
N = 256

# ---------- 3A: bandwidth ----------
def bw_worker(na, nb, s, e):
    a = shared_memory.SharedMemory(name=na)
    b = shared_memory.SharedMemory(name=nb)
    mv_a, mv_b = a.buf, b.buf
    mv_a[s:e] = mv_b[s:e]
    del mv_a, mv_b
    a.close()
    b.close()

# ---------- 3A: compute (unrolled 16-variable FMA) ----------
_src = "def fma_loop(iters):\n"
_src += "    " + "; ".join(f"a{i} = {1.0 + i * 0.01}" for i in range(16)) + "\n"
_src += "    m = 0.9999999; c = 1e-7\n    for _ in range(iters):\n"
for _i in range(16):
    _src += f"        a{_i} = a{_i} * m + c\n"
_src += "    return " + " + ".join(f"a{i}" for i in range(16)) + "\n"
exec(_src)

def fma_worker(iters):
    fma_loop(iters)

# ---------- 3B: GEMM ----------
def gemm_worker(variant, names, r0, r1, BS):
    shms = [shared_memory.SharedMemory(name=n) for n in names]
    A, B, C = [s.buf.cast("d") for s in shms]
    if variant == 1:
        for i in range(r0, r1):
            ib = i * N
            for j in range(N):
                s = 0.0
                for k in range(N):
                    s += A[ib + k] * B[k * N + j]
                C[ib + j] = s
    elif variant == 2:
        for i in range(r0, r1):
            ib = i * N
            for j in range(N):
                C[ib + j] = 0.0
            for k in range(N):
                a_ik = A[ib + k]
                kb = k * N
                for j in range(N):
                    C[ib + j] += a_ik * B[kb + j]
    else:
        for i in range(r0, r1):
            for j in range(N):
                C[i * N + j] = 0.0
        for ii in range(r0, r1, BS):
            for jj in range(0, N, BS):
                for kk in range(0, N, BS):
                    for i in range(ii, min(ii + BS, r1)):
                        ib = i * N
                        for k in range(kk, min(kk + BS, N)):
                            a_ik = A[ib + k]
                            kb = k * N
                            for j in range(jj, min(jj + BS, N)):
                                C[ib + j] += a_ik * B[kb + j]
    for v in (A, B, C):
        v.release()
    for s in shms:
        s.close()

def run_gemm(variant, names, BS=0):
    base, rem = divmod(N, P_PHYS)
    procs, r0 = [], 0
    for w in range(P_PHYS):
        r1 = r0 + base + (1 if w < rem else 0)
        procs.append(mp.Process(target=gemm_worker, args=(variant, names, r0, r1, BS)))
        r0 = r1
    for p in procs:
        p.start()
    for p in procs:
        p.join()

def main():
    # ----- 3A -----
    a = shared_memory.SharedMemory(create=True, size=BUF)
    b = shared_memory.SharedMemory(create=True, size=BUF)
    a.buf[:BUF] = bytes(BUF)
    b.buf[:BUF] = b"\x01" * BUF
    step = BUF // P_PHYS

    def bw_trial():
        ps = [mp.Process(target=bw_worker,
                         args=(a.name, b.name, w * step, BUF if w == P_PHYS - 1 else (w + 1) * step))
              for w in range(P_PHYS)]
        for p in ps:
            p.start()
        for p in ps:
            p.join()

    st = run_benchmark(bw_trial, WARMUP, RUNS)
    BW = 2 * BUF / ((st.median_ms / 1e3) * 1e9)
    a.close(); a.unlink(); b.close(); b.unlink()

    iters = FLOPS_PER_WORKER // 32      # 16 FMA x 2 FLOP
    def fma_trial():
        ps = [mp.Process(target=fma_worker, args=(iters,)) for _ in range(P_PHYS)]
        for p in ps:
            p.start()
        for p in ps:
            p.join()

    st = run_benchmark(fma_trial, WARMUP, RUNS)
    PEAK = P_PHYS * FLOPS_PER_WORKER / ((st.median_ms / 1e3) * 1e9)
    ridge = PEAK / BW
    print("## Roofline ceilings\n")
    print(f"BW_sustained = {BW:.3f} GB/s\nP_sustained = {PEAK:.4f} GFLOP/s\nRidge I* = {ridge:.4f} FLOP/B\n")

    # ----- 3B -----
    names = []
    shs = [shared_memory.SharedMemory(create=True, size=N * N * 8) for _ in range(5)]  # A,B,C1,C2,C3
    A, B = shs[0].buf.cast("d"), shs[1].buf.cast("d")
    for i in range(N * N):
        A[i] = ((i * 7919) % 1000) / 1000.0
        B[i] = ((i * 104729) % 997) / 997.0
    A.release(); B.release()
    nA, nB, nC1, nC2, nC3 = [s.name for s in shs]

    gf = lambda ms: 2 * N ** 3 / ((ms / 1e3) * 1e9)
    st1 = run_benchmark(lambda: run_gemm(1, (nA, nB, nC1)), WARMUP, RUNS)
    st2 = run_benchmark(lambda: run_gemm(2, (nA, nB, nC2)), WARMUP, RUNS)
    g1, g2 = gf(st1.median_ms), gf(st2.median_ms)

    print(f"## GEMM N={N}, p={P_PHYS}\n")
    print(header("variant", "median ms", "IQR ms", "GFLOP/s"))
    print(row("V1 naive ijk", f"{st1.median_ms:.1f}", f"{st1.iqr_ms:.1f}", f"{g1:.5f}"))
    print(row("V2 ikj", f"{st2.median_ms:.1f}", f"{st2.iqr_ms:.1f}", f"{g2:.5f}"))

    best = (0.0, 0)
    sweep = []
    for BS in (8, 16, 32, 64, 96, 128):
        st3 = run_benchmark(lambda: run_gemm(3, (nA, nB, nC3), BS), WARMUP, RUNS)
        g3 = gf(st3.median_ms)
        sweep.append((BS, st3, g3))
        if g3 > best[0]:
            best = (g3, BS)
        if BS == 8:   # проверка корректности
            c2, c3 = shs[3].buf.cast("d"), shs[4].buf.cast("d")
            err = max(abs(c3[i] - c2[i]) for i in range(N * N))
            c2.release(); c3.release()
            assert err < 1e-9, f"V3 != V2, err={err}"
            print(row("check max|C3-C2|", f"{err:.2e}", "", ""))
    print()
    print(header("BS", "W_tile KB", "I=BS/12", "median ms", "IQR ms", "GFLOP/s", "roof GFLOP/s"))
    for BS, st3, g3 in sweep:
        I = BS / 12
        print(row(BS, f"{3 * BS * BS * 8 / 1024:.1f}", f"{I:.2f}", f"{st3.median_ms:.1f}",
                  f"{st3.iqr_ms:.1f}", f"{g3:.5f}", f"{min(PEAK, BW * I):.3f}"))
    g3b, BSb = best
    print(f"\nBS* = {BSb}; W_tile = {3 * BSb * BSb * 8 / 1024:.1f} KB "
          f"(L1d = {L1D_KB} KB, L2 = {L2_KB} KB); I_tiled = {BSb / 12:.2f} FLOP/B")
    print("Naive upper-bound intensity (2 FLOP / 16 B) ~ 0.125 FLOP/B")
    print()
    print(emit_verify_tag("PHASE3", STUDENT_ID, g1, g3b))
    for s in shs:
        s.close(); s.unlink()

if __name__ == "__main__":
    main()
