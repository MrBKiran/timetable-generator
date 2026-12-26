import io
import sys
from pathlib import Path

import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from tt.score import soft, violations  # noqa: E402
from tt.solver import solve  # noqa: E402
from tt.validate import DAYS, PERIODS, build  # noqa: E402

st.set_page_config(page_title="Timetable generator", layout="wide")
st.title("Weekly timetable")
tables = []
for name in ("courses", "rooms", "blocked"):
    up = st.file_uploader(f"{name}.csv (sample used if empty)", type="csv")
    tables.append(pd.read_csv(up or ROOT / "data" / "sample" / f"{name}.csv"))
try:
    p = build(*tables)
except (ValueError, TypeError) as e:
    st.error(str(e))
    st.stop()

locks = st.session_state.setdefault("locks", {})
with st.form("lock"):
    st.subheader("Lock a lecture")
    c = st.columns(4)
    lid = c[0].selectbox("Lecture", [x.id for x in p.lectures])
    day = c[1].selectbox("Day", DAYS)
    period = c[2].selectbox("Period", PERIODS)
    room = c[3].selectbox("Room", ["any", *p.rooms])
    if st.form_submit_button("Lock"):
        locks[lid] = (day, period, None if room == "any" else room)
if locks:
    st.write({k: f"{d} {q} {r or 'any room'}" for k, (d, q, r) in locks.items()})
    if st.button("Clear locks"):
        locks.clear()
        st.rerun()

result = solve(p, dict(locks))
st.write(f"Status: **{result['status']}**")
for reason in result["reasons"]:
    st.error(reason)
if result["schedule"]:
    bad = violations(p, result["schedule"], locks)
    if bad:
        st.error("Independent check failed: " + "; ".join(bad))
        st.stop()
    st.write(soft(p, result["schedule"]))
    by_id = {x.id: x for x in p.lectures}
    rows = pd.DataFrame([{"teacher": by_id[i].teacher, "day": d, "period": q, "room": r,
                          "lecture": i, "cohort": by_id[i].cohort} for i, (d, q, r) in result["schedule"].items()])
    book = io.BytesIO()
    with pd.ExcelWriter(book, engine="openpyxl") as w:
        for teacher, mine in rows.groupby("teacher"):
            grid = mine.assign(cell=mine.lecture + " " + mine.room).pivot(index="period", columns="day", values="cell")
            grid = grid.reindex(index=PERIODS, columns=DAYS).astype(object).fillna("")
            sheet = "".join(ch for ch in str(teacher) if ch not in "[]:*?/\\")[:31] or "teacher"
            grid.to_excel(w, sheet_name=sheet)
            st.subheader(str(teacher))
            st.dataframe(grid)
    st.download_button("Download per-teacher spreadsheet", book.getvalue(), "timetable.xlsx")
