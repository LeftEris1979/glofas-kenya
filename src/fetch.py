"""Download GloFAS data from the Copernicus Early Warning Data Store (EWDS).

Parameter names follow the EWDS dataset forms as documented at the time of writing.
If a request is rejected, open the dataset page, tick the same options in the
download form and compare with 'Show API request'.
"""
import datetime as dt
import logging
import os
import time
from pathlib import Path

import cdsapi

log = logging.getLogger("glofas.fetch")
VAR = "river_discharge_in_the_last_24_hours"
FC_VAR = "average_river_discharge_in_the_last_24_hours"  # forecast form since the v5 change


def client(cfg):
    key = os.environ.get("EWDS_KEY")
    kw = {"url": cfg["ewds_url"]}
    if key:
        kw["key"] = key  # otherwise ~/.cdsapirc is used
    return cdsapi.Client(**kw)


def _retrieve(c, dataset, req, out, tries=3):
    out = Path(out)
    if out.exists() and out.stat().st_size > 0:
        log.info("exists, skipping %s", out.name)
        return out
    out.parent.mkdir(parents=True, exist_ok=True)
    for k in range(1, tries + 1):
        try:
            c.retrieve(dataset, req, str(out))
            return out
        except Exception as e:  # network or queue errors
            log.warning("attempt %d/%d failed for %s: %s", k, tries, out.name, e)
            if out.exists():
                out.unlink()
            if k == tries or any(t in str(e).lower() for t in ("invalid request", "licence")):
                raise
            time.sleep(30 * k)


def fetch_historical_year(c, cfg, year, out):
    h = cfg["hist"]
    req = {
        "system_version": [h["system_version"]],
        "hydrological_model": ["lisflood"],
        "product_type": [h["product_type"]],
        "variable": [h.get("variable", VAR)],
        "timespan": [h.get("timespan", "time_mean")],
        "year": [str(year)],
        "month": [f"{m:02d}" for m in range(1, 13)],
        "day": [f"{d:02d}" for d in range(1, 32)],
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": cfg["bbox_nwse"],
    }
    return _retrieve(c, "cems-glofas-historical", req, out)


def fetch_forecast(c, cfg, date, out_dir):
    """Returns (control_path, perturbed_path) for the forecast initialised on `date`."""
    f = cfg["forecast"]
    base = {
        "system_version": f["system_version"],
        "forcing": f.get("forcing", "ecmwf_ifs"),
        "timespan": [f.get("timespan", "time_mean")],
        "variable": [FC_VAR],
        "year": [f"{date.year}"],
        "month": [f"{date.month:02d}"],
        "day": [f"{date.day:02d}"],
        "leadtime_hour": [str(h) for h in f["lead_hours"]],
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": cfg["bbox_nwse"],
    }
    d = Path(out_dir)
    tag = date.strftime("%Y%m%d")
    ctrl = _retrieve(c, "cems-glofas-forecast", {**base, "product_type": ["control_forecast"]}, d / f"fc_{tag}_control.nc")
    pert = _retrieve(c, "cems-glofas-forecast", {**base, "product_type": ["ensemble_perturbed_forecasts"]}, d / f"fc_{tag}_perturbed.nc")
    return ctrl, pert


def fetch_latest_forecast(c, cfg, out_dir, today=None, max_back=2):
    """Try today, then fall back day by day if the run is not yet published."""
    today = today or dt.datetime.now(dt.timezone.utc).date()
    last = None
    for back in range(max_back + 1):
        date = today - dt.timedelta(days=back)
        try:
            return date, fetch_forecast(c, cfg, date, out_dir)
        except Exception as e:
            last = e
            log.warning("forecast for %s unavailable: %s", date, e)
    raise RuntimeError(f"No forecast found in last {max_back + 1} days") from last
