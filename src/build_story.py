"""Build a Terria init file (catalog + story) from back-test outputs of the April 2024 floods.

  python src/build_story.py                       reads out/backtest_<date>/ for the dates below, writes
                                                  out/glofas_kenya_april2024_terria.json

The file is self-contained: the GeoJSON layers are embedded, so nothing has to be hosted. Load it in the viewer with
Add data > My data > upload file (or drop the file on the map).
"""
import argparse
import json
from pathlib import Path

import pandas as pd

import process as P

DATES = ["20240405", "20240412", "20240418", "20240425", "20240501"]
COLOURS = {0: "#4caf8a", 1: "#f2c200", 2: "#f28c00", 3: "#d7191c"}
NAMES = {0: "None", 1: "Watch", 2: "Warning", 3: "Severe"}
KENYA = {"west": 33.4, "south": -5.0, "east": 42.4, "north": 5.8}
TANA = {"west": 37.0, "south": -3.2, "east": 41.0, "north": 0.6}
GID = "glofas-kenya-april-2024"

SOURCES = [
    ("OCHA, Kenya: Heavy Rains and Flooding, Flash Update 2 (19 April 2024)", "https://reliefweb.int/report/kenya/kenya-heavy-rains-and-flooding-update-flash-update-2-19-april-2024"),
    ("OCHA, Flash Update 3 (29 April 2024)", "https://reliefweb.int/report/kenya/kenya-heavy-rains-and-flooding-update-flash-update-3-29-april-2024"),
    ("OCHA, Flash Update 5 (10 May 2024)", "https://reliefweb.int/report/kenya/kenya-heavy-rains-and-flooding-update-flash-update-5-10-may-2024"),
    ("OCHA, Flash Update 6 (17 May 2024)", "https://reliefweb.int/report/kenya/kenya-heavy-rains-and-flooding-update-flash-update-6-17-may-2024"),
    ("Copernicus EMS, Flooding in Kenya - March to May 2024", "https://global-flood.emergency.copernicus.eu/news/168-flooding-in-kenya-march-to-may-2024/"),
    ("Scientific report: East Africa floods 2024 (University of Copenhagen)", "https://cope.ku.dk/news/2024/urban-planning-at-the-heart-of-increasingly-severe-east-african-flood-impacts-in-a-warming-world/Scientific_report__East_Africa_floods.pdf"),
]


def _dm(d, month="%B", year=False):
    """'25 April' / '25 Apr 2024'. Avoids %-d, which Windows does not support."""
    t = pd.Timestamp(d)
    return f"{t.day} {t.strftime(month)}" + (f" {t.year}" if year else "")


def _colour_points(gj):
    for f in gj["features"]:
        lv = int(f["properties"].get("max_alert_level", 0))
        f["properties"].update({"marker-color": P.alert_colour(lv, f["properties"].get("max_p_gt_2y", 0)), "marker-size": "large",
                                "stroke": "#222222", "alert": NAMES[lv]})
    return gj


def _colour_pixels(gj):
    for f in gj["features"]:
        lv = int(f["properties"].get("max_alert_level", 0))
        f["properties"].update({**P.pixel_style(lv, f["properties"].get("max_p_gt_2y", 0)), "alert": NAMES.get(lv, "")})
    return gj


POINT_TEMPLATE = (
    "<table class='cesium-infoBox-defaultTable'><tr><td>Alert level</td><td><b>{{alert}}</b></td></tr>"
    "<tr><td>Basin</td><td>{{basin}}</td></tr>"
    "<tr><td>First day with Watch or higher</td><td>{{first_watch_lead_day}} (-1 = none)</td></tr>"
    "<tr><td>Peak median discharge (m3/s)</td><td>{{peak_q_median}}</td></tr>"
    "<tr><td>Share of members above 2-yr flood (max)</td><td>{{max_p_gt_2y}}</td></tr>"
    "<tr><td>2 / 5 / 20-year flood (m3/s)</td><td>{{thr_2y}} / {{thr_5y}} / {{thr_20y}}</td></tr></table>")
PIXEL_TEMPLATE = (
    "<table class='cesium-infoBox-defaultTable'><tr><td>Alert level</td><td><b>{{alert}}</b></td></tr>"
    "<tr><td>First alert day</td><td>{{first_alert_lead_day}}</td></tr>"
    "<tr><td>2-year flood (m3/s)</td><td>{{thr_2y_m3s}}</td></tr></table>")


def _read(root, d):
    out = Path(root) / f"backtest_{d}"
    summ = pd.read_csv(out / "glofas_kenya_alert_summary.csv")
    pts = json.loads((out / "glofas_kenya_points.geojson").read_text())
    net_f = out / "glofas_kenya_river_alerts.geojson"
    net = json.loads(net_f.read_text()) if net_f.exists() else {"type": "FeatureCollection", "features": []}
    return summ, pts, net


def _names(summ, lv):
    return ", ".join(summ.loc[summ.max_alert_level == lv, "point_name"].tolist())


def _data_text(d, summ, net):
    day = _dm(d, "%B", True)
    lines = [f"**Forecast issued {day}.**"]
    for lv in (3, 2, 1):
        n = _names(summ, lv)
        if n:
            lines.append(f"- **{NAMES[lv]}:** {n}.")
    if summ.max_alert_level.max() == 0:
        lines.append("- No river point reached Watch level in this forecast.")
    fw = summ[summ.first_watch_lead_day >= 0]
    if len(fw):
        lines.append("- First day with a Watch or higher, counted from the issue date: " +
                     "; ".join(f"{r.point_name} day {int(r.first_watch_lead_day)}" for r in fw.itertuples()) + ".")
    n_alert = sum(1 for f in net["features"] if int(f["properties"].get("max_alert_level", 0)) >= 1)
    if n_alert:
        lines.append(f"- River-network scan: {n_alert} river pixels at Watch or higher.")
    return "\n".join(lines)


def build(root):
    items, per = [], {}
    for d in DATES:
        summ, pts, net = _read(root, d)
        day = _dm(d, "%b", True)
        pid, nid = f"{GID}-{d}-points", f"{GID}-{d}-network"
        items.append({"id": pid, "name": f"Alert levels at river points - forecast issued {day}", "type": "geojson",
                      "geoJsonData": _colour_points(pts), "featureInfoTemplate": {"name": "{{point_name}}", "template": POINT_TEMPLATE}})
        ids = [pid]
        if len(net["features"]):
            items.append({"id": nid, "name": f"River-network alerts - forecast issued {day}", "type": "geojson",
                          "geoJsonData": _colour_pixels(net), "featureInfoTemplate": {"name": "River pixel", "template": PIXEL_TEMPLATE}})
            ids.insert(0, nid)
        per[d] = (summ, net, ids)
    catalog = [{"id": GID, "name": "GloFAS Kenya - April 2024 floods (back-test)", "type": "group", "isOpen": True, "members": items}]

    def scene(i, title, text, ids, cam=KENYA):
        models = {j: {"show": True} for j in ids}
        return {"id": f"s{i}", "title": title, "text": text, "shareData": {"version": "8.0.0", "initSources": [{
            "stratum": "user", "models": models, "workbench": ids, "timeline": [], "initialCamera": cam}]}}

    legend = ("Marker colour: green None (light green: a few ensemble members above the 2-year flood), yellow Watch, orange Warning, red Severe. Click a marker for details. "
              "Alert levels are provisional and not yet calibrated against gauge observations.")
    s = []
    s.append(scene(0, "April 2024: could the forecast have seen it?",
        "Kenya's March-May 2024 long rains brought floods in most of the country. By OCHA's count, an estimated 291 people were killed and "
        "278,380 displaced between 1 March and 16 May 2024. Rivers overflowed, especially the Tana and the Mara, and the Seven Forks dams on the Tana "
        "filled and overflowed.\n\nThis story replays the GloFAS ensemble forecast, with the thresholds and alert rules of this system, "
        "for five forecast dates between 5 April and 1 May 2024. It shows what the system would have said, and where it fell short.\n\n" + legend, [], KENYA))
    context = {
        "20240418": "Context: on 17 April the authorities had warned that the Tana was likely to burst its banks after the Seven Forks dams filled, including Masinga (OCHA).",
        "20240425": "Context: on 27 April all the Seven Forks dams were at full capacity (OCHA).",
        "20240501": "Context: on 10 May all the Seven Forks dams were full and overflowing, with flooding in Garissa, Tana River and Lamu counties (OCHA).",
    }
    titles = {"20240405": "Forecast of 5 April", "20240412": "Forecast of 12 April", "20240418": "Forecast of 18 April",
              "20240425": "Forecast of 25 April", "20240501": "Forecast of 1 May"}
    for i, d in enumerate(DATES, start=1):
        summ, net, ids = per[d]
        cam = TANA if d in ("20240425", "20240501") else KENYA
        parts = [_data_text(d, summ, net)]
        if d in context:
            parts.append(context[d])
        parts.append(legend)
        s.append(scene(i, titles[d], "\n\n".join(parts), ids, cam))
    # data-driven closing scenes
    west = [p for p in ("nzoia_webuye", "nzoia_ruambwa", "yala")]
    reached = {p: max(int(per[d][0].set_index("point_id").loc[p, "max_alert_level"]) for d in DATES) for p in west if p in per[DATES[0]][0].set_index("point_id").index}
    quiet = [p for p, lv in reached.items() if lv == 0]
    miss = ("The Nzoia and Yala points " + ("never reached Watch level in any of the five forecasts" if len(quiet) == len(reached) else
            "reached alert level only at: " + ", ".join(p for p, lv in reached.items() if lv > 0)) +
            ". According to a scientific report on the 2024 East Africa floods, the Yala broke its banks in the west and backflow from Lake Victoria flooded lower Nzoia (Bunyala).")
    s.append(scene(len(DATES) + 1, "What the forecast missed",
        miss + "\n\n- The model's flood thresholds for the Nzoia may be too high compared with the flows it forecasts there. This has to be checked with gauge data.\n"
        "- Lake backflow is not a river-discharge signal.\n"
        "- The Mai Mahiu dam failure on 29 April was a local event that a river forecast cannot capture.", per[DATES[-1]][2], KENYA))
    s.append(scene(len(DATES) + 2, "What this means for early warning",
        _lead_text(root) + "\n\nThe alert rules are provisional and need calibration against Water Resources Authority gauge data, "
        "and the point positions and thresholds need field verification.\n\nModel-based information, not an official flood warning.\n\n**Sources**\n" +
        "\n".join(f"- [{t}]({u})" for t, u in SOURCES), [], KENYA))
    return {"homeCamera": KENYA, "catalog": catalog, "stories": s}


def _lead_text(root):
    """Lead-time statement for the Tana at Garissa, from the forecast files themselves."""
    rows = []
    for d in DATES:
        fl = pd.read_csv(Path(root) / f"backtest_{d}" / "glofas_kenya_forecast_long.csv")
        g = fl[fl.point_id == "4G01"]
        w = g.loc[g.alert_level >= 1, "lead_day"]
        wn = g.loc[g.alert_level >= 2, "lead_day"]
        rows.append((d, int(w.min()) if len(w) else None, int(wn.min()) if len(wn) else None,
                     int(g.loc[g.q_median.idxmax(), "lead_day"])))
    first_watch = next(((d, w) for d, w, _, _ in rows if w is not None), None)
    first_warn = next(((d, wn, pk) for d, _, wn, pk in rows if wn is not None), None)
    out = ["Tana at Garissa:"]
    fmt = lambda d: _dm(d)
    out.append(f"- First Watch in the forecast of {fmt(first_watch[0])}, at lead day {first_watch[1]}." if first_watch else "- No Watch in any of the five forecasts.")
    out.append(f"- First Warning in the forecast of {fmt(first_warn[0])}, from lead day {first_warn[1]}; forecast peak at lead day {first_warn[2]}." if first_warn else "- No Warning in any of the five forecasts.")
    return "\n".join(out)


def backtest_table(root):
    """One table: every river point at each of the five back-test issue dates (alert level, first Watch day, peak flow)."""
    rows = []
    for d in DATES:
        summ = pd.read_csv(Path(root) / f"backtest_{d}" / "glofas_kenya_alert_summary.csv")
        for r in summ.itertuples():
            rows.append({"issue_date": f"{d[:4]}-{d[4:6]}-{d[6:]}", "point_id": r.point_id, "point_name": r.point_name, "basin": r.basin,
                         "lat": getattr(r, "lat", None), "lon": getattr(r, "lon", None),
                         "max_alert_level": int(r.max_alert_level), "max_alert_name": NAMES[int(r.max_alert_level)],
                         "first_watch_lead_day": int(r.first_watch_lead_day), "peak_q_median": round(float(r.peak_q_median), 1),
                         "max_p_gt_2y": round(float(r.max_p_gt_2y), 3)})
    return pd.DataFrame(rows)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--out-root", default="out")
    ap.add_argument("--file", default="glofas_kenya_april2024_terria.json")
    ap.add_argument("--table", default="glofas_kenya_april2024_backtest.csv")
    a = ap.parse_args(argv)
    doc = build(a.out_root)
    p = Path(a.out_root) / a.file
    p.write_text(json.dumps(doc))
    print(f"wrote {p} ({p.stat().st_size / 1e3:.0f} kB), {len(doc['stories'])} scenes")
    t = Path(a.out_root) / a.table
    backtest_table(a.out_root).to_csv(t, index=False)
    print(f"wrote {t}")


if __name__ == "__main__":
    main()
