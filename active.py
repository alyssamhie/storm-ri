"""Check storms that are active right now for rapid intensification.

Downloads IBTrACS's ACTIVE file and reports, for each storm's latest fix,
how much its wind grew over the PAST 24 hours (what an alert can use),
not the next 24 hours (which only hindsight knows).

Lesson for alert builders: this file lags real time by days. Always
show the data age. For real warnings use the agencies' own feeds
(NHC, JTWC, PAGASA, JMA).
"""

import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from ri import RI_KNOTS, WINDOW, load

URL = ("https://www.ncei.noaa.gov/data/international-best-track-archive-for-"
       "climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.ACTIVE.list.v04r01.csv")
FILE = Path(__file__).parent / "data" / "ibtracs.ACTIVE.csv"
WATCH_KNOTS = 20


def download(max_age_hours=6):
    """Fetch the ACTIVE file unless our copy is fresh enough."""
    FILE.parent.mkdir(exist_ok=True)
    if FILE.exists():
        age = datetime.now().timestamp() - FILE.stat().st_mtime
        if age < max_age_hours * 3600:
            return
    urllib.request.urlretrieve(URL, FILE)


def latest_status(df):
    """Latest fix per storm, with the wind change over the past 24 hours."""
    earlier = df[["SID", "ISO_TIME", "USA_WIND"]].rename(
        columns={"USA_WIND": "WIND_24H_AGO"})
    earlier["ISO_TIME"] = earlier["ISO_TIME"] + WINDOW
    df = df.merge(earlier, on=["SID", "ISO_TIME"], how="left")
    df["PAST_24H"] = df["USA_WIND"] - df["WIND_24H_AGO"]

    latest = df.sort_values("ISO_TIME").groupby("SID").tail(1).copy()
    latest["STATUS"] = "steady"
    latest.loc[latest["PAST_24H"] >= WATCH_KNOTS, "STATUS"] = "WATCH"
    latest.loc[latest["PAST_24H"] >= RI_KNOTS, "STATUS"] = "RAPIDLY INTENSIFYING"
    latest.loc[latest["PAST_24H"].isna(), "STATUS"] = "too new to tell"
    return latest.sort_values("PAST_24H", ascending=False)


if __name__ == "__main__":
    try:
        download()
    except OSError as err:
        if not FILE.exists():
            sys.exit(f"Download failed and no saved copy: {err}")
        print(f"Download failed ({err}); using saved copy.")

    status = latest_status(load(FILE, track_types=("main", "PROVISIONAL", "US-PROVISIONAL")))
    if status.empty:
        sys.exit("No active storms in the file.")

    newest = status["ISO_TIME"].max()
    lag = datetime.now(timezone.utc).replace(tzinfo=None) - newest
    print(f"Newest fix: {newest:%Y-%m-%d %H:%M} UTC "
          f"({lag.days} days {lag.seconds // 3600} h old)\n")
    print(status[["NAME", "BASIN", "ISO_TIME", "LAT", "LON",
                  "USA_WIND", "PAST_24H", "STATUS"]].to_string(index=False))
