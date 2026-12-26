"""Seeded instance that is feasible by construction: 12 courses, 4 teachers, 3 rooms, 5x4 slots."""
import argparse
import random
from pathlib import Path

import pandas as pd

from .validate import SLOTS


def make(seed=0, blocked_per_teacher=3):
    rng = random.Random(seed)
    rooms = pd.DataFrame({"room": ["R1", "R2", "Hall"], "capacity": [30, 45, 80]})
    courses, used = [], {}
    for i in range(12):
        teacher, cohort = f"T{i % 4 + 1}", f"C{i % 3 + 1}"
        sessions, enrolment = rng.choice([2, 2, 3]), rng.randint(15, 45)
        courses.append((f"CRS{i + 1:02d}", teacher, cohort, enrolment, sessions))
    for _, teacher, cohort, enrolment, sessions in sorted(courses, key=lambda c: -c[3]):
        fit = [r for r, cap in zip(rooms.room, rooms.capacity) if cap >= enrolment]
        for _ in range(sessions):  # hidden valid placement
            options = [(s, r) for s in SLOTS for r in fit
                       if not {(teacher, s), (cohort, s), (r, s)} & set(used)]
            s, r = rng.choice(options)
            used.update({(teacher, s): 1, (cohort, s): 1, (r, s): 1})
    blocked = []
    for t in sorted({c[1] for c in courses}):
        free = [s for s in SLOTS if (t, s) not in used]
        blocked += [(t, *s) for s in rng.sample(free, blocked_per_teacher)]
    return (pd.DataFrame(courses, columns=["course", "teacher", "cohort", "enrolment", "sessions"]), rooms,
            pd.DataFrame(blocked, columns=["teacher", "day", "period"]))


def write(folder, seed=0):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for name, df in zip(("courses", "rooms", "blocked"), make(seed)):
        df.to_csv(folder / f"{name}.csv", index=False)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="data/sample")
    ap.add_argument("--seed", type=int, default=0)
    a = ap.parse_args()
    write(a.out, a.seed)
    print(f"Wrote {a.out}")
