"""Solve a folder of CSVs, or benchmark greedy against CP-SAT over ten seeds."""
import argparse
import json
import platform
import time
from pathlib import Path

import pandas as pd

from . import generate
from .baseline import greedy
from .score import soft, violations
from .solver import solve
from .validate import build


def load(folder):
    return build(*(pd.read_csv(Path(folder) / f"{n}.csv") for n in ("courses", "rooms", "blocked")))


def benchmark(seeds=10, seconds=10.0):
    rows = []
    for seed in range(seeds):
        p = build(*generate.make(seed))
        t = time.perf_counter()
        g, missed = greedy(p)
        g_time = time.perf_counter() - t
        t = time.perf_counter()
        r = solve(p, seconds=seconds, seed=seed)
        s_time = time.perf_counter() - t
        rows.append({
            "seed": seed, "lectures": len(p.lectures),
            "greedy": {"scheduled": len(g) / len(p.lectures), "seconds": g_time, **soft(p, g)},
            "cpsat": {"status": r["status"], "scheduled": len(r["schedule"]) / len(p.lectures), "seconds": s_time,
                      "hard_violations": len(violations(p, r["schedule"])), **soft(p, r["schedule"])},
        })
    return {"seconds_limit": seconds, "device": f"CPU, Python {platform.python_version()}", "seeds": rows}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data/sample")
    ap.add_argument("--benchmark", action="store_true")
    a = ap.parse_args()
    if a.benchmark:
        out = benchmark()
        Path("reports").mkdir(exist_ok=True)
        Path("reports/metrics.json").write_text(json.dumps(out, indent=2))
        print(json.dumps(out, indent=2))
    else:
        p = load(a.data)
        r = solve(p)
        print(r["status"], r["reasons"] or soft(p, r["schedule"]))
        for lid, place in sorted(r["schedule"].items()):
            print(lid, *place)
