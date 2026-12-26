"""The web page in docs/ must give the same answers as the Python code. Needs Node; skipped without it."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

from tt import generate
from tt.export import site_data
from tt.score import soft, violations
from tt.validate import build

ROOT = Path(__file__).parents[1]
pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="Node is not installed")


def js(expression, data):
    code = ("const M=require('./docs/model.js');const d=JSON.parse(require('fs').readFileSync(0,'utf8'));"
            f"console.log(JSON.stringify({expression}))")
    out = subprocess.run(["node", "-e", code], input=json.dumps(data), capture_output=True, text=True,
                         check=True, cwd=ROOT)
    return json.loads(out.stdout)


def check(data, problem, locks=None):
    got = js("(() => { const p = M.build(d.data); const r = M.solve(p, d.locks); "
             "return {...r, soft: r.status === 'found' ? M.soft(p, r.schedule) : null}; })()",
             {"data": data, "locks": {k: {"slot": f"{v[0]} {v[1]}", "room": v[2]} for k, v in (locks or {}).items()}})
    if got["status"] == "found":
        schedule = {k: (o["slot"].split()[0], int(o["slot"].split()[1]), o["room"]) for k, o in got["schedule"].items()}
        assert violations(problem, schedule, locks or {}) == []
        assert got["soft"] == soft(problem, schedule)
    return got


def records(frames):
    return {n: json.loads(f.to_json(orient="records")) for n, f in zip(("courses", "rooms", "blocked"), frames)}


def test_sample_and_generated_instances_are_valid():
    assert check(site_data(ROOT / "data" / "sample"), build(*generate.make(0)))["status"] == "found"
    for seed in range(1, 6):
        frames = generate.make(seed)
        assert check(records(frames), build(*frames))["status"] == "found"


def test_pins_are_kept_and_clashes_explained():
    frames = generate.make(0)
    problem = build(*frames)
    first = problem.lectures[0].id
    got = check(records(frames), problem, {first: ("Fri", 4, "Hall")})
    assert got["status"] in ("found", "impossible")
    if got["status"] == "found":
        assert got["schedule"][first] == {"slot": "Fri 4", "room": "Hall"}
    two = [x.id for x in problem.lectures if x.teacher == problem.lectures[0].teacher][:2]
    got = check(records(frames), problem, {two[0]: ("Mon", 1, "Hall"), two[1]: ("Mon", 1, "R2")})
    assert got["status"] == "impossible" and any("teacher conflict" in r for r in got["reasons"])
