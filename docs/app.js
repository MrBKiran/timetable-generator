loadData().then((sample) => {
  const data = { ...sample }, locks = {};
  let problem, result, chosen = null, show = "";

  const upload = (name) => el("label", {}, name + ".csv", el("input", { type: "file", accept: ".csv,text/csv",
    onchange: async (e) => {
      if (!e.target.files[0]) return;
      data[name] = parseCSV(await e.target.files[0].text());
      if (name === "courses" && data.blocked === sample.blocked) data.blocked = [];  // sample blocks name sample teachers
      Object.keys(locks).forEach((k) => delete locks[k]);
      chosen = null;
      show = "";
      solve();
    } }));

  $(".controls").append(
    el("div", { id: "view" }),
    el("h3", {}, "Pinned lectures"), el("div", { id: "pins" }),
    el("h3", {}, "Use your own courses"),
    el("p", { class: "small muted" }, "Files stay in your browser. Columns: course, teacher, cohort, enrolment, sessions; room, capacity; teacher, day (Mon to Fri), period (1 to 4)."),
    ...["courses", "rooms", "blocked"].map(upload),
    el("button", { type: "button", onclick: () => { Object.assign(data, sample); location.reload(); } }, "Back to the sample"));

  function solve() {
    try {
      problem = TT.build(data);
      result = TT.solve(problem, locks);
    } catch (err) {
      $("#result").replaceChildren(el("p", { class: "error" }, err.message));
      return;
    }
    render();
  }

  const byId = () => new Map(problem.lectures.map((x) => [x.id, x]));
  function pin(id, slot, room) {
    locks[id] = { slot, room };
    chosen = null;
    solve();
  }

  function render() {
    const lectures = byId(), teachers = [...new Set(problem.lectures.map((x) => x.teacher))];
    const cohorts = [...new Set(problem.lectures.map((x) => x.cohort))];
    const colour = (t) => { const i = teachers.indexOf(t); return i < 8 ? `var(--s${i + 1})` : "var(--muted)"; };
    const select = el("select", { onchange: (e) => { show = e.target.value; render(); } },
      el("option", { value: "" }, "Everyone"),
      teachers.map((t) => el("option", { value: "t|" + t }, "Teacher " + t)),
      cohorts.map((c) => el("option", { value: "c|" + c }, "Group " + c)));
    select.value = show;
    $("#view").replaceChildren(el("label", {}, "Show", select));

    const pins = Object.entries(locks);
    $("#pins").replaceChildren(...(pins.length ? pins.map(([id, l]) => el("button", { type: "button", style: "margin:0 6px 6px 0",
      "aria-label": "Unpin " + id, onclick: () => { delete locks[id]; solve(); } }, `${id} on ${l.slot}  ✕`))
      : [el("p", { class: "small muted" }, "Select a lecture in the grid, then choose where it should go.")]));

    if (result.status !== "found") {
      $("#result").replaceChildren(
        el("h2", {}, result.status === "impossible" ? "These rules can't all be met" : "No timetable found"),
        ...result.reasons.map((r) => el("p", { class: "error" }, r)),
        pins.length ? el("button", { type: "button", class: "primary", onclick: () => { delete locks[pins[pins.length - 1][0]]; solve(); } }, "Remove the last pin") : "");
      return;
    }
    const s = TT.soft(problem, result.schedule);
    const visible = (x) => !show || (show[0] === "t" ? x.teacher : x.cohort) === show.slice(2);
    const cell = (day, period) => {
      const slot = `${day} ${period}`;
      const here = Object.entries(result.schedule).filter(([id, o]) => o.slot === slot && visible(lectures.get(id)));
      return el("td", {}, here.map(([id, o]) => {
        const x = lectures.get(id);
        return el("button", { type: "button", class: "lecture", "aria-pressed": String(chosen === id), style: `border-left-color:${colour(x.teacher)}`,
          "aria-label": `${x.course}, ${day} period ${period}, room ${o.room}, teacher ${x.teacher}, group ${x.cohort}${locks[id] ? ", pinned" : ""}`,
          onclick: () => { chosen = chosen === id ? null : id; render(); } },
          el("strong", {}, x.course + (locks[id] ? " 📌" : "")), el("span", {}, `${o.room}  ${x.teacher}  ${x.cohort}`));
      }), chosen ? el("button", { type: "button", class: "drop", onclick: () => pin(chosen, slot, null) }, "Move here") : "");
    };
    $("#result").replaceChildren(
      el("div", { class: "row", style: "gap:32px;margin-bottom:18px" }, [["teacher gaps", s.teacher_gaps], ["same course twice a day", s.same_day_repeats], ["room changes", s.room_changes]]
        .map(([label, v]) => el("div", {}, el("div", { class: "figure" }, v), el("div", { class: "small muted" }, label)))),
      chosen ? el("div", { class: "row", style: "margin-bottom:12px" }, el("span", {}, `Moving ${chosen}. Choose a period, or`),
        el("button", { type: "button", onclick: () => pin(chosen, result.schedule[chosen].slot, result.schedule[chosen].room) }, "Pin it where it is"),
        el("button", { type: "button", onclick: () => { chosen = null; render(); } }, "Cancel")) : "",
      el("div", { class: "scroll" }, el("table", { class: "week" },
        el("thead", {}, el("tr", {}, el("th", {}, "Period"), TT.DAYS.map((d) => el("th", {}, d)))),
        el("tbody", {}, TT.PERIODS.map((p) => el("tr", {}, el("th", {}, p), TT.DAYS.map((d) => cell(d, p))))))),
      el("p", { style: "margin-top:16px" }, el("button", { type: "button", class: "primary", onclick: () =>
        download("timetable.csv", toCSV(Object.entries(result.schedule).map(([id, o]) => {
          const x = lectures.get(id), [day, period] = o.slot.split(" ");
          return { teacher: x.teacher, day, period: Number(period), room: o.room, lecture: id, cohort: x.cohort };
        }).sort((a, b) => a.teacher.localeCompare(b.teacher) || TT.DAYS.indexOf(a.day) - TT.DAYS.indexOf(b.day) || a.period - b.period))) }, "Download timetable")));
  }

  $("#evidence").append(el("h2", {}, "How well it works"),
    el("p", {}, "Every timetable shown keeps the hard rules: no teacher, group or room is double booked, rooms are big enough and blocked periods are respected."),
    el("p", {}, "This page searches for a good timetable and does not prove it is the best one. The Python version in the repository uses the CP-SAT solver, which does."));
  solve();
});
