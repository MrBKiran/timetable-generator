// Browser timetable solver: same hard rules and soft score as the Python package, but search instead of CP-SAT.
const TT = (() => {
  const DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri"], PERIODS = [1, 2, 3, 4];
  const SLOTS = DAYS.flatMap((d) => PERIODS.map((p) => d + " " + p));
  const NEEDED = { courses: ["course", "teacher", "cohort", "enrolment", "sessions"], rooms: ["room", "capacity"], blocked: ["teacher", "day", "period"] };

  function build(data) {
    for (const [name, cols] of Object.entries(NEEDED)) {
      const missing = data[name].length ? cols.filter((c) => !(c in data[name][0])) : name === "blocked" ? [] : cols;
      if (missing.length) throw new Error(`${name}.csv is missing columns: ${missing.join(", ")}`);
    }
    const whole = (v) => Number.isInteger(Number(v)) && Number(v) > 0;
    for (const [rows, key] of [[data.courses, "course"], [data.rooms, "room"]])
      if (new Set(rows.map((r) => r[key])).size !== rows.length) throw new Error(`Duplicate ${key} IDs`);
    if (data.courses.some((c) => !whole(c.enrolment) || !whole(c.sessions))) throw new Error("enrolment and sessions must be positive whole numbers");
    if (data.rooms.some((r) => !whole(r.capacity))) throw new Error("capacity must be a positive whole number");
    if (data.courses.reduce((s, c) => s + Number(c.sessions), 0) > 200) throw new Error("This page handles up to 200 lectures a week.");
    const teachers = new Set(data.courses.map((c) => String(c.teacher)));
    const orphan = data.blocked.map((b) => String(b.teacher)).filter((t) => !teachers.has(t));
    if (orphan.length) throw new Error("blocked.csv names unknown teachers: " + [...new Set(orphan)].join(", "));
    const blocked = new Set(data.blocked.map((b) => {
      const slot = b.day + " " + b.period;
      if (!SLOTS.includes(slot)) throw new Error("Unknown day or period in blocked.csv: " + slot);
      return b.teacher + "|" + slot;
    }));
    const lectures = data.courses.flatMap((c) => Array.from({ length: Number(c.sessions) }, (_, i) => ({
      id: `${c.course}-${i + 1}`, course: String(c.course), teacher: String(c.teacher), cohort: String(c.cohort), enrolment: Number(c.enrolment) })));
    const rooms = Object.fromEntries(data.rooms.map((r) => [String(r.room), Number(r.capacity)]));
    return { lectures, rooms, blocked };
  }
  const roomsFor = (p, x) => Object.keys(p.rooms).filter((r) => p.rooms[r] >= x.enrolment);
  const slotsFor = (p, x) => SLOTS.filter((s) => !p.blocked.has(x.teacher + "|" + s));
  const keys = (x, slot, room) => ["teacher " + x.teacher + "|" + slot, "cohort " + x.cohort + "|" + slot, "room " + room + "|" + slot];

  // locks: {lectureId: {slot, room or null}}
  function conflicts(p, locks) {
    const out = [], byId = new Map(p.lectures.map((x) => [x.id, x]));
    for (const x of p.lectures) if (!roomsFor(p, x).length) out.push(`${x.id}: no room holds ${x.enrolment} students`);
    for (const attr of ["teacher", "cohort"])
      for (const key of new Set(p.lectures.map((x) => x[attr]))) {
        const mine = p.lectures.filter((x) => x[attr] === key);
        const free = new Set(mine.flatMap((x) => slotsFor(p, x)));
        if (mine.length > free.size) out.push(`${attr} ${key} needs ${mine.length} slots but only ${free.size} are available`);
      }
    const used = new Map();
    for (const [id, { slot, room }] of Object.entries(locks)) {
      const x = byId.get(id);
      if (!x) { out.push("Pin on unknown lecture " + id); continue; }
      if (!slotsFor(p, x).includes(slot)) out.push(`${id}: teacher ${x.teacher} is blocked on ${slot}`);
      if (room && !roomsFor(p, x).includes(room)) out.push(`${id}: room ${room} is too small or unknown`);
      for (const [kind, key] of [["teacher", x.teacher], ["cohort", x.cohort], ["room", room]]) {
        if (!key) continue;
        const k = `${kind} ${key}|${slot}`;
        if (used.has(k)) out.push(`${kind} conflict on ${slot}: ${used.get(k)} and ${id} are both pinned with ${key}`);
        else used.set(k, id);
      }
    }
    return out;
  }

  function soft(p, schedule) {
    const byId = new Map(p.lectures.map((x) => [x.id, x]));
    const teacherDay = new Map(), courseDay = new Map(), rooms = new Map();
    for (const [id, { slot, room }] of Object.entries(schedule)) {
      const x = byId.get(id), [day, period] = slot.split(" ");
      const t = x.teacher + "|" + day, c = x.course + "|" + day;
      teacherDay.set(t, [...(teacherDay.get(t) || []), Number(period)]);
      courseDay.set(c, (courseDay.get(c) || 0) + 1);
      rooms.set(x.course, (rooms.get(x.course) || new Set()).add(room));
    }
    const sum = (it, f) => [...it].reduce((s, v) => s + f(v), 0);
    return { teacher_gaps: sum(teacherDay.values(), (v) => Math.max(...v) - Math.min(...v) + 1 - v.length),
      same_day_repeats: sum(courseDay.values(), (n) => n - 1), room_changes: sum(rooms.values(), (s) => s.size - 1) };
  }
  const cost = (p, s) => { const v = soft(p, s); return 3 * v.teacher_gaps + 2 * v.same_day_repeats + v.room_changes; };

  function random(seed) {
    return () => { seed = (seed + 0x6d2b79f5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
      t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  }
  const shuffle = (a, rnd) => { for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(rnd() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };

  // Depth-first search, fewest options first. Exhausting it proves there is no timetable.
  function place(p, options, rnd, limit) {
    const used = new Set(), schedule = {};
    let nodes = 0;
    const free = (x) => options.get(x.id).filter((o) => !keys(x, o.slot, o.room).some((k) => used.has(k)));
    function search(left) {
      if (!left.length) return true;
      if (++nodes > limit) throw new Error("limit");
      let best = 0, choices = null;
      for (let i = 0; i < left.length; i++) {
        const f = free(left[i]);
        if (!choices || f.length < choices.length) { best = i; choices = f; }
        if (!f.length) return false;
      }
      const x = left[best], rest = left.filter((_, i) => i !== best);
      for (const o of shuffle(choices, rnd)) {
        const k = keys(x, o.slot, o.room);
        k.forEach((v) => used.add(v));
        schedule[x.id] = o;
        if (search(rest)) return true;
        k.forEach((v) => used.delete(v));
        delete schedule[x.id];
      }
      return false;
    }
    try { return search(p.lectures) ? { schedule } : { status: "impossible" }; }
    catch (e) { if (e.message !== "limit") throw e; return { status: "unknown" }; }
  }

  // Hill climbing: move one lecture, or swap two, keeping every hard rule.
  function improve(p, schedule, options, rnd, steps) {
    let best = cost(p, schedule);
    const movable = p.lectures.filter((x) => options.get(x.id).length > 1);
    const clashes = (x, o, ignore) => p.lectures.filter((y) => !ignore.includes(y.id) &&
      keys(y, schedule[y.id].slot, schedule[y.id].room).some((k) => keys(x, o.slot, o.room).includes(k)));
    for (let n = 0; n < steps && best > 0 && movable.length; n++) {
      const x = movable[Math.floor(rnd() * movable.length)];
      const list = options.get(x.id), o = list[Math.floor(rnd() * list.length)], old = schedule[x.id];
      const hit = clashes(x, o, [x.id]);
      let other = null, oldOther = null;
      if (hit.length === 1) {
        other = hit[0];
        oldOther = schedule[other.id];
        if (!options.get(other.id).some((q) => q.slot === old.slot && q.room === old.room)) continue;
      } else if (hit.length) continue;
      schedule[x.id] = o;
      if (other) schedule[other.id] = old;
      const valid = !other || (!clashes(x, o, [x.id]).length && !clashes(other, old, [other.id]).length);
      const next = valid ? cost(p, schedule) : Infinity;
      if (next <= best) best = next;
      else { schedule[x.id] = old; if (other) schedule[other.id] = oldOther; }
    }
    return best;
  }

  function solve(p, locks = {}, seed = 1) {
    const reasons = conflicts(p, locks);
    if (reasons.length) return { status: "impossible", schedule: {}, reasons };
    const options = new Map(p.lectures.map((x) => {
      const lock = locks[x.id];
      return [x.id, slotsFor(p, x).flatMap((slot) => roomsFor(p, x).map((room) => ({ slot, room })))
        .filter((o) => !lock || (o.slot === lock.slot && (!lock.room || o.room === lock.room)))];
    }));
    const rnd = random(seed);
    let best = null;
    for (let attempt = 0; attempt < 4 && (!best || best.cost > 0); attempt++) {
      const got = place(p, options, rnd, 4000);
      if (got.status === "impossible") return { status: "impossible", schedule: {}, reasons: ["Every arrangement was checked: no timetable satisfies all the rules together."] };
      if (got.status) continue;
      const c = improve(p, got.schedule, options, rnd, 12000);
      if (!best || c < best.cost) best = { cost: c, schedule: got.schedule };
    }
    if (!best) return { status: "unknown", schedule: {}, reasons: ["The search gave up before finding a timetable. That does not prove none exists."] };
    return { status: "found", schedule: best.schedule, reasons: [] };
  }
  return { DAYS, PERIODS, build, conflicts, soft, solve };
})();
if (typeof module !== "undefined") module.exports = TT;
