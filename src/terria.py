"""Terria catalog file for the published layers: same data, with a legend, a short description and a feature popup."""
import datetime as dt
import resources as R

LEGEND_ITEMS = [
    ("#2e9e5b", "None: no flood forecast"),
    ("#a6d96a", "A few ensemble members above the 2-year flood"),
    ("#f2c200", "Watch: at least 30% of members above the 2-year flood"),
    ("#f28c00", "Warning: 30% above the 5-year flood or 60% above the 2-year flood"),
    ("#d7191c", "Severe: 30% above the 20-year flood or 60% above the 5-year flood"),
]
def _window(init_date):
    d0 = dt.date.fromisoformat(str(init_date)[:10])
    f = lambda d: f"{d.day} {d.strftime('%b %Y')}"
    return d0, f(d0), f(d0 + dt.timedelta(days=1)), f(d0 + dt.timedelta(days=15))


ABOUT = ("GloFAS ensemble river discharge forecast for Kenya (51 members, up to 15 days). Colour = highest alert level in the next 15 days. "
         "Model-based information, not an official flood warning. Alert levels are provisional. Source: Copernicus EMS / ECMWF GloFAS, processed by UNESCO ROEA.")
PIXEL_POPUP = ("<table class='cesium-infoBox-defaultTable'><tr><td>Alert level</td><td><b>{{max_alert_level}}</b> (0 none, 1 Watch, 2 Warning, 3 Severe), highest in the 15-day period</td></tr>"
               "<tr><td>First alert day</td><td>day {{first_alert_lead_day}} after issue (-1 = no alert)</td></tr>"
               "<tr><td>Share of members above 2-year flood (max)</td><td>{{max_p_gt_2y}}</td></tr>"
               "<tr><td>2-year flood (m3/s)</td><td>{{thr_2y_m3s}}</td></tr></table>")
POINT_POPUP = ("<table class='cesium-infoBox-defaultTable'><tr><td>Alert level</td><td><b>{{max_alert_name}}</b></td></tr>"
               "<tr><td>Basin</td><td>{{basin}}</td></tr>"
               "<tr><td>First day with Watch or higher</td><td>day {{first_watch_lead_day}} after issue (-1 = no alert)</td></tr>"
               "<tr><td>Peak median discharge (m3/s)</td><td>{{peak_q_median}}</td></tr>"
               "<tr><td>Share of members above 2-year flood (max)</td><td>{{max_p_gt_2y}}</td></tr>"
               "<tr><td>2 / 5 / 20-year flood (m3/s)</td><td>{{thr_2y}} / {{thr_5y}} / {{thr_20y}}</td></tr></table>")


def _item(i, name, url, popup_name, popup, init_date):
    _, a, b, c = _window(init_date)
    period = (f"<p><b>Forecast issued:</b> {a}. <b>Period covered:</b> {b} to {c} (15 days). "
              "Each colour is the highest alert level reached on any of these days, not the situation on a single day. "
              "Layer is replaced by the next daily run.</p>")
    how = ("<p><b>How to read it:</b> the 51 ensemble members are compared with the discharge of a 2-, 5- and 20-year flood at each river pixel. "
           "Alert levels: Watch = 30% of members above the 2-year flood; Warning = 30% above the 5-year or 60% above the 2-year; "
           "Severe = 30% above the 20-year or 60% above the 5-year. Rules are provisional and not yet calibrated against gauges.</p>")
    return {"id": i, "name": f"{name} - forecast of {a}", "type": "geojson", "url": url, "cacheDuration": "1h",
            "info": [{"name": "About this layer", "content": f"<p>{ABOUT}</p>{period}{how}"}],
            "legends": [{"title": f"Highest alert, {b} to {c}", "items": [{"color": c, "title": t} for c, t in LEGEND_ITEMS]}],
            "featureInfoTemplate": {"name": popup_name, "template": popup}}


def layers_doc(pkg, init_date):
    """Catalog with the pixel and point layers, pointing at the resources of the published dataset."""
    by_name = {r["name"]: r.get("url") for r in pkg.get("resources", [])}
    pix = by_name.get(R.RESOURCES["glofas_kenya_river_alerts.geojson"][0])
    pts = by_name.get(R.RESOURCES["glofas_kenya_points.geojson"][0])
    members = []
    if pix:
        members.append(_item("glofas-kenya-river-pixels", "River network alerts (pixels)", pix, "River pixel", PIXEL_POPUP, init_date))
    if pts:
        members.append(_item("glofas-kenya-river-points", "River points", pts, "{{point_name}}", POINT_POPUP, init_date))
    return {"catalog": [{"id": "glofas-kenya-forecast", "name": "GloFAS Kenya flood forecast", "type": "group", "isOpen": True, "members": members}]}
