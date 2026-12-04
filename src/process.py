"""Point extraction, local return-period thresholds, exceedance probabilities and alert levels."""
import json
import logging
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

EULER = 0.5772156649015329
DIS_NAMES = ("dis24", "river_discharge_in_the_last_24_hours", "dis")


# ---------------------------------------------------------------- reading
def _std_names(ds):
    ren = {a: b for a, b in (("lat", "latitude"), ("lon", "longitude")) if a in ds.dims or a in ds.coords}
    return ds.rename(ren) if ren else ds


def _to_time_dim(da):
    if "valid_time" in da.coords and da["valid_time"].ndim == 1:
        d = da["valid_time"].dims[0]
        if "time" in da.coords and "time" not in da.dims:
            da = da.drop_vars("time")
        da = da.swap_dims({d: "valid_time"}).rename({"valid_time": "time"})
        da = da.drop_vars([c for c in ("step", "forecast_period") if c in da.coords])
    elif "step" in da.dims and "time" in da.coords:
        t0 = pd.to_datetime(np.atleast_1d(da["time"].values)).ravel()[0]
        da = da.drop_vars("time").assign_coords(step=t0 + pd.to_timedelta(da["step"].values)).rename(step="time")
    return da


def _members(da):
    for d in ("number", "ensemble", "member"):
        if d in da.dims:
            return da.rename({d: "member"}) if d != "member" else da
    return da.expand_dims(member=[0])



_CORE_DIMS = {"time", "latitude", "longitude", "number", "ensemble", "member", "step", "valid_time"}


def _squeeze_extra(da):
    """Drop size-1 dimensions that are not part of the core layout (e.g. forecast_reference_time)."""
    for d in list(da.dims):
        if d in _CORE_DIMS:
            continue
        if da.sizes[d] != 1:
            raise ValueError(f"Unexpected dimension '{d}' of size {da.sizes[d]}; expected a single forecast date per file")
        da = da.isel({d: 0}, drop=True)
    return da


def open_discharge(path):
    ds = _std_names(xr.open_dataset(path))
    var = next((v for v in DIS_NAMES if v in ds.data_vars), None) or list(ds.data_vars)[0]
    return _squeeze_extra(_to_time_dim(ds[var]))


def open_forecast(ctrl_path, pert_path):
    parts = [_members(open_discharge(p)) for p in (ctrl_path, pert_path) if p]
    parts = [p.assign_coords(member=np.arange(p.sizes["member"])) for p in parts]
    fc = xr.concat(parts, dim="member").assign_coords(member=lambda x: np.arange(x.sizes["member"]))
    return fc.transpose("member", "time", "latitude", "longitude")


# ---------------------------------------------------------------- points
def snap_points(mean_q, points, radius, inside=None):
    """Move each nominal point to the highest-discharge pixel within `radius` degrees (the river channel)."""
    lat, lon = mean_q["latitude"].values, mean_q["longitude"].values
    out = []
    for p in points:
        i = np.where(np.abs(lat - p["lat"]) <= radius)[0]
        j = np.where(np.abs(lon - p["lon"]) <= radius)[0]
        if not len(i) or not len(j):
            raise ValueError(f"Point {p['id']} outside data window")
        sub = mean_q.values[np.ix_(i, j)]
        if inside is not None:  # prefer pixels inside the boundary; fall back to the plain maximum if there are none
            ins = np.asarray(inside, dtype=bool)[np.ix_(i, j)]
            if np.isfinite(np.where(ins, sub, np.nan)).any():
                sub = np.where(ins, sub, np.nan)
        if np.all(np.isnan(sub)):
            raise ValueError(f"Point {p['id']}: no valid river pixel within {radius} deg")
        a, b = np.unravel_index(np.nanargmax(sub), sub.shape)
        glat, glon = float(lat[i[a]]), float(lon[j[b]])
        dist_km = float(np.hypot((glat - p["lat"]) * 111.0, (glon - p["lon"]) * 111.0 * np.cos(np.radians(p["lat"]))))
        out.append({**p, "grid_lat": glat, "grid_lon": glon, "snap_km": round(dist_km, 1), "mean_q": float(sub[a, b])})
    return out


def pick(da, p):
    return da.sel(latitude=p["grid_lat"], longitude=p["grid_lon"], method="nearest", tolerance=0.03)


# ---------------------------------------------------------------- thresholds
def gumbel_thresholds(annual_max, rps):
    """Gumbel fitted with the first two L-moments, as in the GloFAS threshold method."""
    x = np.sort(np.asarray(annual_max, float))
    x = x[~np.isnan(x)]
    n = len(x)
    if n < 10:
        raise ValueError(f"Need at least 10 annual maxima, got {n}")
    b0 = x.mean()
    b1 = np.sum(np.arange(n) / (n - 1) * x) / n
    l1, l2 = b0, 2 * b1 - b0
    alpha = l2 / np.log(2)
    xi = l1 - EULER * alpha
    return {int(rp): float(xi - alpha * np.log(-np.log(1 - 1.0 / rp))) for rp in rps}


def annual_maxima(series):
    s = pd.Series(series.values, index=pd.to_datetime(series["time"].values)).dropna()
    return s.groupby(s.index.year).max()


def build_thresholds(hist_da, points, rps):
    """hist_da: (time, latitude, longitude). Returns thresholds dict and per-point history frames."""
    th, hist = {}, {}
    for p in points:
        s = pick(hist_da, p)
        am = annual_maxima(s)
        th[p["id"]] = gumbel_thresholds(am.values, rps)
        hist[p["id"]] = pd.DataFrame({"date": pd.to_datetime(s["time"].values), "q_model": s.values})
    return th, hist


# ---------------------------------------------------------------- alerts
def classify(probs, rules):
    """probs: {rp: probability}. Returns (level, name)."""
    for r in rules:  # highest first
        if any(probs.get(c["rp"], 0.0) >= c["p"] for c in r["any"]):
            return r["level"], r["name"]
    return 0, "None"


def summarise(fc, init_date, points, thresholds, rps, rules):
    rows = []
    for p in points:
        s = pick(fc, p).transpose("member", "time")
        arr = s.values
        times = pd.to_datetime(s["time"].values)
        th = thresholds[p["id"]]
        for k, t in enumerate(times):
            q = arr[:, k]
            q = q[~np.isnan(q)]
            if q.size == 0:
                continue
            probs = {rp: float(np.mean(q > th[rp])) for rp in rps}
            level, name = classify(probs, rules)
            row = {
                "point_id": p["id"], "basin": p.get("basin", ""), "point_name": p["name"], "lat": p["grid_lat"], "lon": p["grid_lon"],
                "init_date": init_date.isoformat(), "valid_date": t.date().isoformat(), "lead_day": int(round((t - pd.Timestamp(init_date)).total_seconds() / 86400)),
                "n_members": int(q.size), "q_median": float(np.median(q)), "q_p10": float(np.percentile(q, 10)),
                "q_p90": float(np.percentile(q, 90)), "q_max": float(q.max()),
                **{f"p_gt_{rp}y": probs[rp] for rp in rps},
                "alert_level": level, "alert_name": name,
            }
            if p.get("action_q_model") is not None:
                row["p_gt_action"] = float(np.mean(q > p["action_q_model"]))
            rows.append(row)
    return pd.DataFrame(rows)


def point_summary(df, points, thresholds, rps):
    out = []
    for p in points:
        d = df[df.point_id == p["id"]]
        if d.empty:
            continue
        top = d.loc[d.alert_level.idxmax()]
        first = d[d.alert_level >= 1]
        peak = d.loc[d.q_median.idxmax()]
        out.append({
            "point_id": p["id"], "basin": p.get("basin", ""), "point_name": p["name"], "lat": p["grid_lat"], "lon": p["grid_lon"],
            "init_date": d.init_date.iloc[0], "max_alert_level": int(top.alert_level), "max_alert_name": top.alert_name,
            "max_alert_valid_date": top.valid_date, "max_alert_lead_day": int(top.lead_day),
            "first_watch_lead_day": int(first.lead_day.min()) if len(first) else -1,
            "peak_q_median": float(peak.q_median), "peak_valid_date": peak.valid_date,
            "max_p_gt_2y": float(d[f"p_gt_{rps[0]}y"].max()),
            **{f"thr_{rp}y": thresholds[p["id"]][rp] for rp in rps},
            "snap_km": p["snap_km"], "verify_location": bool(p.get("verify", False)),
        })
    return pd.DataFrame(out)


ALERT_COLOURS = {0: "#2e9e5b", 1: "#f2c200", 2: "#f28c00", 3: "#d7191c"}
SOME_SIGNAL = "#a6d96a"  # level 0 but some ensemble members above the 2-year flood


def alert_colour(level, p2=0.0):
    """Green when no flood is forecast, light green when a few members exceed the 2-year flood, then yellow, orange, red."""
    level = int(level)
    if level == 0 and p2 and p2 > 0:
        return SOME_SIGNAL
    return ALERT_COLOURS.get(level, "#888888")


def to_geojson(summary):
    feats = []
    for r in summary.to_dict("records"):
        lon, lat = r.pop("lon"), r.pop("lat")
        r.update({"marker-color": alert_colour(r.get("max_alert_level", 0), r.get("max_p_gt_2y", 0)), "marker-size": "large",
                  "stroke": "#222222"})
        feats.append({"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]}, "properties": r})
    return {"type": "FeatureCollection", "features": feats}




# ---------------------------------------------------------------- country boundary
def load_boundary(path, buffer_deg=0.0):
    import shapely
    from shapely.geometry import shape
    from shapely.ops import unary_union
    gj = json.loads(Path(path).read_text())
    geoms = [shape(f["geometry"]) for f in gj["features"]]
    geom = unary_union(geoms)
    if not geom.is_valid:
        geom = geom.buffer(0)
    if buffer_deg:
        geom = geom.buffer(buffer_deg)
    shapely.prepare(geom)
    return geom


def inside_mask(geom, lat, lon):
    """Boolean array (lat, lon): True where the pixel centre is inside the boundary."""
    import shapely
    la, lo = np.meshgrid(np.asarray(lat, float), np.asarray(lon, float), indexing="ij")
    return shapely.contains_xy(geom, lo, la)


# ---------------------------------------------------------------- river-network scan (gridded)
def load_official_thresholds(folder, pattern, bbox_nwse, rps):
    """Official GloFAS flood thresholds (global NetCDF per return period), cropped to the bounding box.

    Returns a Dataset with thr_<rp>y and `mean_q`. The official files carry no discharge climatology, so
    `mean_q` is the 2-year return level, used only as a size-of-river proxy for river masking and point snapping.
    """
    n, w, s_, e = bbox_nwse
    out = {}
    for rp in rps:
        f = Path(folder) / pattern.format(rp=float(rp))
        if not f.exists():
            raise FileNotFoundError(f"Official threshold file missing: {f}")
        with xr.open_dataset(f) as ds:
            ren = {a: b for a, b in (("lat", "latitude"), ("lon", "longitude")) if a in ds.dims}
            ds = ds.rename(ren)
            var = [v for v in ds.data_vars if ds[v].ndim == 2][0]
            da = ds[var]
            lat = da["latitude"].values
            lat_sl = slice(n, s_) if lat[0] > lat[-1] else slice(s_, n)
            out[rp] = da.sel(latitude=lat_sl, longitude=slice(w, e)).load().astype("float64")
    ref = out[rps[0]]
    return xr.Dataset({**{f"thr_{rp}y": ((("latitude", "longitude")), out[rp].values) for rp in rps},
                       "mean_q": (("latitude", "longitude"), out[2 if 2 in out else rps[0]].values)},
                      coords={"latitude": ref["latitude"].values, "longitude": ref["longitude"].values})


def gumbel_grid(amax, rps):
    """amax: DataArray (year, latitude, longitude). Vectorised L-moment Gumbel fit per pixel."""
    x = np.sort(amax.values.astype("float64"), axis=0)
    n = x.shape[0]
    if n < 10:
        raise ValueError(f"Need at least 10 annual maxima, got {n}")
    w = (np.arange(n) / (n - 1))[:, None, None]
    b0, b1 = x.mean(0), (w * x).sum(0) / n
    l1, l2 = b0, 2 * b1 - b0
    alpha = l2 / np.log(2)
    xi = l1 - EULER * alpha
    return {int(rp): xi - alpha * np.log(-np.log(1 - 1.0 / rp)) for rp in rps}


def grid_alerts(fc, thr, mean_q, rps, rules, min_mean_q, inside=None, outside="drop"):
    """Alert level per pixel and lead day. Returns Dataset with max level, lead day of first alert, max P(>rp)."""
    river = mean_q.values >= min_mean_q
    n_river_all = int(river.sum())
    ins = np.ones_like(river, dtype=bool) if inside is None else np.asarray(inside, dtype=bool)
    if outside == "drop":
        river = river & ins
    arr = fc.values  # member, time, lat, lon
    t0 = pd.Timestamp(fc["time"].values[0])
    probs = {rp: (arr > thr[rp][None, None]).mean(0) for rp in rps}  # time, lat, lon
    level = np.zeros(probs[rps[0]].shape, dtype="int8")
    for r in sorted(rules, key=lambda r: r["level"]):  # ascending so the highest match wins
        hit = np.zeros_like(level, dtype=bool)
        for c in r["any"]:
            hit |= probs[c["rp"]] >= c["p"]
        level = np.where(hit, np.int8(r["level"]), level)
    level = np.where(river[None], level, 0).astype("int8")
    any_alert = level >= 1
    first = np.where(any_alert.any(0), any_alert.argmax(0) + 1, -1)
    coords = {"latitude": fc["latitude"].values, "longitude": fc["longitude"].values}
    return xr.Dataset({
        "max_alert_level": (("latitude", "longitude"), level.max(0)),
        "first_alert_lead_day": (("latitude", "longitude"), first.astype("int16")),
        "max_p_gt_2y": (("latitude", "longitude"), np.where(river, probs[2].max(0) if 2 in probs else 0, np.nan)),
        "max_p_gt_5y": (("latitude", "longitude"), np.where(river, probs[5].max(0) if 5 in probs else 0, np.nan)),
        "river_mask": (("latitude", "longitude"), river.astype("int8")),
        "inside_kenya": (("latitude", "longitude"), ins.astype("int8")),
    }, coords=coords, attrs={"init_date": str(t0.date()), "river_pixels_before_mask": n_river_all})


def alert_class(level, p2=0.0):
    """Raster class, ordered so a greyscale display also reads low to high: 0 none, 1 no alert but a few members above the
    2-year flood, 2 Watch, 3 Warning, 4 Severe."""
    level = int(level)
    if level == 0:
        return 1 if (p2 and p2 > 0) else 0
    return level + 1


CLASS_COLOURS = {0: ALERT_COLOURS[0], 1: SOME_SIGNAL, 2: ALERT_COLOURS[1], 3: ALERT_COLOURS[2], 4: ALERT_COLOURS[3]}


def pixel_style(level, p2=0.0):
    c = alert_colour(level, p2)
    return {"marker-color": c, "marker-size": "small", "fill": c, "fill-opacity": 0.85, "stroke": c, "stroke-opacity": 0.0, "stroke-width": 0}


def _half_step(vals):
    v = np.asarray(vals, float)
    return abs(float(v[1] - v[0])) / 2 if len(v) > 1 else 0.025


def grid_geojson(ds, mean_q, thr, min_level):
    """River pixels as square polygons coloured by alert level. min_level 0 exports every river pixel
    (green where no flood is forecast)."""
    feats = []
    lv = ds["max_alert_level"].values
    river = ds["river_mask"].values == 1
    p2 = ds["max_p_gt_2y"].values if "max_p_gt_2y" in ds else np.zeros_like(lv, dtype=float)
    hy, hx = _half_step(ds["latitude"].values), _half_step(ds["longitude"].values)
    for i, j in zip(*np.where(river & (lv >= min_level))):
        lat, lon = float(ds["latitude"].values[i]), float(ds["longitude"].values[j])
        p = float(p2[i, j]) if np.isfinite(p2[i, j]) else 0.0
        ring = [[round(x, 3), round(y, 3)] for x, y in ((lon - hx, lat - hy), (lon + hx, lat - hy), (lon + hx, lat + hy), (lon - hx, lat + hy), (lon - hx, lat - hy))]
        feats.append({"type": "Feature", "geometry": {"type": "Polygon", "coordinates": [ring]}, "properties": {
            "max_alert_level": int(lv[i, j]), "first_alert_lead_day": int(ds["first_alert_lead_day"].values[i, j]),
            "max_p_gt_2y": round(p, 2), "inside_kenya": int(ds["inside_kenya"].values[i, j]),
            "mean_q_m3s": round(float(mean_q.values[i, j]), 1), "thr_2y_m3s": round(float(thr[2][i, j]), 1),
            **pixel_style(lv[i, j], p)}})
    return {"type": "FeatureCollection", "features": feats}


def write_alert_geotiff(ds, path):
    """Alert classes as a paletted GeoTIFF (EPSG:4326). Needs rasterio; returns None if it is not installed."""
    import importlib.util
    import logging
    import os
    spec = importlib.util.find_spec("rasterio")
    if spec is None:
        return None
    # PostgreSQL/PostGIS installs set PROJ_LIB/PROJ_DATA to their own, older proj.db, which breaks EPSG lookups.
    # Use the PROJ data that ships with rasterio instead.
    bundled = Path(list(spec.submodule_search_locations)[0]) / "proj_data"
    if bundled.is_dir():
        os.environ["PROJ_DATA"] = os.environ["PROJ_LIB"] = str(bundled)
    try:
        return _write_alert_geotiff(ds, path)
    except Exception as e:  # noqa: BLE001  # the raster is an extra product: never stop the daily run for it
        logging.getLogger("glofas.process").warning("GeoTIFF not written: %s", str(e).splitlines()[0][:200])
        return None


def _class_raster(ds):
    """Class codes (255 = not river), north-up, with the affine transform."""
    from rasterio.transform import from_origin
    lat, lon = ds["latitude"].values, ds["longitude"].values
    lv = ds["max_alert_level"].values
    p2 = ds["max_p_gt_2y"].values if "max_p_gt_2y" in ds else np.zeros(lv.shape)
    river = ds["river_mask"].values == 1
    cls = np.full(lv.shape, 255, dtype="uint8")
    cls[river] = np.vectorize(lambda a, b: alert_class(a, b if np.isfinite(b) else 0.0))(lv[river], p2[river])
    if lat[0] < lat[-1]:  # rasters are written north-up
        cls, lat = cls[::-1], lat[::-1]
    hy, hx = _half_step(lat), _half_step(lon)
    return cls, from_origin(float(lon.min()) - hx, float(lat.max()) + hy, 2 * hx, 2 * hy)


def _write_alert_geotiff(ds, path):
    import rasterio
    cls, tr = _class_raster(ds)
    with rasterio.open(path, "w", driver="GTiff", height=cls.shape[0], width=cls.shape[1], count=1, dtype="uint8",
                       crs="EPSG:4326", transform=tr, nodata=255, compress="deflate") as dst:
        dst.write(cls, 1)
        dst.write_colormap(1, {k: tuple(int(c[i:i + 2], 16) for i in (1, 3, 5)) + (255,) for k, c in CLASS_COLOURS.items()})
        dst.update_tags(1, classes="0 none; 1 no alert, a few members above the 2-year flood; 2 Watch; 3 Warning; 4 Severe; 255 not river / outside Kenya",
                        init_date=str(ds.attrs.get("init_date", "")))
    return path


def basin_overview(summary):
    g = summary.groupby("basin").agg(points=("point_id", "count"), max_alert_level=("max_alert_level", "max"),
                                    earliest_watch_lead_day=("first_watch_lead_day", lambda s: int(s[s >= 0].min()) if (s >= 0).any() else -1)).reset_index()
    return g


def qa_report(fc, points, df, init_date):
    n = int(fc.sizes["member"])
    issues = []
    if n < 40:
        issues.append(f"Only {n} ensemble members")
    if df.empty:
        issues.append("No forecast rows produced")
    for p in points:
        if p["snap_km"] > 11:
            issues.append(f"{p['id']}: snapped {p['snap_km']} km from nominal location")
        if p.get("verify"):
            issues.append(f"{p['id']}: nominal coordinates not verified")
    return {"init_date": init_date.isoformat(), "n_members": n, "n_rows": int(len(df)),
            "max_lead_day": int(df.lead_day.max()) if len(df) else None, "issues": issues}


def write_outputs(out_dir, df, summary, thresholds, qa, grid_ds=None, grid_gj=None):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    files = {
        "glofas_kenya_forecast_long.csv": out / "glofas_kenya_forecast_long.csv",
        "glofas_kenya_alert_summary.csv": out / "glofas_kenya_alert_summary.csv",
        "glofas_kenya_points.geojson": out / "glofas_kenya_points.geojson",
        "glofas_kenya_thresholds.csv": out / "glofas_kenya_thresholds.csv",
        "glofas_kenya_qa.json": out / "glofas_kenya_qa.json",
    }
    df.round(3).to_csv(files["glofas_kenya_forecast_long.csv"], index=False)
    summary.round(3).to_csv(files["glofas_kenya_alert_summary.csv"], index=False)
    files["glofas_kenya_points.geojson"].write_text(json.dumps(to_geojson(summary.round(3)), indent=1))
    thr = pd.DataFrame([{"point_id": k, **{f"q_{rp}y_m3s": round(v, 2) for rp, v in t.items()}} for k, t in thresholds.items()])
    ident = [c for c in ("point_id", "point_name", "basin", "lat", "lon") if c in summary.columns]
    thr = summary[ident].drop_duplicates("point_id").merge(thr, on="point_id", how="right") if len(ident) > 1 else thr
    thr.to_csv(files["glofas_kenya_thresholds.csv"], index=False)
    files["glofas_kenya_qa.json"].write_text(json.dumps(qa, indent=1))
    basin_overview(summary).to_csv(out / "glofas_kenya_basin_overview.csv", index=False)
    files["glofas_kenya_basin_overview.csv"] = out / "glofas_kenya_basin_overview.csv"
    if grid_gj is not None:
        files["glofas_kenya_river_alerts.geojson"] = out / "glofas_kenya_river_alerts.geojson"
        files["glofas_kenya_river_alerts.geojson"].write_text(json.dumps(grid_gj, separators=(",", ":")))
    if grid_ds is not None:
        files["glofas_kenya_alert_grid.nc"] = out / "glofas_kenya_alert_grid.nc"
        grid_ds.to_netcdf(files["glofas_kenya_alert_grid.nc"])
        tif = write_alert_geotiff(grid_ds, out / "glofas_kenya_alert_level.tif")
        if tif:
            files["glofas_kenya_alert_level.tif"] = tif
    return files

