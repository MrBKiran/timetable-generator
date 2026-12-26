import pandas as pd
import pytest

from tt import generate
from tt.baseline import greedy
from tt.score import violations
from tt.solver import solve
from tt.validate import build


def tiny(courses, rooms=(("A", 30), ("B", 30)), blocked=()):
    return build(pd.DataFrame(courses, columns=["course", "teacher", "cohort", "enrolment", "sessions"]),
                 pd.DataFrame(rooms, columns=["room", "capacity"]),
                 pd.DataFrame(blocked, columns=["teacher", "day", "period"]))


def test_worked_example_duplicate_locks():
    p = tiny([("X", "T", "C1", 10, 1), ("Y", "T", "C2", 10, 1)])
    r = solve(p, {"X-1": ("Mon", 1, "A"), "Y-1": ("Mon", 1, "B")})
    assert r["status"] == "infeasible"
    assert any("teacher conflict" in m and "X-1" in m and "Y-1" in m for m in r["reasons"])
    locks = {"X-1": ("Mon", 1, "A"), "Y-1": ("Mon", 2, "B")}
    r = solve(p, locks)
    assert r["status"] == "optimal" and violations(p, r["schedule"], locks) == []


def test_no_room_and_exact_capacity():
    assert solve(tiny([("X", "T", "C", 31, 1)]))["status"] == "infeasible"
    assert solve(tiny([("X", "T", "C", 30, 1)]))["status"] == "optimal"


def test_same_teacher_in_different_cohorts_never_overlaps():
    p = tiny([("X", "T", "C1", 10, 3), ("Y", "T", "C2", 10, 3)])
    s = solve(p)["schedule"]
    assert len({v[:2] for v in s.values()}) == 6


def test_checker_rejects_a_corrupted_grid():
    p = build(*generate.make(1))
    s = solve(p)["schedule"]
    assert violations(p, s) == []
    a, b = [x.id for x in p.lectures if x.teacher == "T1"][:2]
    s[b] = s[a]
    assert any("clash" in v for v in violations(p, s))


def test_greedy_output_is_valid_and_bad_ids_rejected():
    p = build(*generate.make(2))
    s, missed = greedy(p)
    assert [v for v in violations(p, s) if not v.startswith("unscheduled")] == []
    with pytest.raises(ValueError, match="unknown teachers"):
        tiny([("X", "T", "C", 1, 1)], blocked=[("Nobody", "Mon", 1)])
