"""Build the project website's data file: docs/data.js.

Run after charts.py / active.py:  .venv/bin/python site.py
The page (docs/index.html) reads window.STORM_DATA, so it also works
when opened straight from disk.
"""

import json
import shutil
from datetime import datetime, timezone
from pathlib import Path

import active
from ri import BASINS, add_24h_change, find_storm, load, storm_summary

DOCS = Path(__file__).parent / "docs"
RACE = [("HAIYAN", 2013, "Haiyan / Yolanda"), ("OTIS", 2023, "Otis"), ("MILTON", 2024, "Milton")]
FOCUS = ["EP", "NA", "WP"]


def race(tracks):
    out = []
    for name, season, label in RACE:
        s = find_storm(tracks, name, season)
        s = s[s["ISO_TIME"] >= s.loc[s["USA_WIND"] >= 35, "ISO_TIME"].min()]
        hours = (s["ISO_TIME"] - s["ISO_TIME"].iloc[0]).dt.total_seconds() // 3600
        out.append({
            "label": label, "season": season, "basin": s["GENESIS_BASIN"].iloc[0],
            "points": [[int(h), int(w)] for h, w in zip(hours, s["USA_WIND"]) if h <= 144],
        })
    return out


def decades(storms):
    strong = storms[(storms["PEAK_WIND"] >= 64) & storms["BASIN"].isin(FOCUS)].copy()
    strong["DECADE"] = ((strong["SEASON"] // 10) * 10).astype(str) + "s"
    strong.loc[strong["SEASON"] >= 2020, "DECADE"] = "2020+"
    g = strong.groupby(["DECADE", "BASIN"])["RI"].agg(["mean", "size"]).reset_index()
    return [{"decade": r.DECADE, "basin": r.BASIN, "pct": round(r.mean * 100, 1), "n": int(r.size)}
            for r in g.itertuples()]


def otis_replay(tracks):
    s = find_storm(tracks, "OTIS", 2023)
    shown = s[(s["ISO_TIME"] >= "2023-10-23 12:00") & (s["ISO_TIME"] <= "2023-10-25 06:00")]
    rows = []
    for t in shown["ISO_TIME"]:
        latest = active.latest_status(s[s["ISO_TIME"] <= t]).iloc[0]
        rows.append({"time": f"{t:%b %d %H:%M} UTC", "wind": int(latest["USA_WIND"]),
                     "past24": None if latest["PAST_24H"] != latest["PAST_24H"] else int(latest["PAST_24H"]),
                     "status": latest["STATUS"]})
    return rows


def live():
    try:
        active.download()
    except OSError:
        pass
    df = load(active.FILE, track_types=("main", "PROVISIONAL", "US-PROVISIONAL"))
    st = active.latest_status(df)
    newest = st["ISO_TIME"].max()
    return {
        "newest": f"{newest:%Y-%m-%d %H:%M} UTC",
        "storms": [{"name": r.NAME, "basin": BASINS.get(r.BASIN, r.BASIN), "wind": int(r.USA_WIND),
                    "past24": None if r.PAST_24H != r.PAST_24H else int(r.PAST_24H), "status": r.STATUS}
                   for r in st.itertuples()],
    }


if __name__ == "__main__":
    tracks = add_24h_change(load())
    storms = storm_summary(tracks)
    top = storms.nlargest(10, "MAX_24H")
    data = {
        "built": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
        "totals": {"storms": int(len(storms)), "fixes": int(len(tracks)),
                   "first": int(storms["SEASON"].min()), "last": int(storms["SEASON"].max())},
        "basins": {k: BASINS[k] for k in FOCUS},
        "race": race(tracks),
        "decades": decades(storms),
        "top": [{"name": r.NAME.title(), "season": int(r.SEASON), "basin": BASINS.get(r.BASIN, r.BASIN),
                 "jump": int(r.MAX_24H), "peak": int(r.PEAK_WIND)} for r in top.itertuples()],
        "otis": otis_replay(tracks),
        "live": live(),
    }
    DOCS.mkdir(exist_ok=True)
    shutil.copy(Path(__file__).parent / "charts" / "2_ri_map.png", DOCS / "ri_map.png")
    (DOCS / "data.js").write_text("window.STORM_DATA = " + json.dumps(data, indent=1) + ";\n")
    print(f"Wrote {DOCS / 'data.js'}")
