"""Daily GloFAS pipeline for the Kenya.

  python run_daily.py                    fetch, process, write out/
  python run_daily.py --publish          also upload to IHP-WINS
  python run_daily.py --publish --prune  same, and delete the retired resources from the dataset
  python run_daily.py --rebuild-thresholds
"""
import argparse
import datetime as dt
import json
import logging
import sys
from pathlib import Path

import pandas as pd
import xarray as xr

sys.path.insert(0, str(Path(__file__).parent / "src"))
import process as P  # noqa: E402

log = logging.getLogger("glofas")


def _snap_mask(cfg, grid_da):
    """Boolean mask of pixels inside the Kenya boundary (no buffer), so points do not snap across the border."""
    bcfg = cfg.get("boundary")
    if not bcfg:
        return None
    bp = Path(bcfg["path"])
    bp = bp if bp.is_absolute() else Path(cfg.get("_root", ".")) / bp
    geom = P.load_boundary(bp, 0.0)
    return P.inside_mask(geom, grid_da["latitude"].values, grid_da["longitude"].values)


def ensure_thresholds(cfg, rebuild, c=None):
    """Point thresholds and (optionally) gridded thresholds. Processes one year at a time to keep memory low."""
    data = Path(cfg["data_dir"])
    f_th, f_pts, f_grid = data / "thresholds.json", data / "points_snapped.json", data / "grid_thresholds.nc"
    use_grid = cfg.get("grid", {}).get("enabled", False)
    if f_th.exists() and f_pts.exists() and (f_grid.exists() or not use_grid) and not rebuild:
        raw = json.loads(f_th.read_text())
        th = {k: {int(rp): v for rp, v in t.items()} for k, t in raw.items()}
        grid = xr.open_dataset(f_grid).load() if use_grid else None
        return th, json.loads(f_pts.read_text()), grid
    off = cfg.get("official_thresholds")
    if off:  # official GloFAS thresholds: no reanalysis download needed
        rps = cfg["return_periods"]
        folder = Path(off["dir"])
        folder = folder if folder.is_absolute() else Path(cfg.get("_root", ".")) / folder
        grid = P.load_official_thresholds(folder, off["pattern"], cfg["bbox_nwse"], rps)
        pts = P.snap_points(grid["mean_q"], cfg["points"], cfg["snap_radius_deg"], _snap_mask(cfg, grid["mean_q"]))
        th = {}
        for p in pts:
            sel = grid.sel(latitude=p["grid_lat"], longitude=p["grid_lon"])
            th[p["id"]] = {int(rp): float(sel[f"thr_{rp}y"]) for rp in rps}
        f_th.write_text(json.dumps(th, indent=1))
        f_pts.write_text(json.dumps(pts, indent=1))
        grid.to_netcdf(f_grid)
        return th, pts, (grid if use_grid else None)
    import fetch as F
    c = c or F.client(cfg)
    y0, y1 = cfg["hist"]["years"]
    rps = cfg["return_periods"]
    paths, amax, tot, cnt = {}, {}, None, 0
    for y in range(y0, y1 + 1):  # pass 1: annual maxima grid and mean discharge
        paths[y] = F.fetch_historical_year(c, cfg, y, data / "hist" / f"hist_{y}.nc")
        da = P.open_discharge(paths[y]).load()
        amax[y] = da.max("time")
        sm = da.sum("time", skipna=True)
        tot = sm if tot is None else tot + sm
        cnt += int(da.sizes["time"])
    mean_q = tot / cnt
    pts = P.snap_points(mean_q, cfg["points"], cfg["snap_radius_deg"], _snap_mask(cfg, mean_q))
    series = {p["id"]: [] for p in pts}
    for y in range(y0, y1 + 1):  # pass 2: daily series at points (needed for gauge comparison)
        da = P.open_discharge(paths[y]).load()
        for p in pts:
            s = P.pick(da, p)
            series[p["id"]].append(pd.DataFrame({"date": pd.to_datetime(s["time"].values), "q_model": s.values}))
    th = {}
    for p in pts:
        df = pd.concat(series[p["id"]], ignore_index=True)
        df.to_csv(data / f"hist_{p['id']}.csv", index=False)
        am = df.assign(y=df.date.dt.year).groupby("y").q_model.max()
        th[p["id"]] = P.gumbel_thresholds(am.values, rps)
    f_th.write_text(json.dumps(th, indent=1))
    f_pts.write_text(json.dumps(pts, indent=1))
    grid = None
    if use_grid:
        stack = xr.concat([amax[y] for y in sorted(amax)], dim="year")
        g = P.gumbel_grid(stack, rps)
        grid = xr.Dataset({**{f"thr_{rp}y": (("latitude", "longitude"), g[rp]) for rp in rps}, "mean_q": mean_q},
                          coords={"latitude": mean_q["latitude"], "longitude": mean_q["longitude"]})
        grid.to_netcdf(f_grid)
    return th, pts, grid


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(Path(__file__).parent / "config.json"))
    ap.add_argument("--publish", action="store_true")
    ap.add_argument("--prune", action="store_true", help="with --publish: also delete the retired resources (extra CSV, GeoTIFF, NetCDF) from the dataset")
    ap.add_argument("--rebuild-thresholds", action="store_true")
    ap.add_argument("--date", help="back-test: use the forecast issued on this date (YYYY-MM-DD, 2023-07-26 or later); writes to out/backtest_<date> and never publishes")
    a = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    cfg = json.loads(Path(a.config).read_text())
    cfg["_root"] = str(Path(a.config).resolve().parent)
    rps, rules = cfg["return_periods"], cfg["alert_rules"]

    import fetch as F
    c = F.client(cfg)
    th, pts, grid = ensure_thresholds(cfg, a.rebuild_thresholds, c)
    # carry optional per-point settings (e.g. action_q_model) from config into snapped points
    extra = {p["id"]: p for p in cfg["points"]}
    pts = [{**p, **{k: v for k, v in extra[p["id"]].items() if k in ("action_q_model", "verify", "name")}} for p in pts]

    if a.date:
        init = dt.date.fromisoformat(a.date)
        if init < dt.date(2023, 7, 26):
            raise SystemExit("--date must be 2023-07-26 or later: the v4 thresholds only apply to forecasts from that day")
        if a.publish:
            raise SystemExit("--date is for back-testing and cannot be combined with --publish")
        cfg["out_dir"] = str(Path(cfg["out_dir"]) / f"backtest_{init:%Y%m%d}")
        ctrl, pert = F.fetch_forecast(c, cfg, init, Path(cfg["data_dir"]) / "forecast")
    else:
        init, (ctrl, pert) = F.fetch_latest_forecast(c, cfg, Path(cfg["data_dir"]) / "forecast")
    fc = P.open_forecast(ctrl, pert)
    if grid is not None:  # make sure forecast and threshold grids line up
        fc = fc.reindex(latitude=grid['latitude'], longitude=grid['longitude'], method='nearest', tolerance=0.01)
    df = P.summarise(fc, init, pts, th, rps, rules)
    summ = P.point_summary(df, pts, th, rps)
    qa = P.qa_report(fc, pts, df, init)
    gds = gj = None
    if grid is not None:
        gcfg = cfg["grid"]
        thr = {rp: grid[f"thr_{rp}y"].values for rp in rps}
        inside, outside = None, "drop"
        bcfg = cfg.get("boundary")
        if bcfg:
            bpath = Path(bcfg["path"]) if Path(bcfg["path"]).is_absolute() else Path(a.config).parent / bcfg["path"]
            geom = P.load_boundary(bpath, bcfg.get("buffer_deg", 0.0))
            inside, outside = P.inside_mask(geom, grid["latitude"].values, grid["longitude"].values), bcfg.get("outside", "drop")
            for p_ in pts:  # warn if a named point lies outside the boundary
                if not P.inside_mask(geom, [p_["grid_lat"]], [p_["grid_lon"]])[0, 0]:
                    log.warning("Point %s snapped outside the Kenya boundary", p_["id"])
        min_q = gcfg.get("min_rl2", 50.0) if cfg.get("official_thresholds") else gcfg["min_mean_q"]
        gds = P.grid_alerts(fc, thr, grid["mean_q"], rps, rules, min_q, inside, outside)
        gj = P.grid_geojson(gds, grid["mean_q"], thr, gcfg["min_level_to_export"])
        qa["river_pixels_before_mask"] = int(gds.attrs["river_pixels_before_mask"])
        qa["river_pixels"] = int(gds["river_mask"].sum())
        qa["boundary_mode"] = outside if bcfg else "none"
        qa["river_pixels_in_alert"] = int((gds["max_alert_level"] >= 1).sum())
    files = P.write_outputs(cfg["out_dir"], df, summ, th, qa, gds, gj)
    for i in qa["issues"]:
        log.warning("QA: %s", i)
    log.info("wrote %d files to %s", len(files), cfg["out_dir"])
    if a.publish:
        import publish as U
        U.publish(cfg, files, init, prune=a.prune)
    return 0


if __name__ == "__main__":
    sys.exit(main())
