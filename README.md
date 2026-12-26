# Intelligent Timetable Generator

**Live page:** https://mrbkiran.github.io/timetable-generator/

## What it does

This project builds a weekly class timetable from a list of courses, rooms and times when teachers are unavailable. No teacher, student group or room is ever double-booked, and every room is big enough. Among valid timetables it prefers fewer gaps in a teacher's day, no repeat of a course on the same day, and no room changes.

You can lock a lecture to a time and solve again. If the rules cannot all be met, it says why where it can.

## Architecture

```mermaid
flowchart LR
    csvs[("courses, rooms,<br/>blocked CSVs")] --> validate["validate.py<br/>check and explain conflicts"]
    validate --> solver["solver.py<br/>CP-SAT"]
    validate --> greedy["baseline.py<br/>greedy"]
    solver --> score["score.py<br/>independent check"]
    greedy --> score
    score --> app["Streamlit app<br/>and Excel export"]
    csvs --> export["export.py"]
    export --> json[("docs/data.json")]
    json --> page["Web page<br/>model.js has its own solver"]
```

| File | What it does |
|---|---|
| `src/tt/validate.py` | Reads the inputs, expands courses into lectures and finds clear impossibilities |
| `src/tt/solver.py` | The CP-SAT model: hard rules as constraints, preferences as weighted penalties |
| `src/tt/baseline.py` | A greedy scheduler to compare against |
| `src/tt/score.py` | Checks a timetable without sharing code with the solver |
| `src/tt/generate.py` | Makes sample instances that are known to be solvable |
| `src/tt/run.py` | Command line solving and the benchmark |
| `app/streamlit_app.py` | Upload, lock lectures, download a sheet per teacher |
| `docs/` | The web page: a depth-first search, then swaps to improve the result |

## Setup (Windows PowerShell, Python 3.11)

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest -q
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m tt.run --benchmark
.\.venv\Scripts\python.exe -m streamlit run app/streamlit_app.py
```

Tests run offline on generated examples and need no account.

## Data

No download needed. `data/sample/` holds a generated instance (`python -m tt.generate --seed 0`). The rules follow the idea of the [ITC 2007 curriculum track](https://www.eeecs.qub.ac.uk/itc2007/curriculmcourse/course_curriculm_index.htm) but are not identical, so scores are not comparable with published ones.

## Results

Averages over 10 seeded instances (25-31 lectures, 3 rooms, 20 slots). CPU, Python 3.11.9.

| method | scheduled | teacher gaps | same-day repeats | room changes | time |
|---|---|---|---|---|---|
| greedy | 100% | 4.0 | 8.9 | 4.2 | 0.000 s |
| CP-SAT | 100% | 0.0 | 0.0 | 0.0 | 0.176 s |

CP-SAT proved optimality on 10/10 seeds with no hard violations. These instances are loosely packed,
so greedy also places everything; CP-SAT's advantage is schedule quality. Tighter instances are not yet tested.

Full run record: `reports/metrics.json`.

## Limitations

Room capacity is hard. Soft weights (gaps 3, same-day repeats 2, room changes 1) are choices, not measured preferences. Explanations name simple causes; a deeper clash is reported only as proven infeasible.

## Web page

`docs/` is a static page. It uses its own search solver in the browser, not CP-SAT: it keeps every hard rule but does not prove the result is the best possible.

```
python -m http.server -d docs
```

Then open http://localhost:8000. To refresh the page's data, install `requirements-dev.txt` and run `python -m tt.export` with `PYTHONPATH=src`. `tests/test_site.py` checks the page against the Python code and needs Node.
