"""Find rapid intensification (RI) in tropical cyclone best-track data.

Data: NOAA IBTrACS v04r01 (one CSV, every storm on Earth since 1980).
RI definition (US National Hurricane Center): max sustained wind
rises by at least 30 knots within 24 hours.
"""

from pathlib import Path

import pandas as pd

DATA = Path(__file__).parent / "data" / "ibtracs.since1980.csv"
RI_KNOTS = 30
WINDOW = pd.Timedelta(hours=24)

BASINS = {
    "NA": "North Atlantic",
    "EP": "Eastern Pacific",
    "WP": "Western Pacific",
    "NI": "North Indian",
    "SI": "South Indian",
    "SP": "South Pacific",
}

COLUMNS = ["SID", "SEASON", "BASIN", "NAME", "ISO_TIME", "LAT", "LON",
           "USA_WIND", "TRACK_TYPE", "DIST2LAND"]


def load(path=DATA, track_types=("main",)):
    """Read IBTrACS into one tidy row per storm per 6 hours.

    Gotchas this handles:
    - Row 2 of the file holds units, not data.
    - Missing values are a single space, not empty.
    - "NA" is the North Atlantic basin code, not a missing value.
    - Recent storms are "PROVISIONAL" until agencies finalise them (often
      a year later). History uses finalised "main" tracks only; pass
      track_types to include provisional ones (active.py does).
    - Points between the 00/06/12/18 UTC fixes are interpolated: drop them.
    - We use USA_WIND (1-minute sustained, JTWC/NHC) because WMO_WIND
      mixes 1-minute and 10-minute averages depending on the agency.
      Same storm, different numbers.
    """
    df = pd.read_csv(
        path,
        usecols=COLUMNS,
        skiprows=[1],
        na_values=[" "],
        keep_default_na=False,
        parse_dates=["ISO_TIME"],
        low_memory=False,
    )
    df = df[df["TRACK_TYPE"].isin(track_types)]
    df = df[df["ISO_TIME"].dt.hour.isin([0, 6, 12, 18])
            & (df["ISO_TIME"].dt.minute == 0)]
    df = df.dropna(subset=["USA_WIND"])
    df["USA_WIND"] = df["USA_WIND"].astype(int)
    # A storm keeps the basin it was born in (Otis stays EP, etc.)
    df["GENESIS_BASIN"] = df.groupby("SID")["BASIN"].transform("first")
    return df.drop(columns="TRACK_TYPE").reset_index(drop=True)


def add_24h_change(df):
    """Add WIND_24H: wind change from this fix to the fix 24 hours later.

    A self-merge on (storm, time + 24h) instead of shift(-4), so gaps in
    a track can never fake a 24-hour window.
    """
    later = df[["SID", "ISO_TIME", "USA_WIND"]].rename(
        columns={"USA_WIND": "WIND_LATER"})
    later["ISO_TIME"] = later["ISO_TIME"] - WINDOW
    out = df.merge(later, on=["SID", "ISO_TIME"], how="left")
    out["WIND_24H"] = out["WIND_LATER"] - out["USA_WIND"]
    out["RI"] = out["WIND_24H"] >= RI_KNOTS
    return out.drop(columns="WIND_LATER")


def storm_summary(df):
    """One row per storm: peak wind, fastest 24h jump, did it RI?"""
    return (
        df.groupby("SID")
        .agg(
            NAME=("NAME", "first"),
            SEASON=("SEASON", "first"),
            BASIN=("GENESIS_BASIN", "first"),
            PEAK_WIND=("USA_WIND", "max"),
            MAX_24H=("WIND_24H", "max"),
            RI=("RI", "any"),
        )
        .reset_index()
    )


def find_storm(df, name, season):
    """Rows for one storm, e.g. find_storm(df, "HAIYAN", 2013)."""
    sids = df.loc[(df["NAME"] == name.upper()) & (df["SEASON"] == season), "SID"]
    if sids.empty:
        raise KeyError(f"No storm named {name} in {season}")
    return df[df["SID"] == sids.iloc[0]].sort_values("ISO_TIME")


if __name__ == "__main__":
    tracks = add_24h_change(load())
    storms = storm_summary(tracks)
    print(f"{len(storms):,} storms, {len(tracks):,} six-hourly fixes\n")
    print("Fastest 24-hour intensification on record since 1980:")
    print(storms.nlargest(10, "MAX_24H")[
        ["NAME", "SEASON", "BASIN", "MAX_24H", "PEAK_WIND"]].to_string(index=False))
