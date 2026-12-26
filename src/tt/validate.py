"""Read the three CSVs, expand lectures and explain impossible requests before solving."""
from dataclasses import dataclass

import pandas as pd

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"]
PERIODS = [1, 2, 3, 4]
SLOTS = [(d, p) for d in DAYS for p in PERIODS]
NEEDED = {"courses": ["course", "teacher", "cohort", "enrolment", "sessions"],
          "rooms": ["room", "capacity"], "blocked": ["teacher", "day", "period"]}


@dataclass(frozen=True)
class Lecture:
    id: str
    course: str
    teacher: str
    cohort: str
    enrolment: int


@dataclass
class Problem:
    lectures: list
    rooms: dict  # room -> capacity
    blocked: set  # (teacher, (day, period))

    def rooms_for(self, lec):
        return [r for r, c in self.rooms.items() if c >= lec.enrolment]

    def slots_for(self, lec):
        return [s for s in SLOTS if (lec.teacher, s) not in self.blocked]


def build(courses: pd.DataFrame, rooms: pd.DataFrame, blocked: pd.DataFrame) -> Problem:
    for name, df in (("courses", courses), ("rooms", rooms), ("blocked", blocked)):
        missing = [c for c in NEEDED[name] if c not in df.columns]
        if missing:
            raise ValueError(f"{name}.csv is missing columns {missing}")
    for col, df in (("course", courses), ("room", rooms)):
        if df[col].duplicated().any():
            raise ValueError(f"Duplicate {col} IDs")
    if (courses[["enrolment", "sessions"]] < 1).any().any():
        raise ValueError("enrolment and sessions must be positive")
    teachers = set(courses["teacher"])
    orphan = set(blocked["teacher"]) - teachers
    if orphan:
        raise ValueError(f"blocked.csv names unknown teachers: {sorted(orphan)}")
    bad = [(r.day, r.period) for r in blocked.itertuples() if (r.day, r.period) not in SLOTS]
    if bad:
        raise ValueError(f"Unknown day/period in blocked.csv: {bad}")
    lectures = [Lecture(f"{c.course}-{i + 1}", c.course, c.teacher, c.cohort, int(c.enrolment))
                for c in courses.itertuples() for i in range(int(c.sessions))]
    return Problem(lectures, dict(zip(rooms["room"], rooms["capacity"].astype(int))),
                   {(r.teacher, (r.day, int(r.period))) for r in blocked.itertuples()})


def conflicts(p: Problem, locks: dict) -> list:
    """locks: lecture id -> (day, period, room or None). Returns human-readable proofs."""
    out, lec = [], {x.id: x for x in p.lectures}
    for x in p.lectures:
        if not p.rooms_for(x):
            out.append(f"{x.id}: no room holds {x.enrolment} students")
    for attr, label in (("teacher", "teacher"), ("cohort", "cohort")):
        for key in {getattr(x, attr) for x in p.lectures}:
            mine = [x for x in p.lectures if getattr(x, attr) == key]
            free = set().union(*(p.slots_for(x) for x in mine))
            if len(mine) > len(free):
                out.append(f"{label} {key} needs {len(mine)} slots but only {len(free)} are available")
    used = {}
    for lid, (day, period, room) in locks.items():
        if lid not in lec:
            out.append(f"lock on unknown lecture {lid}")
            continue
        x, slot = lec[lid], (day, period)
        if slot not in SLOTS:
            out.append(f"{lid}: unknown slot {day} {period}")
        elif slot not in p.slots_for(x):
            out.append(f"{lid}: teacher {x.teacher} is blocked on {day} {period}")
        if room is not None and room not in p.rooms_for(x):
            out.append(f"{lid}: room {room} is unknown or too small")
        for kind, key in (("teacher", x.teacher), ("cohort", x.cohort), ("room", room)):
            if key is None:
                continue
            other = used.setdefault((kind, key, slot), lid)
            if other != lid:
                out.append(f"{kind} conflict on {day} {period}: {other} and {lid} are both locked with {key}")
    return out
