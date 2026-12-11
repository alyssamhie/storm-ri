# storm-ri

**Website:** https://alyssamhie.github.io/storm-ri/

Find **rapid intensification** (RI) in every tropical cyclone since 1980, in plain pandas.

RI = max sustained wind rises **30+ knots within 24 hours** (US National Hurricane Center definition).

![Haiyan, Otis and Milton intensity](charts/1_intensity_race.png)
![Where storms rapidly intensify](charts/2_ri_map.png)
![RI by decade](charts/3_ri_by_decade.png)

## Setup

```bash
python3.13 -m venv .venv && .venv/bin/pip install -r requirements.txt
mkdir -p data && curl -L -C - -o data/ibtracs.since1980.csv \
  https://www.ncei.noaa.gov/data/international-best-track-archive-for-climate-stewardship-ibtracs/v04r01/access/csv/ibtracs.since1980.list.v04r01.csv
```

## Run

```bash
.venv/bin/python ri.py       # top 10 fastest 24-hour jumps
.venv/bin/python charts.py   # writes charts/*.png
.venv/bin/python active.py   # storms active right now: is any rapidly intensifying?
.venv/bin/python site.py     # rebuilds the website data (docs/data.js + docs/live.js)
.venv/bin/python live.py     # refreshes only the live storms (docs/live.js)
```

A GitHub Action (`.github/workflows/live.yml`) runs `live.py` every 6 hours, so the website's active-storm table stays current. Atlantic and Eastern Pacific storms come from the National Hurricane Center's track files (hours old); every other ocean comes from IBTrACS (days old).

`active.py` looks at the **past** 24 hours (what an alert can actually use) and labels each active storm `RAPIDLY INTENSIFYING` (+30 kt), `WATCH` (+20 kt) or `steady`. IBTrACS's active file lags real time by days, so the script prints the data age. For real warnings, use the agencies' own feeds (NHC, JTWC, PAGASA, JMA).

| Chart | Shows |
|---|---|
| `1_intensity_race.png` | Haiyan (2013), Otis (2023), Milton (2024) wind speed over time |
| `2_ri_map.png` | Every storm track since 1980, RI points in red |
| `3_ri_by_decade.png` | Share of hurricanes/typhoons with RI per decade, by basin |

## Data notes

- Source: [NOAA IBTrACS v04r01](https://www.ncei.noaa.gov/products/international-best-track-archive)
- Uses `USA_WIND` (1-minute sustained, from JTWC and NHC) for every basin. `WMO_WIND` mixes 1-minute and 10-minute averages, so the same storm gets different numbers depending on the agency.
- History uses finalised (`main`) tracks only; storms from the last year or so are still `PROVISIONAL` and are left out of the charts.
- Only 00/06/12/18 UTC fixes are used. IBTrACS fills in points between them by interpolation.
- The 24-hour change is computed by matching each fix with the fix exactly 24 hours later, so gaps in a track can't create false RI.
- Decade trends: satellite and analysis methods improved over time, so older records may undercount RI.
