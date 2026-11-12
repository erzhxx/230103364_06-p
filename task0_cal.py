import time
import multiprocessing as mp
from harness import emit_verify_tag
from config import STUDENT_ID

def main():
    n = 10 ** 6
    pc = time.perf_counter_ns
    t0 = pc()
    for _ in range(n):
        pc()
    avg_ns = (pc() - t0) / n
    print(f"mp.cpu_count() = {mp.cpu_count()}")
    print(f"avg perf_counter_ns() call latency over {n} calls = {avg_ns:.2f} ns")
    print(emit_verify_tag("PHASE0", STUDENT_ID, float(mp.cpu_count()), avg_ns))

if __name__ == "__main__":
    main()
