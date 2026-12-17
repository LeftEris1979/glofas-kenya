"""Titles, descriptions and order of the resources published on IHP-WINS (early-warning oriented)."""

# filename -> (title, format, description). Descriptions are Markdown: what it is, how to read it, the columns in plain words.
# Terms used throughout: "member" = one of the 51 runs of the weather forecast; m3/s = cubic metres per second; lead day = days after the issue date.
ALERT_RULES = (
    "| Level | Name | When it is raised |\n|---|---|---|\n"
    "| 0 | None | No flood level is expected to be reached |\n"
    "| 1 | Watch | At least 30% of members exceed the 2-year flood |\n"
    "| 2 | Warning | At least 30% of members exceed the 5-year flood, or 60% exceed the 2-year flood |\n"
    "| 3 | Severe | At least 30% of members exceed the 20-year flood, or 60% exceed the 5-year flood |\n\n"
    "A 2-, 5- or 20-year flood is a flood that is reached or exceeded on average once every 2, 5 or 20 years. The alert rules are provisional.")

_ALL = {
    "glofas_kenya_alert_summary.csv": (
        "Alert summary by river point", "CSV",
        "**What it is.** The quick answer for today: one line for each of the 15 key river points in Kenya's main basins, showing the worst flooding the forecast reaches in the next 15 days.\n\n"
        "**How to read it.** Look at `max_alert_name`. *None* means no flood level is expected at that point. *Watch*, *Warning* or *Severe* mean that enough of the 51 forecast runs (members) "
        "reach the level of a flood that happens every 2, 5 or 20 years. Then look at `max_alert_lead_day` to see how many days ahead the alert is expected.\n\n"
        "**Alert levels**\n\n" + ALERT_RULES + "\n\n"
        "**Columns in plain words**\n\n"
        "- `point_id`, `basin`, `point_name`, `lat`, `lon`: which river point, in which basin, and where it is.\n"
        "- `init_date`: the day the forecast was issued. It covers the 15 days after that day.\n"
        "- `max_alert_level`, `max_alert_name`: the highest alert reached on any of the 15 days (0 to 3, see the table).\n"
        "- `max_alert_valid_date`, `max_alert_lead_day`: the calendar day, and the number of days ahead, on which that highest alert occurs. When there is no alert these show the first day and mean nothing.\n"
        "- `first_watch_lead_day`: how many days ahead the river first reaches Watch or higher. -1 means it never does.\n"
        "- `peak_q_median`, `peak_valid_date`: the highest river flow in the middle forecast (in m3/s) and the day it happens.\n"
        "- `max_p_gt_2y`: the biggest share of the 51 members that go above the 2-year flood on any day, from 0 to 1. 0.3 means 30% of members.\n"
        "- `thr_2y`, `thr_5y`, `thr_20y`: the flows (m3/s) of a 2-, 5- and 20-year flood at that point. The alerts are measured against these.\n"
        "- `snap_km`: how far (km) the point had to be moved to reach the nearest river in the model. `verify_location` = true means its position has not yet been checked against the real gauge.\n\n"
        "**Example of a quiet day.** peak_q_median 92 against thr_2y 372 means the river is expected to peak at about a quarter of the flow of a 2-year flood, so the alert is None.\n\n"
        "**Keep in mind.** The flows are model values, not gauge readings, and the alert rules are provisional. This is not an official warning."),
    "glofas_kenya_forecast_long.csv": (
        "Daily forecast by river point", "CSV",
        "**What it is.** The day-by-day forecast behind the summary: one row for each river point and each of the next 15 days. Use it to see when a river is expected to rise, how high, and how much the forecast runs agree.\n\n"
        "**How to read it.** Pick a point, sort by `lead_day`, and follow `q_median` (the middle forecast). The gap between `q_p10` and `q_p90` shows the uncertainty: a narrow gap means the members agree, "
        "a wide gap means they do not. The `p_gt_` columns tell you how likely a flood level is on that day.\n\n"
        "**Columns in plain words**\n\n"
        "- `point_id`, `basin`, `point_name`, `lat`, `lon`: the river point (lat and lon let the map viewer place it).\n"
        "- `init_date`, `valid_date`, `lead_day`: the day the forecast was issued, the day the row is about, and the number of days between them (1 to 15).\n"
        "- `n_members`: how many forecast runs were used (51).\n"
        "- `q_median`: river flow (m3/s) of the middle member. Half of the members are above it and half below.\n"
        "- `q_p10`, `q_p90`: 10% of members are below `q_p10` and 10% are above `q_p90`, so most members fall between them.\n"
        "- `q_max`: the single highest member. It is often an outlier, so do not read it as the expected flow.\n"
        "- `p_gt_2y`, `p_gt_5y`, `p_gt_20y`: the share of members (0 to 1) above the 2-, 5- and 20-year flood on that day. 0.04 means 2 of 51 members.\n"
        "- `alert_level`, `alert_name`: the alert for that day using the same rules as the Alert summary.\n\n"
        "**Example.** On day 15, q_median 70, q_p10 34 and q_p90 309 means the members disagree widely. With p_gt_2y of 0.04 only 2 of 51 members show a 2-year flood, which is too few for an alert.\n\n"
        "**Keep in mind.** The further ahead, the less certain the forecast. Alerts are most useful in the first days."),
    "glofas_kenya_thresholds.csv": (
        "Flood thresholds at river points", "CSV",
        "**What it is.** The flood levels that every alert is measured against, one row for each river point.\n\n"
        "**How to read it.** A *2-year flood* is a flow that is reached or exceeded on average once every 2 years: a high flow that is fairly common. "
        "A *5-year* flood is rarer and a *20-year* flood is rare and severe. Compare a river's forecast flow (in the Daily forecast) with these values to see how close it is to flooding.\n\n"
        "**Columns in plain words**\n\n"
        "- `point_id`, `point_name`, `basin`, `lat`, `lon`: the river point.\n"
        "- `q_2y_m3s`, `q_5y_m3s`, `q_20y_m3s`: the flow, in cubic metres per second, of a 2-, 5- and 20-year flood.\n\n"
        "**Where they come from.** The official GloFAS v4 flood thresholds at the model river cell used for the point. They describe the model's rivers, not gauge records, "
        "so they can differ from the flows measured at the real gauge, and they are not recalculated by this dataset.\n\n"
        "**Keep in mind.** On some rivers the model thresholds look too high compared with real floods (for example the Nzoia in the April 2024 back-test), which would hide a flood."),
    "glofas_kenya_alert_level.tif": (
        "Alert map: river network (GeoTIFF raster)", "GeoTIFF",
        "**What it is.** The alert map of the whole river network in Kenya as an image grid (raster), for GIS software such as QGIS or ArcGIS. Each river pixel holds the highest alert expected in the next 15 days.\n\n"
        "**Pixel values**\n\n"
        "| Value | Meaning |\n|---|---|\n"
        "| 0 | No alert |\n"
        "| 1 | No alert, but a few members (under 30%) are above the 2-year flood: an early weak signal |\n"
        "| 2 | Watch |\n| 3 | Warning |\n| 4 | Severe |\n"
        "| 255 | Not a river, or outside Kenya |\n\n"
        "Note that this raster has one more class than the tables: value 1 here is a weak signal, so Watch is 2, not 1.\n\n"
        "**Technical details.** Coordinate system EPSG:4326 (latitude and longitude), pixel size 0.05 degrees (about 5 km). Pixels are the rivers of the GloFAS model, not detailed river lines.\n\n"
        "**How to use it.** Open it in GIS, style it by value, and zoom to the rivers of interest. The IHP-WINS map viewer draws its own colour scale for this file, so for a ready-made map use the viewer layers file."),
    "glofas_kenya_april2024_backtest.csv": (
        "Back-test: April 2024 floods (alerts by issue date)", "CSV",
        "**What it is.** A test of the system on a flood that already happened: what the alerts would have been on five dates before the April-May 2024 floods in Kenya (issue dates 5, 12, 18 and 25 April and 1 May 2024), for each river point.\n\n"
        "**How to read it.** Choose an `issue_date` and read `max_alert_name`: that is what the system would have shown that day for the next 15 days. `first_watch_lead_day` shows how many days of warning it would have given.\n\n"
        "**Columns in plain words**\n\n"
        "- `issue_date`: the day the past forecast was issued.\n"
        "- `point_id`, `point_name`, `basin`, `lat`, `lon`: the river point.\n"
        "- `max_alert_level`, `max_alert_name`: the highest alert in the 15 days after the issue date (0 None, 1 Watch, 2 Warning, 3 Severe).\n"
        "- `first_watch_lead_day`: days ahead until Watch or higher. -1 means no alert.\n"
        "- `peak_q_median`: the highest flow (m3/s) in the middle forecast.\n"
        "- `max_p_gt_2y`: the biggest share of members above the 2-year flood (0 to 1).\n\n"
        "**What it shows.** Alerts appeared on the Tana and Mara rivers before the event. No alert appeared on the Nzoia, where the flood levels used appear too high, so that flood was missed.\n\n"
        "**Keep in mind.** These are past forecasts from the GloFAS archive and do not change. One event is not enough to judge the system, only to see how it behaves."),
    "glofas_kenya_april2024_terria.json": (
        "Back-test: April 2024 floods (story map for the viewer)", "JSON",
        "**What it is.** The back-test as a guided story in the IHP-WINS map viewer: five steps, one for each issue date, showing the alerts on the map before the April-May 2024 floods.\n\n"
        "**How to use it.** In the map viewer choose *Upload data* (or add by web address) and select this file, then press *Story*. It is meant for presentations and for explaining the system to others.\n\n"
        "**What it shows.** Alerts on the Tana and Mara rivers appeared days before the event; the Nzoia had none. The data are past forecasts and do not change. The same results are in the table *Back-test: April 2024 floods (alerts by issue date)*."),
    "early_warning_guide.md": (
        "Guide: how to read and use the alerts", "Markdown",
        "**What it is.** A plain-language guide to using this dataset.\n\n"
        "**It explains.** What the alert levels mean, what each file contains, a simple daily routine (summary first, then the daily forecast for any river with an alert), how reliable the forecast is, and what it cannot tell you.\n\n"
        "**Read it first** if you are new to the dataset or to ensemble forecasts."),
    "glofas_kenya_points.geojson": (
        "Alert map: river points", "GeoJSON",
        "**What it is.** The 15 river points as a map layer (GeoJSON) for GIS or the map viewer. It is for advanced users: the same information is in the Alert summary table.\n\n"
        "**Attributes.** Every point carries the columns of the Alert summary (alert level and name, first alert day, peak flow, share of members above the 2-year flood, thresholds).\n\n"
        "**How to use it.** Open it in GIS, or add it in the map viewer, and style or label by `max_alert_name`."),
    "glofas_kenya_river_alerts.geojson": (
        "Alert map: river network (pixels)", "GeoJSON",
        "**What it is.** Every river pixel inside Kenya as a small map square (0.05 degrees, about 5 km), each with the highest alert in the next 15 days. It is for advanced users.\n\n"
        "**Attributes**\n\n"
        "- `max_alert_level`: 0 None, 1 Watch, 2 Warning, 3 Severe.\n"
        "- `first_alert_lead_day`: days ahead of the first alert.\n"
        "- `max_p_gt_2y`: the biggest share of members (0 to 1) above the 2-year flood.\n"
        "- `mean_q_m3s`: the pixel's average river flow in m3/s.\n"
        "- `thr_2y_m3s`: the pixel's 2-year flood flow in m3/s.\n\n"
        "**Keep in mind.** It is a large file, so it can take a moment to load in the viewer."),
    "glofas_kenya_terria_layers.json": (
        "Viewer layers with legend (Terria file)", "JSON",
        "**What it is.** An optional catalog file for the IHP-WINS map viewer, for advanced users.\n\n"
        "**What it adds.** The river-network and river-point layers with a legend, the forecast dates and click-through details, so you do not have to style the map yourself.\n\n"
        "**How to use it.** In the map viewer choose *Upload data* (or add by web address) and select this file. The layers always show the latest forecast."),
    "glofas_kenya_qa.json": (
        "Run quality report", "JSON",
        "**What it is.** A technical check of the latest update, for advanced users.\n\n"
        "**What it contains.** The forecast issue date, the number of forecast members, how many river pixels were scanned and how many are in alert, and any data-quality warnings "
        "(for example a river point placed far from its nominal location).\n\n"
        "**When to read it.** If a result looks unusual or an expected update is missing."),
    "glofas_kenya_basin_overview.csv": (
        "Basin overview", "CSV",
        "One row per river basin: number of river points, highest alert level and the earliest lead day with a Watch or higher."),
    "glofas_kenya_alert_grid.nc": (
        "Gridded alerts and probabilities", "NetCDF",
        "The river-network scan as a NetCDF grid for GIS and analysis: maximum alert level, first alert lead day, maximum probability of exceeding the 5-year flood, "
        "river and inside-Kenya masks. Grid: 0.05 degree, Kenya bounding box."),
}

# files kept in the project's docs/ folder and published alongside the daily outputs: their descriptions are written above,
# but they are not "daily" resources, so they carry no forecast date
DOCS = {f: _ALL[f] for f in ("early_warning_guide.md", "glofas_kenya_april2024_terria.json", "glofas_kenya_april2024_backtest.csv")}
RESOURCES = {f: v for f, v in _ALL.items() if f not in DOCS}

# Resources kept out of the public dataset. They are still written to out/ on every run for local use.
RETIRED = ["glofas_kenya_basin_overview.csv", "glofas_kenya_alert_grid.nc"]

# Order on the dataset page: the tables people read first, then the raster, the back-test, the guide,
# and last the files for advanced users (map layers, viewer catalog, quality report).
ORDER = [
    "glofas_kenya_alert_summary.csv",
    "glofas_kenya_forecast_long.csv",
    "glofas_kenya_thresholds.csv",
    "glofas_kenya_alert_level.tif",
    "glofas_kenya_april2024_backtest.csv",
    "glofas_kenya_april2024_terria.json",
    "early_warning_guide.md",
    "glofas_kenya_points.geojson",
    "glofas_kenya_river_alerts.geojson",
    "glofas_kenya_terria_layers.json",
    "glofas_kenya_qa.json",
] + RETIRED
