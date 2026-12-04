"""Titles, descriptions and order of the resources published on IHP-WINS (early-warning oriented)."""

# filename -> (title, format, description). Order here is the order on the dataset page.
RESOURCES = {
    "glofas_kenya_alert_summary.csv": (
        "Alert summary by river point", "CSV",
        "Start here. One row per river point (15 points across Kenya's main basins): the highest alert level in the next 15 days "
        "(0 None, 1 Watch, 2 Warning, 3 Severe), the day it is first reached, the first day with a Watch or higher (first_watch_lead_day), "
        "peak median discharge and the highest share of ensemble members above the 2-year flood level (max_p_gt_2y), with the 2-, 5- and 20-year "
        "thresholds. verify_location = true means the river point's position has not yet been checked on the ground."),
    "glofas_kenya_basin_overview.csv": (
        "Basin overview", "CSV",
        "One row per river basin: number of river points, highest alert level and the earliest lead day (in days) with a Watch or higher. "
        "A quick view of where attention is needed."),
    "glofas_kenya_points.geojson": (
        "Alert map: river points", "GeoJSON",
        "The 15 river points as a map layer, with the alert summary attributes. Coloured by alert level: green None, light green a few ensemble members above the 2-year flood, yellow Watch, orange Warning, red Severe. "
        "Use in Terria or any GIS."),
    "glofas_kenya_river_alerts.geojson": (
        "Alert map: river network (pixels)", "GeoJSON",
        "Every river-network pixel (0.05 degree square) inside Kenya, drawn as a coloured square, by the highest alert level in the next 15 days: green = none, light green = a few "
        "ensemble members above the 2-year flood, yellow = Watch, orange = Warning, red = Severe. Attributes: alert level, first alert day, "
        "highest share of members above the 2-year flood and the 2-year flood level."),
    "glofas_kenya_alert_level.tif": (
        "Alert map: river network (GeoTIFF raster)", "GeoTIFF",
        "The river-network alert map as a raster for GIS (EPSG:4326, 0.05 degree pixels). Values: 0 none (green), 1 a few members above the 2-year flood (light green), "
        "2 Watch (yellow), 3 Warning (orange), 4 Severe (red), 255 not river or outside Kenya. Highest alert in the 15-day forecast window. Some viewers ignore the colour table and show greyscale: use the viewer layers file for the legend."),
    "glofas_kenya_terria_layers.json": (
        "Viewer layers with legend (Terria file)", "JSON",
        "Catalog file for the IHP-WINS map viewer. Upload it once in the viewer (Upload data) to add the river-network and river-point layers with a colour legend, "
        "descriptions and click-through information. The layers always show the latest forecast."),
    "glofas_kenya_forecast_long.csv": (
        "Daily forecast by river point", "CSV",
        "Day-by-day forecast for each river point (with lat and lon, so the viewer can place it on the map) and lead day (1 to 15): median, 10th and 90th percentile and maximum discharge in m3/s, "
        "probability of exceeding the 2-, 5- and 20-year flood (p_gt_2y, p_gt_5y, p_gt_20y) and the alert level. Use it to see how a river is expected to evolve."),
    "glofas_kenya_thresholds.csv": (
        "Flood thresholds at river points", "CSV",
        "Discharge (m3/s) for the 2-, 5- and 20-year return period at each river point (with lat and lon), taken from the official GloFAS v4 flood thresholds at the "
        "river pixel used for the point. Model values, not gauge values."),
    "glofas_kenya_alert_grid.nc": (
        "Gridded alerts and probabilities", "NetCDF",
        "The river-network scan as a NetCDF grid for GIS and analysis: maximum alert level, first alert lead day, maximum probability of exceeding the 5-year flood, "
        "river and inside-Kenya masks. Grid: 0.05 degree, Kenya bounding box."),
    "glofas_kenya_qa.json": (
        "Run quality report", "JSON",
        "Technical report of the latest run: forecast issue date, number of ensemble members, number of river pixels scanned and in alert, and data-quality warnings. "
        "Check this if results look unusual."),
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
        "The same back-test as a table: for each of the five issue dates and each river point, the highest alert level in the following 15 days, the first day with a Watch or higher, the peak flow and the share of forecasts above the 2-year flood. "
        "These are past forecasts and are fixed."),
}

# Resources kept out of the public dataset. They are still written to out/ on every run for local use.
RETIRED = ["glofas_kenya_basin_overview.csv", "glofas_kenya_alert_grid.nc"]

ORDER = [f for f in RESOURCES if f not in RETIRED] + list(DOCS) + RETIRED

