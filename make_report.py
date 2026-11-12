"""Собирает lab_report_<ID>.md из out_*.txt и исходников.
Запуск: for t in task0_cal task1_falsesharing task2_scaling task3_roofline_gemm task4_scheduling; do python3 $t.py | tee out_$t.txt; done; python3 make_report.py"""
import os
from config import STUDENT_ID

TASKS = ["task0_cal", "task1_falsesharing", "task2_scaling", "task3_roofline_gemm", "task4_scheduling"]
FILES = ["harness.py", "config.py"] + [t + ".py" for t in TASKS]
out = [f"# Lab report {STUDENT_ID}\n", "## Phase 0 hardware\n",
       "| field | value |\n|---|---|\n| CPU Model | TODO |\n| P_phys | TODO |\n| P_log | TODO |\n"
       "| Cache line | TODO |\n| L1d / L2 / L3 | TODO |\n", "## VERIFY_HASH lines\n"]
tags = []
body = []
for t in TASKS:
    p = f"out_{t}.txt"
    txt = open(p).read() if os.path.exists(p) else "(no output yet)\n"
    tags += [l for l in txt.splitlines() if l.startswith("VERIFY_HASH")]
    body.append(f"### {t}\n\n{txt}\n**Analysis:** TODO (свои выводы)\n")
out += ["```\n" + "\n".join(tags) + "\n```\n", "## Results\n"] + body + ["## Code\n"]
for f in FILES + ["make_report.py"]:
    out.append(f"### {f}\n\n```python\n{open(f).read()}\n```\n")
open(f"lab_report_{STUDENT_ID}.md", "w").write("\n".join(out))
print("written")
