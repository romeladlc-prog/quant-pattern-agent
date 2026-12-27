"""Run each test file and the synthetic validations of both worktrees in parallel."""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path("C:/dev/quant/worktrees")
LOGS = Path("C:/dev/quant/logs/offline")
LOGS.mkdir(parents=True, exist_ok=True)
TREES = ["pr4-875b66b", "pr5-5f89ac6"]
PYTEST = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider"]


def job(tree, name, cmd):
    log, start = LOGS / f"{tree}__{name}.log", time.time()
    with log.open("wb") as f:
        code = subprocess.run(cmd, cwd=ROOT / tree, stdout=f, stderr=subprocess.STDOUT).returncode
    return tree, name, code, time.time() - start, log.read_text("utf-8", "replace")


jobs = []
for t in TREES:
    jobs.append((t, "synthetic", [sys.executable, "-u", "validate_patterns.py", "--synthetic"]))
    jobs.append((t, "collect", PYTEST + ["--collect-only"]))
    for f in sorted((ROOT / t / "tests").rglob("test_*.py")):
        jobs.append((t, f.stem, PYTEST + [f.relative_to(ROOT / t).as_posix()]))

workers = max(2, (os.cpu_count() or 4) // 2)
print("cores", os.cpu_count(), "workers", workers, "jobs", len(jobs))
start = time.time()
with ThreadPoolExecutor(workers) as ex:
    results = list(ex.map(lambda j: job(*j), jobs))
print(f"wall {time.time() - start:.0f}s")
for t in TREES:
    totals = {}
    for tree, name, code, secs, text in results:
        if tree != t:
            continue
        last = (text.strip().splitlines() or [""])[-1]
        print(f"{t} {name}: exit={code} {secs:.0f}s | {last[:200]}")
        if name not in ("synthetic", "collect"):
            for n, kind in re.findall(r"(\d+) (passed|failed|errors?|skipped|xfailed|xpassed)", last):
                totals[kind] = totals.get(kind, 0) + int(n)
    print("TOTAL", t, totals)
