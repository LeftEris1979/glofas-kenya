"""Download the GloFAS historical reanalysis in a few multi-year requests instead of one request per year.

Requests are submitted without waiting, so they queue on EWDS in parallel and survive a closed window or a
dropped connection. Job IDs are saved in data/hist/jobs.json.

  python src/hist_batch.py submit    submit chunk requests (safe to repeat; existing jobs are not resubmitted)
  python src/hist_batch.py status    show the state of each job
  python src/hist_batch.py collect   download finished jobs and split them into data/hist/hist_<year>.nc
  python src/hist_batch.py run       sequential mode: keep a few requests in flight, collect each as it finishes,
                                     submit the next, until every year is present (leave the window open)

run_daily.py then finds the yearly files and skips the download.
"""
import argparse
import json
import sys
import time
import zipfile
from pathlib import Path

import xarray as xr

sys.path.insert(0, str(Path(__file__).parent))
import fetch as F  # noqa: E402
import process as P  # noqa: E402

DATASET = "cems-glofas-historical"
BAD = ("failed", "rejected", "dismissed")


def chunk_years(y0, y1, n):
    ys = list(range(y0, y1 + 1))
    return [ys[i:i + n] for i in range(0, len(ys), n)]


def build_request(cfg, years):
    h = cfg["hist"]
    return {
        "system_version": [h["system_version"]],
        "hydrological_model": ["lisflood"],
        "product_type": [h["product_type"]],
        "variable": [h.get("variable", F.VAR)],
        "timespan": [h.get("timespan", "time_mean")],
        "year": [str(y) for y in years],
        "month": [f"{m:02d}" for m in range(1, 13)],
        "day": [f"{d:02d}" for d in range(1, 32)],
        "data_format": "netcdf",
        "download_format": "unarchived",
        "area": cfg["bbox_nwse"],
    }


def _hist_dir(cfg):
    d = Path(cfg["data_dir"]) / "hist"
    d.mkdir(parents=True, exist_ok=True)
    return d


def _load(cfg):
    p = _hist_dir(cfg) / "jobs.json"
    return json.loads(p.read_text()) if p.exists() else {}


def _save(cfg, jobs):
    (_hist_dir(cfg) / "jobs.json").write_text(json.dumps(jobs, indent=1))


def _missing(cfg, years):
    return [y for y in years if not (_hist_dir(cfg) / f"hist_{y}.nc").exists()]


def _state(client, request_id):
    r = client.get_remote(request_id)
    r.update()
    return r, r.status


def _is_cost_error(e):
    m = str(e).lower()
    return "cost limits exceeded" in m or "too large" in m


def _submit_range(cfg, client, jobs, ys):
    """Submit years ys as one request; if the service says it is too large, halve it and try each half."""
    key = f"{ys[0]}-{ys[-1]}"
    if not _missing(cfg, ys):
        print(f"{key}: yearly files already present, skipping")
        return
    if key in jobs and not jobs[key].get("collected"):
        _, st = _state(client, jobs[key]["request_id"])
        if st not in BAD:
            print(f"{key}: job {jobs[key]['request_id']} is {st}, not resubmitting")
            return
        print(f"{key}: previous job {st}, resubmitting")
    try:
        remote = client.submit(DATASET, build_request(cfg, ys))
    except Exception as e:  # noqa: BLE001
        if _is_cost_error(e) and len(ys) > 1:
            mid = len(ys) // 2
            print(f"{key}: too large for one request, splitting")
            _submit_range(cfg, client, jobs, ys[:mid])
            _submit_range(cfg, client, jobs, ys[mid:])
            return
        raise
    jobs[key] = {"request_id": remote.request_id, "years": [ys[0], ys[-1]], "collected": False}
    _save(cfg, jobs)
    print(f"{key}: submitted, request ID {remote.request_id}")


def submit(cfg, client):
    jobs = _load(cfg)
    y0, y1 = cfg["hist"]["years"]
    n = cfg.get("hist_batch", {}).get("years_per_chunk", 11)
    for ys in chunk_years(y0, y1, n):
        _submit_range(cfg, client, jobs, ys)
    return jobs


def status(cfg, client):
    jobs = _load(cfg)
    if not jobs:
        print("No jobs recorded. Run: python src/hist_batch.py submit")
    for key, j in jobs.items():
        _, st = _state(client, j["request_id"])
        print(f"{key}  {j['request_id']}  {st}{'  (collected)' if j.get('collected') else ''}")
    return jobs


def _split_years(cfg, files, ys):
    arrs = [P.open_discharge(f) for f in files]
    da = arrs[0] if len(arrs) == 1 else xr.concat(arrs, dim="time")
    da = da.sortby("time")
    out = _hist_dir(cfg)
    written = []
    for y in range(ys[0], ys[1] + 1):
        target = out / f"hist_{y}.nc"
        if target.exists():
            continue
        sub = da.sel(time=slice(f"{y}-01-01", f"{y}-12-31"))
        if sub.sizes["time"] == 0:
            print(f"  warning: no data for {y} in this file")
            continue
        sub.to_dataset(name="dis24").to_netcdf(target)
        written.append(y)
    return written


def collect(cfg, client):
    jobs = _load(cfg)
    for key, j in jobs.items():
        if j.get("collected"):
            continue
        remote, st = _state(client, j["request_id"])
        if st != "successful":
            print(f"{key}: {st}, not ready")
            continue
        folder = _hist_dir(cfg) / f"chunk_{key}"
        folder.mkdir(exist_ok=True)
        print(f"{key}: downloading")
        path = Path(remote.download(str(folder / "download.nc")))
        files = [path]
        if zipfile.is_zipfile(path):
            with zipfile.ZipFile(path) as z:
                z.extractall(folder)
            files = sorted(folder.glob("**/*.nc"))
        if not files:
            print(f"{key}: no NetCDF files found in download")
            continue
        written = _split_years(cfg, files, j["years"])
        j["collected"] = True
        _save(cfg, jobs)
        print(f"{key}: wrote {len(written)} yearly files")
    return jobs


def _queue_full(e):
    m = str(e).lower()
    return "maximum number" in m or "queued requests" in m


def run(cfg, client, poll=60, max_active=None, sleep=time.sleep):
    """Sequential mode for services that cap queued requests: at most max_active jobs in flight."""
    hb = cfg.get("hist_batch", {})
    max_active = max_active or hb.get("max_active", 2)
    y0, y1 = cfg["hist"]["years"]
    chunks = chunk_years(y0, y1, hb.get("years_per_chunk", 1))
    while True:
        jobs = collect(cfg, client)
        todo = [ys for ys in chunks if _missing(cfg, ys)]
        if not todo:
            print("All yearly files are present.")
            return jobs
        active, bad = 0, set()
        for key, j in jobs.items():
            if j.get("collected"):
                continue
            _, st = _state(client, j["request_id"])
            if st in BAD:
                bad.add(key)
            else:
                active += 1
        full = False
        for ys in todo:
            key = f"{ys[0]}-{ys[-1]}"
            if active >= max_active or full:
                break
            if key in jobs and not jobs[key].get("collected") and key not in bad:
                continue  # already in flight
            try:
                remote = client.submit(DATASET, build_request(cfg, ys))
            except Exception as e:  # noqa: BLE001
                if _queue_full(e):
                    print("Queue limit reached, waiting for a slot")
                    full = True
                    break
                if _is_cost_error(e):
                    raise SystemExit(f"{key}: request too large even for this chunk; lower years_per_chunk")
                raise
            jobs[key] = {"request_id": remote.request_id, "years": [ys[0], ys[-1]], "collected": False}
            _save(cfg, jobs)
            active += 1
            print(f"{key}: submitted, request ID {remote.request_id}")
        print(f"{len(todo)} chunk(s) left, {active} in flight; checking again in {poll}s")
        sleep(poll)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("action", choices=["submit", "status", "collect", "run"])
    ap.add_argument("--config", default=str(Path(__file__).resolve().parents[1] / "config.json"))
    a = ap.parse_args(argv)
    cfg = json.loads(Path(a.config).read_text())
    client = F.client(cfg).client  # underlying ecmwf-datastores client, configured from .cdsapirc / EWDS_KEY
    {"submit": submit, "status": status, "collect": collect, "run": run}[a.action](cfg, client)


if __name__ == "__main__":
    main()
