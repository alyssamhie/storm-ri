"""Write docs/live.js: active storms, checked for rapid intensification.

Two sources, freshest first:
- NHC (Atlantic, Eastern & Central Pacific): CurrentStorms.json lists active
  storms; each storm's ATCF "b-deck" file has its 6-hourly track. Hours old.
- IBTrACS ACTIVE file (every ocean, incl. the Western Pacific). Days old.

Needs only pandas, so a GitHub Action can run it every 6 hours.
"""

import io
import json
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

import active
from ri import BASINS, load

DOCS = Path(__file__).parent / "docs"
NHC_LIST = "https://www.nhc.noaa.gov/CurrentStorms.json"
NHC_BDECK = "https://ftp.nhc.noaa.gov/atcf/btk/b{id}.dat"
ATCF_BASIN = {"al": "NA", "ep": "EP", "cp": "EP"}
UA = {"User-Agent": "storm-ri/1.0 (+https://github.com/alyssamhie/storm-ri)"}


def fetch(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode("utf-8", "replace")


def parse_bdeck(text, sid):
    """ATCF b-deck -> the same columns load() returns.

    One row per time per wind-radius ring (34/50/64 kt), so keep one per time.
    Lat/lon are tenths of a degree with a hemisphere letter: 123N, 1050W.
    """
    rows = []
    for line in text.splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) < 9 or f[4] != "BEST":
            continue
        lat = int(f[6][:-1]) / 10 * (1 if f[6][-1] == "N" else -1)
        lon = int(f[7][:-1]) / 10 * (1 if f[7][-1] == "E" else -1)
        name = f[27] if len(f) > 27 and f[27] else sid.upper()
        rows.append({"SID": sid, "NAME": name.upper(), "ISO_TIME": pd.to_datetime(f[2], format="%Y%m%d%H"),
                     "LAT": lat, "LON": lon, "USA_WIND": int(f[8]),
                     "BASIN": ATCF_BASIN.get(sid[:2], sid[:2].upper())})
    df = pd.DataFrame(rows).drop_duplicates("ISO_TIME", keep="last")
    df = df[df["ISO_TIME"].dt.hour.isin([0, 6, 12, 18])]
    df["GENESIS_BASIN"] = df["BASIN"]
    return df


def nhc_storms():
    storms = json.loads(fetch(NHC_LIST)).get("activeStorms", [])
    frames = [parse_bdeck(fetch(NHC_BDECK.format(id=s["id"].lower())), s["id"].lower()) for s in storms]
    return pd.concat(frames) if frames else pd.DataFrame()


def rows(status, source):
    return [{"name": r.NAME.title(), "basin": BASINS.get(r.BASIN, r.BASIN),
             "time": f"{r.ISO_TIME:%Y-%m-%d %H:%M} UTC", "wind": int(r.USA_WIND),
             "past24": None if pd.isna(r.PAST_24H) else int(r.PAST_24H),
             "status": r.STATUS, "source": source}
            for r in status.itertuples()]


def main():
    out, errors = [], []
    try:
        nhc = nhc_storms()
        if not nhc.empty:
            out += rows(active.latest_status(nhc), "NHC (hours old)")
    except OSError as err:
        errors.append(f"NHC feed unavailable: {err}")

    try:
        active.download(max_age_hours=1)
        ib = load(active.FILE, track_types=("main", "PROVISIONAL", "US-PROVISIONAL"))
        seen = {r["name"].upper() for r in out}
        ib = ib[~ib["NAME"].isin(seen)]
        if not ib.empty:
            out += rows(active.latest_status(ib), "IBTrACS (days old)")
    except OSError as err:
        errors.append(f"IBTrACS active file unavailable: {err}")

    order = {"RAPIDLY INTENSIFYING": 0, "WATCH": 1, "steady": 2, "too new to tell": 3}
    out.sort(key=lambda r: (order.get(r["status"], 9), -(r["past24"] or -999)))
    data = {"checked": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC"),
            "storms": out, "errors": errors}
    DOCS.mkdir(exist_ok=True)
    (DOCS / "live.js").write_text("window.STORM_LIVE = " + json.dumps(data, indent=1) + ";\n")
    print(f"{len(out)} active storms; errors: {errors or 'none'}")


if __name__ == "__main__":
    main()
