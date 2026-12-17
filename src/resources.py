"""Titles, descriptions and order of the resources published on IHP-WINS (early-warning oriented)."""

# filename -> (title, format, description). Order here is the order on the dataset page.
RESOURCES = {
    "glofas_kenya_alert_summary.csv": (
        "Alert summary by river point", "CSV",
        "Start here. One row per river point (15 points across Kenya's main basins) with the outcome of the next 15 days.\n\n"
        "- **point_id, basin, point_name, lat, lon**: the river point and its position (on the nearest model river).\n"
        "- **init_date**: the day the forecast was issued. The period covered is the 15 days after it.\n"
        "- **max_alert_level, max_alert_name**: the highest alert reached on any of the 15 days: 0 None, 1 Watch, 2 Warning, 3 Severe.\n"
        "- **max_alert_valid_date, max_alert_lead_day**: the day, and the number of days ahead, when that highest alert occurs. With no alert, the first day is shown and has no meaning.\n"
        "- **first_watch_lead_day**: days ahead until a Watch or higher is first reached; -1 means never.\n"
        "- **peak_q_median, peak_valid_date**: the highest daily discharge (m3/s) of the median ensemble member, and the day it occurs.\n"
        "- **max_p_gt_2y**: the largest share of the 51 ensemble members above the 2-year flood level on any day (0 to 1).\n"
        "- **thr_2y, thr_5y, thr_20y**: the flood levels (m3/s) the alerts are measured against.\n"
        "- **snap_km**: distance the point was moved to reach the nearest model river. verify_location = true means the position has not yet been checked against the real gauge.\n\n"
        "Alert rules (provisional): Watch when at least 30% of members exceed the 2-year flood; Warning when 30% exceed the 5-year or 60% exceed the 2-year; "
        "Severe when 30% exceed the 20-year or 60% exceed the 5-year."),
    "glofas_kenya_forecast_long.csv": (
        "Daily forecast by river point", "CSV",
        "The day-by-day forecast behind the summary: one row per river point and forecast day (lead day 1 to 15). Use it to see when a river is expected to rise and how much the members agree.\n\n"
        "- **point_id, basin, point_name, lat, lon**: the river point (lat and lon let the viewer place it on the map).\n"
        "- **init_date, valid_date, lead_day**: the day the forecast was issued, the day the row refers to, and the number of days between them.\n"
        "- **n_members**: number of ensemble members used (51).\n"
        "- **q_median, q_p10, q_p90, q_max**: discharge in m3/s of the median member, the 10th and 90th percentile (10% of members are below and above) and the highest member. "
        "A wide gap between q_p10 and q_p90 means the members disagree. q_max is a single member and is often an outlier.\n"
        "- **p_gt_2y, p_gt_5y, p_gt_20y**: the share of members (0 to 1) above the 2-, 5- and 20-year flood level on that day.\n"
        "- **alert_level, alert_name**: the alert for that day (0 None, 1 Watch, 2 Warning, 3 Severe) using the rules in the Alert summary."),
    "glofas_kenya_thresholds.csv": (
        "Flood thresholds at river points", "CSV",
        "The flood levels each alert is measured against, one row per river point.\n\n"
        "- **point_id, point_name, basin, lat, lon**: the river point.\n"
        "- **q_2y_m3s, q_5y_m3s, q_20y_m3s**: discharge (m3/s) of a flood expected on average once every 2, 5 and 20 years.\n\n"
        "Values come from the official GloFAS v4 flood thresholds at the model river cell used for the point. They are model values, not gauge values, "
        "so they may differ from the flows measured at the real gauge."),
    "glofas_kenya_alert_level.tif": (
        "Alert map: river network (GeoTIFF raster)", "GeoTIFF",
        "The alert map of the whole river network as a raster for GIS (EPSG:4326, 0.05 degree pixels, about 5 km). Each pixel holds the highest alert in the 15-day forecast window. "
        "Values: 0 none; 1 no alert but a few ensemble members above the 2-year flood; 2 Watch; 3 Warning; 4 Severe; 255 not river or outside Kenya."),
    "glofas_kenya_points.geojson": (
        "Alert map: river points", "GeoJSON",
        "The 15 river points as a map layer for GIS or the map viewer. Each point carries the same attributes as the Alert summary (alert level and name, first alert day, "
        "peak discharge, share of members above the 2-year flood, thresholds)."),
    "glofas_kenya_river_alerts.geojson": (
        "Alert map: river network (pixels)", "GeoJSON",
        "Every river-network pixel (0.05 degree square) inside Kenya as a map layer. Attributes: **max_alert_level** (0 None, 1 Watch, 2 Warning, 3 Severe), "
        "**first_alert_lead_day** (days ahead of the first alert), **max_p_gt_2y** (highest share of members above the 2-year flood), **mean_q_m3s** (mean discharge of the pixel) "
        "and **thr_2y_m3s** (the 2-year flood level). It is a large file, so it can take a moment to load."),
    "glofas_kenya_terria_layers.json": (
        "Viewer layers with legend (Terria file)", "JSON",
        "Optional catalog file for the IHP-WINS map viewer. Add it in the viewer (Upload data, or by its web address) to get the river-network and river-point layers with a legend, "
        "the forecast dates and click-through details. The layers always show the latest forecast."),
    "glofas_kenya_alert_grid.nc": (
        "Gridded alerts and probabilities", "NetCDF",
        "The river-network scan as a NetCDF grid for GIS and analysis: maximum alert level, first alert lead day, maximum probability of exceeding the 5-year flood, "
        "river and inside-Kenya masks. Grid: 0.05 degree, Kenya bounding box."),
    "glofas_kenya_qa.json": (
        "Run quality report", "JSON",
        "Technical report of the latest run: forecast issue date, number of ensemble members, number of river pixels scanned and in alert, and data-quality warnings "
        "(for example a river point placed far from its nominal location). Check it if a result looks unusual."),
    "glofas_kenya_basin_overview.csv": (
        "Basin overview", "CSV",
        "One row per river basin: number of river points, highest alert level and the earliest lead day with a Watch or higher."),
}

# files kept in the project's docs/ folder and published alongside the daily outputs
DOCS = {
    "early_warning_guide.md": (
        "Guide: how to read and use the alerts", "Markdown",
        "How to read the alert levels, what each file contains, how to use the forecast day to day, and the limits of the information. Read before using the alerts."),
    "glofas_kenya_april2024_terria.json": (
        "Back-test: April 2024 floods (story map for the viewer)", "JSON",
        "A guided story in the map viewer showing what this system would have forecast before the April-May 2024 floods in Kenya, on five issue dates (5, 12, 18 and 25 April and 1 May 2024). "
        "It shows the alerts on the Tana and Mara rivers, how many days ahead they appeared, and what the forecast missed (the Nzoia). "
        "Add it in the viewer with Upload data or its web address, then press Story. Forecast data are from the GloFAS archive of past forecasts and are fixed: this file does not change."),
    "glofas_kenya_april2024_backtest.csv": (
        "Back-test: April 2024 floods (alerts by issue date)", "CSV",
        "What this system would have forecast before the April-May 2024 floods, for five issue dates (5, 12, 18 and 25 April and 1 May 2024) and each river point.\n\n"
        "- **issue_date**: the day the past forecast was issued.\n"
        "- **point_id, point_name, basin, lat, lon**: the river point.\n"
        "- **max_alert_level, max_alert_name**: the highest alert in the 15 days after the issue date (0 None, 1 Watch, 2 Warning, 3 Severe).\n"
        "- **first_watch_lead_day**: days ahead until a Watch or higher; -1 means none.\n"
        "- **peak_q_median**: highest median discharge (m3/s) in the window.\n"
        "- **max_p_gt_2y**: largest share of members above the 2-year flood.\n\n"
        "Alerts appeared on the Tana and Mara rivers before the event and none on the Nzoia, where the flood levels used appear too high. These are past forecasts and do not change."),
}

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
