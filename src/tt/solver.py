"""CP-SAT model: one Boolean per feasible (lecture, slot, room)."""
from ortools.sat.python import cp_model

from .validate import DAYS, PERIODS, conflicts


def solve(p, locks=None, seconds=10.0, seed=0):
    locks = locks or {}
    why = conflicts(p, locks)
    if why:
        return {"status": "infeasible", "schedule": {}, "reasons": why}
    m = cp_model.CpModel()
    x = {}
    for lec in p.lectures:
        lock = locks.get(lec.id)
        for s in p.slots_for(lec):
            for r in p.rooms_for(lec):
                if lock and (s != lock[:2] or (lock[2] and r != lock[2])):
                    continue
                x[lec.id, s, r] = m.new_bool_var(f"{lec.id}|{s}|{r}")
        m.add_exactly_one(v for k, v in x.items() if k[0] == lec.id)
    by_id = {lec.id: lec for lec in p.lectures}
    cells = {}
    for (lid, s, r), v in x.items():
        for key in (("t", by_id[lid].teacher, s), ("c", by_id[lid].cohort, s), ("r", r, s)):
            cells.setdefault(key, []).append(v)
    for vs in cells.values():
        m.add_at_most_one(vs)

    penalty = []
    for t in {lec.teacher for lec in p.lectures}:  # gaps between a teacher's first and last lecture
        for d in DAYS:
            busy = [sum(cells.get(("t", t, (d, q)), [])) for q in PERIODS]
            for i in range(1, len(PERIODS) - 1):
                before, after, gap = (m.new_bool_var(""), m.new_bool_var(""), m.new_bool_var(""))
                for flag, side in ((before, busy[:i]), (after, busy[i + 1:])):
                    for b in side:
                        m.add(flag >= b)
                    m.add(flag <= sum(side))
                m.add(gap >= before + after - 1 - busy[i])
                penalty.append(3 * gap)
    for course in {lec.course for lec in p.lectures}:
        mine = [(k, v) for k, v in x.items() if by_id[k[0]].course == course]
        for d in DAYS:
            extra = m.new_int_var(0, len(PERIODS), "")
            m.add(extra >= sum(v for k, v in mine if k[1][0] == d) - 1)
            penalty.append(2 * extra)
        for r in p.rooms:
            used = m.new_bool_var("")
            for k, v in mine:
                if k[2] == r:
                    m.add(used >= v)
            penalty.append(used)
    m.minimize(sum(penalty))

    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = seconds
    solver.parameters.random_seed = seed
    status = solver.solve(m)
    name = {cp_model.OPTIMAL: "optimal", cp_model.FEASIBLE: "feasible",
            cp_model.INFEASIBLE: "infeasible"}.get(status, "unknown")
    if name in ("infeasible", "unknown"):
        reason = ("The solver proved no timetable satisfies all hard rules together." if name == "infeasible"
                  else "Time limit reached before a timetable was found; this is not a proof of infeasibility.")
        return {"status": name, "schedule": {}, "reasons": [reason]}
    schedule = {lid: (*s, r) for (lid, s, r), v in x.items() if solver.value(v)}
    return {"status": name, "schedule": schedule, "reasons": []}
