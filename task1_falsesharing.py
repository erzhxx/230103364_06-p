import ctypes
import multiprocessing as mp
from multiprocessing import shared_memory
from harness import run_benchmark, emit_verify_tag
from config import *

M = int(1.6e7 * SCALE)

def fs_worker(shm_name: str, slot_idx: int, iters: int) -> None:
    shm = shared_memory.SharedMemory(name=shm_name)
    arr = (ctypes.c_uint64 * 512).from_buffer(shm.buf)
    acc = arr[slot_idx]
    for i in range(iters):
        acc = (acc * 6364136223846793005 + (i | 1)) & 0xFFFFFFFFFFFFFFFF
        arr[slot_idx] = acc  # store в общую кэш-линию
    del arr
    shm.close()

def run_fs(name, p, stride):
    iters = M // p
    procs = [mp.Process(target=fs_worker, args=(name, w * stride, iters)) for w in range(p)]
    for pr in procs:
        pr.start()
    for pr in procs:
        pr.join()

def main():
    shm = shared_memory.SharedMemory(create=True, size=4096)
    try:
        # 1) stride sweep при p = P_PHYS
        print(f"## Stride sweep (p = {P_PHYS}, M = {M})\n")
        print(header("stride", "bytes", "median ms", "IQR ms", "Mops/s"))
        med = {}
        for stride in (1, 2, 4, 8, 16, 32):
            if (P_PHYS - 1) * stride >= 512:
                continue
            st = run_benchmark(lambda: run_fs(shm.name, P_PHYS, stride), WARMUP, RUNS)
            med[stride] = st.median_ms
            print(row(stride, stride * 8, f"{st.median_ms:.1f}", f"{st.iqr_ms:.1f}",
                      f"{M / (st.median_ms / 1e3) / 1e6:.2f}"))

        # 2) scaling по p для stride = 1 и 16
        for stride in (1, 16):
            print(f"\n## Process scaling, stride = {stride}\n")
            print(header("p", "T_p ms", "S_p", "E_p", "Karp-Flatt e(p)"))
            T1 = None
            for p in p_list():
                if (p - 1) * stride >= 512:
                    continue
                st = run_benchmark(lambda: run_fs(shm.name, p, stride), WARMUP, RUNS)
                if p == 1:
                    T1 = st.median_ms
                S = T1 / st.median_ms
                e = f"{karp_flatt(S, p):.4f}" if p >= 2 else "-"
                print(row(p, f"{st.median_ms:.1f}", f"{S:.2f}", f"{S / p:.2f}", e))

        print()
        print(emit_verify_tag("PHASE1", STUDENT_ID, med.get(1, 0.0), med.get(16, 0.0)))
    finally:
        shm.close()
        shm.unlink()

if __name__ == "__main__":
    main()
