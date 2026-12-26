"""Greedy: most constrained lecture first. A failure here proves nothing."""


def greedy(p):
    order = sorted(p.lectures, key=lambda x: len(p.slots_for(x)) * len(p.rooms_for(x)))
    used, schedule, unscheduled = set(), {}, []
    for x in order:
        for slot in p.slots_for(x):
            if ("t", x.teacher, slot) in used or ("c", x.cohort, slot) in used:
                continue
            room = next((r for r in sorted(p.rooms_for(x), key=p.rooms.get) if ("r", r, slot) not in used), None)
            if room:
                schedule[x.id] = (*slot, room)
                used |= {("t", x.teacher, slot), ("c", x.cohort, slot), ("r", room, slot)}
                break
        else:
            unscheduled.append(x.id)
    return schedule, unscheduled
