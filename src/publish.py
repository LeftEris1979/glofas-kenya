"""Publish outputs to IHP-WINS (CKAN). Uses the Authorization header, the only form the platform accepts for writes."""
import datetime as dt
import logging
import mimetypes
import os
from pathlib import Path

import requests

log = logging.getLogger("glofas.publish")


class Ckan:
    def __init__(self, url, token, session=None):
        self.base = url.rstrip("/") + "/api/3/action/"
        self.h = {"Authorization": token}
        self.s = session or requests.Session()

    def call(self, action, json=None, data=None, files=None):
        r = self.s.post(self.base + action, json=json, data=data, files=files, headers=self.h, timeout=120)
        try:
            body = r.json()
        except ValueError:
            r.raise_for_status()
            raise
        if not body.get("success"):
            err = body.get("error", {})
            raise RuntimeError(f"{action} failed: {err}")
        return body["result"]

    def show(self, name):
        # POST, so private datasets are reachable
        try:
            return self.call("package_show", json={"id": name})
        except RuntimeError as e:
            if "Not Found" in str(e) or "not found" in str(e).lower():
                return None
            raise


def ensure_dataset(ck, meta, owner_org):
    pkg = ck.show(meta["dataset_name"])
    if pkg:
        return pkg
    body = {"name": meta["dataset_name"], "title": meta["title"], "notes": meta["notes"],
            "private": meta.get("private", True), "license_id": meta.get("license_id", "cc-by"),
            "extras": [{"key": k, "value": v} for k, v in meta.get("extras", {}).items()]}
    if owner_org:
        body["owner_org"] = owner_org
    log.info("creating dataset %s (private=%s)", body["name"], body["private"])
    return ck.call("package_create", json=body)


def upload_files(ck, pkg, files, init_date):
    """Create or update one resource per file. Titles and descriptions come from resources.py; resources made earlier
    under the plain file name are renamed in place instead of duplicated."""
    import resources as R
    existing = {r["name"]: r["id"] for r in pkg.get("resources", [])}
    now = f"{dt.datetime.now(dt.timezone.utc):%Y-%m-%d %H:%M} UTC"
    ids = {}
    for fname, path in files.items():
        title, fmt, desc = R.RESOURCES.get(fname) or R.DOCS.get(fname) or (fname, None, "")
        fmt = fmt or Path(fname).suffix.lstrip(".").upper()
        if fname in R.RESOURCES or fname not in R.DOCS:
            desc = f"{desc}\n\n*Forecast initialised {init_date}; it covers the 15 days that follow. Updated {now}.*".strip()
        else:
            desc = f"{desc}\n\n*Updated {now}.*".strip()
        form = {"name": title, "format": fmt, "description": desc}
        rid = existing.get(title) or existing.get(fname)
        with open(path, "rb") as fh:
            up = {"upload": (fname, fh, mimetypes.guess_type(fname)[0] or "application/octet-stream")}
            if rid:
                res = ck.call("resource_update", data={**form, "id": rid}, files=up)
                log.info("updated %s", title)
            else:
                res = ck.call("resource_create", data={**form, "package_id": pkg["id"]}, files=up)
                log.info("created %s", title)
        ids[fname] = (res or {}).get("id") or rid
    reorder(ck, pkg["id"])


def reorder(ck, package_id):
    """Put the resources in the order of resources.ORDER. CKAN needs the complete list of the package's resources,
    so the order is built from what is on the dataset now, not only from the files uploaded in this run."""
    import resources as R
    cur = ck.show(package_id) or {}
    res = cur.get("resources", [])
    by_name = {r["name"]: r["id"] for r in res}
    wanted = []
    for f in R.ORDER:
        title = (R.RESOURCES.get(f) or R.DOCS.get(f) or (f,))[0]
        rid = by_name.get(title) or by_name.get(f)
        if rid and rid not in wanted:
            wanted.append(rid)
    order = wanted + [r["id"] for r in res if r["id"] not in wanted]  # anything unknown goes last
    if len(order) >= 2:
        try:
            ck.call("package_resource_reorder", json={"id": package_id, "order": order})
            log.info("reordered %d resources", len(order))
        except Exception as e:  # noqa: BLE001  # ordering is cosmetic
            log.warning("could not reorder resources: %s", e)


def remove_retired(ck, pkg):
    """Delete resources that are no longer part of the dataset (matched by title or file name)."""
    import resources as R
    gone = {R.RESOURCES[f][0] for f in R.RETIRED} | set(R.RETIRED)
    for r in pkg.get("resources", []):
        if r["name"] in gone:
            ck.call("resource_delete", json={"id": r["id"]})
            log.info("removed %s", r["name"])


def publish(cfg, files, init_date, prune=False):
    url, token = os.environ.get("CKAN_URL"), os.environ.get("CKAN_API_TOKEN")
    if not url or not token:
        raise RuntimeError("Set CKAN_URL and CKAN_API_TOKEN environment variables")
    ck = Ckan(url, token)
    pkg = ensure_dataset(ck, cfg["ckan"], os.environ.get("CKAN_OWNER_ORG"))
    import resources as R
    docs = Path(cfg.get("_root", ".")) / "docs"
    out = Path(cfg.get("out_dir", "out"))
    files = {**files, **{n: (docs / n if (docs / n).exists() else out / n) for n in R.DOCS if (docs / n).exists() or (out / n).exists()}}
    if prune:  # only on request: retired resources are deleted from the dataset and no longer uploaded
        files = {n: p for n, p in files.items() if n not in R.RETIRED}
        remove_retired(ck, pkg)
        pkg = ck.show(cfg["ckan"]["dataset_name"])
    upload_files(ck, pkg, files, init_date)
    # viewer catalog with a legend, built from the resource addresses of the dataset as it now stands
    import json
    import terria
    doc = terria.layers_doc(ck.show(cfg["ckan"]["dataset_name"]), init_date)
    if doc["catalog"][0]["members"]:
        f = Path(cfg.get("out_dir", "out")) / "glofas_kenya_terria_layers.json"
        f.write_text(json.dumps(doc, indent=1))
        upload_files(ck, ck.show(cfg["ckan"]["dataset_name"]), {f.name: f}, init_date)
