# Intelligent Timetable Generator

**Live page:** https://mrbkiran.github.io/timetable-generator/

Build a weekly timetable from courses, rooms and blocked slots, explain impossible requests, lock lectures and export a sheet per teacher.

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

## How it works

`CSV or table -> src/tt/ (validate, features, model, evaluate) -> app/streamlit_app.py`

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
