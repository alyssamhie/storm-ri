"""Make the three talk charts into charts/."""

from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib.pyplot as plt
import pandas as pd

from ri import BASINS, RI_KNOTS, add_24h_change, find_storm, load, storm_summary

OUT = Path(__file__).parent / "charts"
OUT.mkdir(exist_ok=True)

STORMS = [  # (name, season, label, colour)
    ("HAIYAN", 2013, "Haiyan / Yolanda (2013, W. Pacific)", "#c0392b"),
    ("OTIS", 2023, "Otis (2023, E. Pacific)", "#2980b9"),
    ("MILTON", 2024, "Milton (2024, Atlantic)", "#8e44ad"),
]


def intensity_race(tracks):
    """Chart 1: three storms' wind speed, hour 0 = first fix at 35 kt+."""
    fig, ax = plt.subplots(figsize=(10, 5.5))
    for name, season, label, colour in STORMS:
        s = find_storm(tracks, name, season)
        s = s[s["ISO_TIME"] >= s.loc[s["USA_WIND"] >= 35, "ISO_TIME"].min()]
        hours = (s["ISO_TIME"] - s["ISO_TIME"].iloc[0]).dt.total_seconds() / 3600
        ax.plot(hours, s["USA_WIND"], lw=2.5, color=colour, label=label)
    for kt, cat in [(64, "Cat 1"), (96, "Cat 3"), (137, "Cat 5")]:
        ax.axhline(kt, color="grey", lw=0.8, ls=":")
        ax.text(1, kt + 1.5, cat, color="grey", fontsize=9)
    ax.set(xlabel="Hours since tropical-storm strength",
           ylabel="Max sustained wind (knots, 1-min)",
           title="Same storm, different ocean: how fast they blew up",
           xlim=(0, 144))
    ax.legend(frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "1_intensity_race.png", dpi=150)


def ri_map(tracks):
    """Chart 2: every track since 1980, RI fixes highlighted."""
    fig = plt.figure(figsize=(14, 6.5))
    ax = plt.axes(projection=ccrs.PlateCarree(central_longitude=180))
    ax.add_feature(cfeature.LAND, color="#eeeeee")
    ax.add_feature(cfeature.COASTLINE, lw=0.4)
    ax.set_global()
    ax.set_ylim(-50, 55)
    ax.scatter(tracks["LON"], tracks["LAT"], s=0.2, color="#bbbbbb",
               transform=ccrs.PlateCarree(), rasterized=True)
    ri = tracks[tracks["RI"]]
    ax.scatter(ri["LON"], ri["LAT"], s=1.5, color="#c0392b",
               transform=ccrs.PlateCarree(), rasterized=True,
               label=f"Start of a +{RI_KNOTS} kt / 24 h jump")
    ax.set_title("Where storms rapidly intensify (1980 to today)")
    ax.legend(loc="lower left", markerscale=8, frameon=False)
    fig.tight_layout()
    fig.savefig(OUT / "2_ri_map.png", dpi=150, bbox_inches="tight")


def ri_by_decade(storms):
    """Chart 3: share of hurricanes/typhoons that went through RI."""
    strong = storms[(storms["PEAK_WIND"] >= 64) & storms["BASIN"].isin(["NA", "EP", "WP"])].copy()
    decade = (strong["SEASON"] // 10) * 10
    strong["DECADE"] = decade.astype(str) + "s"
    strong.loc[strong["SEASON"] >= 2020, "DECADE"] = "2020+"
    share = strong.pivot_table(index="DECADE", columns="BASIN", values="RI", aggfunc="mean") * 100
    counts = strong.groupby("DECADE").size()

    ax = share.rename(columns=BASINS).plot(
        kind="bar", figsize=(10, 5.5), rot=0,
        color=["#2980b9", "#8e44ad", "#c0392b"], width=0.8)
    ax.set(ylabel="% of hurricanes/typhoons with RI", xlabel="",
           title="Is rapid intensification becoming more common?")
    ax.set_xticklabels([f"{d}\n(n={counts[d]} storms)" for d in share.index])
    ax.spines[["top", "right"]].set_visible(False)
    ax.legend(frameon=False)
    ax.figure.tight_layout()
    ax.figure.savefig(OUT / "3_ri_by_decade.png", dpi=150)
    return share.round(1)


if __name__ == "__main__":
    tracks = add_24h_change(load())
    storms = storm_summary(tracks)
    intensity_race(tracks)
    ri_map(tracks)
    print(ri_by_decade(storms))
    print(f"Charts written to {OUT}")
