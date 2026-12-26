"""Put the sample instance into docs/data.json for the web page."""
import json
from pathlib import Path

import pandas as pd


def site_data(folder="data/sample"):
    return {n: pd.read_csv(Path(folder) / f"{n}.csv").to_dict("records") for n in ("courses", "rooms", "blocked")}


if __name__ == "__main__":
    Path("docs/data.json").write_text(json.dumps(site_data(), separators=(",", ":")))
    print("wrote docs/data.json")
