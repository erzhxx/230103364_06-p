"""Общие параметры. Задай через переменные окружения или поправь значения ниже."""
import os
import multiprocessing as mp

STUDENT_ID = int(os.environ.get("STUDENT_ID", "12345678"))   # твой ID (seed)
P_LOG = mp.cpu_count()                                        # логические потоки
P_PHYS = int(os.environ.get("P_PHYS", max(1, P_LOG // 2)))   # физические ядра (из Phase 0!)
L1D_KB = int(os.environ.get("L1D_KB", "32"))
L2_KB = int(os.environ.get("L2_KB", "512"))
LINE_BYTES = int(os.environ.get("LINE_BYTES", "64"))
SCALE = float(os.environ.get("LAB_SCALE", "1.0"))    # 1.0 = размеры из задания (меньше = только для проверки кода)
RUNS = int(os.environ.get("LAB_RUNS", "7"))
WARMUP = int(os.environ.get("LAB_WARMUP", "2"))

def p_list():
    ps, p = [], 1
    while p < P_LOG:
        ps.append(p)
        p *= 2
    ps.append(P_LOG)
    return sorted(set(ps))

def karp_flatt(S, p):
    return (1.0 / S - 1.0 / p) / (1.0 - 1.0 / p)

def row(*cells):
    return "| " + " | ".join(str(c) for c in cells) + " |"

def header(*cols):
    return row(*cols) + "\n" + row(*["---"] * len(cols))
