"""Independent checker and soft score. Deliberately shares no logic with the solver."""


def violations(p, schedule, locks=None):
    lec = {x.id: x for x in p.lectures}
    out = [f"unscheduled: {i}" for i in lec if i not in schedule]
    seen = {}
    for lid, (day, period, room) in schedule.items():
        x = lec.get(lid)
        if x is None:
            out.append(f"unknown lecture {lid}")
            continue
        if room not in p.rooms or p.rooms[room] < x.enrolment:
            out.append(f"{lid}: room {room} too small or unknown")
        if (x.teacher, (day, period)) in p.blocked:
            out.append(f"{lid}: teacher blocked")
        for key in (("teacher", x.teacher), ("cohort", x.cohort), ("room", room)):
            other = seen.setdefault((*key, day, period), lid)
            if other != lid:
                out.append(f"{key[0]} clash: {other} and {lid}")
    for lid, (day, period, room) in (locks or {}).items():
        got = schedule.get(lid)
        if got and (got[:2] != (day, period) or (room and got[2] != room)):
            out.append(f"{lid}: lock not honoured")
    return out


def soft(p, schedule):
    lec = {x.id: x for x in p.lectures}
    teacher_day, course_day, rooms = {}, {}, {}
    for lid, (day, period, room) in schedule.items():
        x = lec[lid]
        teacher_day.setdefault((x.teacher, day), []).append(period)
        course_day[(x.course, day)] = course_day.get((x.course, day), 0) + 1
        rooms.setdefault(x.course, set()).add(room)
    return {"teacher_gaps": sum(max(v) - min(v) + 1 - len(v) for v in teacher_day.values()),
            "same_day_repeats": sum(n - 1 for n in course_day.values()),
            "room_changes": sum(len(r) - 1 for r in rooms.values())}
