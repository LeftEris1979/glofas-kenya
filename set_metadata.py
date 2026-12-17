"""Set the descriptive metadata of the published dataset (run once, or again after editing the text below).

  python set_metadata.py            show what would change
  python set_metadata.py --apply    write it to IHP-WINS (CKAN_URL and CKAN_API_TOKEN must be set)
  python set_metadata.py --apply --notes-only    change only the description
"""
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
import publish as U  # noqa: E402

DATASET = "glofas-flood-forecast-kenya"
NOTES = """## GloFAS flood forecast for Kenya

A daily, model-based early indication of river flood risk across Kenya. Every day the latest forecast from the Copernicus Global Flood Awareness System (GloFAS) is compared with the size of floods that rivers produce on average every 2, 5 and 20 years. Where the forecast says a river is likely to reach those levels within the next 15 days, the river is flagged as **Watch**, **Warning** or **Severe**.

### How to use it

**1. Check the alert summary.** *Alert summary by river point* has one line for each of the 15 key river points in Kenya's main basins: the highest alert in the next 15 days, how many days ahead it is first reached, and how strong the signal is. This is the quickest way to see where attention is needed today. If every point shows no alert, no flood level is expected to be reached in the next 15 days.

**2. Look closer at any river that raises an alert.** *Daily forecast by river point* gives the day-by-day picture: when the river is expected to rise, how high, and how much the forecasts agree. *Flood thresholds at river points* gives the flood levels each alert is measured against.

**3. See the whole river network.** *Alert map: river network (GeoTIFF raster)* shows the highest alert expected on every river stretch in the country, for use in GIS software.

**4. Understand how reliable it is.** *Back-test: April 2024 floods (alerts by issue date)* shows what this system would have forecast before the April-May 2024 floods and where it fell short. *Guide: how to read and use the alerts* explains the alert levels and a daily routine.

Every resource describes its own columns and values, so you can read the tables without further documentation.

### For advanced users

These files are for GIS users and for the IHP-WINS map viewer. They are not needed to read the forecast.

- *Alert map: river points* and *Alert map: river network (pixels)* are map layers in GeoJSON format with the same information as the tables.
- *Viewer layers with legend (Terria file)* adds the forecast dates, a legend and click-through details to those layers when you add it in the map viewer, with *Upload data* or by its web address.
- *Back-test: April 2024 floods (story map for the viewer)* is a guided story of the back-test for the map viewer.
- *Run quality report* shows whether the latest update ran correctly. Read it if a result looks unusual.

### Time frame

Each file states the day the forecast was issued. The period covered is the 15 days after that day, and each alert is the highest level reached on any of those days. The dataset holds the latest forecast only: it is replaced every day, and earlier forecasts are not kept here.

### Please note

- The alert rules are provisional and have not yet been checked against measured river levels. The April-May 2024 back-test gave alerts on the Tana and Mara rivers before the event, and none on the Nzoia, where the flood levels used appear too high.
- Flood levels come from the model, not from river gauges, and the 15 river points are placed on the nearest river in the model, so their position may differ slightly from the real gauge.
- This is model-based information and is not an official flood warning. Official warnings are issued by the competent national authorities.

### Source

Copernicus Emergency Management Service (CEMS) / ECMWF, GloFAS forecast and flood thresholds, accessed through the Early Warning Data Store. Generated using Copernicus Emergency Management Service information. Processed by the UNESCO Regional Office for Eastern Africa."""
PROVENANCE = ("Forecast: GloFAS v4 ensemble forecast (51 members, 15 days), downloaded daily from the Copernicus Early Warning Data Store. "
              "Thresholds: official GloFAS v4 flood thresholds for the 2-, 5- and 20-year return periods. "
              "Processing: probability of exceedance per river point and river pixel, provisional alert rules, snapping of points to the nearest river pixel inside Kenya.")
PURPOSE = "To give national and regional water and disaster-risk teams a daily, model-based early indication of river flood risk in Kenya, and to test GloFAS-based alerts before calibration against gauge data."
VERSION_NOTES = "Version 1.0: first operational version. Resources are replaced daily with the latest forecast; earlier forecasts are not kept in the dataset."
KENYA_BOX = [[33.9, -4.7], [41.95, -4.7], [41.95, 5.5], [33.9, 5.5], [33.9, -4.7]]


def planned(init_date=None):
    ml = lambda t: {"en": t, "es": "", "fr": ""}
    p = {
        "authors": [{"name": "Eleftherios Kaltsas", "affiliation": "UNESCO Regional Office for Eastern Africa", "email": "e.kaltsas@unesco.org", "orcid": ""}],
        "identifier": DATASET,
        "notes": NOTES,
        "notes_translated": ml(NOTES),  # the portal shows this multilingual copy of the description
        "tags": [{"name": t} for t in ["flood forecast", "early warning", "GloFAS", "river discharge", "ensemble forecast", "flood thresholds",
                                        "Copernicus", "hydrology", "Kenya", "Tana River"]],
        "frequency": "http://publications.europa.eu/resource/authority/frequency/DAILY",
        "reference_system": "http://www.opengis.net/def/crs/EPSG/0/4326",
        "provenance": ml(PROVENANCE),
        "purpose": ml(PURPOSE),
        "version": "1.0",
        "version_notes": ml(VERSION_NOTES),
        "groups": [{"name": "kenya"}],
        "spatial": json.dumps({"type": "Polygon", "coordinates": [KENYA_BOX]}),
    }
    if init_date:
        import datetime as dt
        d0 = dt.date.fromisoformat(init_date)
        p["temporal_start"] = (d0 + dt.timedelta(days=1)).isoformat()
        p["temporal_end"] = (d0 + dt.timedelta(days=15)).isoformat()
    return p


def main():
    apply = "--apply" in sys.argv
    qa = Path(__file__).parent / "out" / "glofas_kenya_qa.json"
    init = json.loads(qa.read_text()).get("init_date") if qa.exists() else None
    plan = planned(init)
    if "--notes-only" in sys.argv:  # change just the description
        plan = {"notes": NOTES, "notes_translated": {"en": NOTES, "es": "", "fr": ""}}
    ck = U.Ckan(os.environ["CKAN_URL"], os.environ["CKAN_API_TOKEN"])
    cur = ck.show(DATASET)
    for k, v in plan.items():
        same = cur.get(k) == v
        print(("same   " if same else "change ") + k)
    if not apply:
        print("\nNothing written. Run again with --apply to write the changes.")
        return
    try:
        ck.call("package_patch", json={"id": DATASET, **plan})
        print("\nAll fields written.")
    except Exception as e:  # noqa: BLE001  # one rejected field must not block the rest: retry field by field
        print("\nOne or more fields were rejected (%s). Writing field by field:" % str(e).splitlines()[0][:120])
        for k, v in plan.items():
            try:
                ck.call("package_patch", json={"id": DATASET, k: v})
                print("  ok     ", k)
            except Exception as e2:  # noqa: BLE001
                print("  REFUSED", k, "-", str(e2).splitlines()[0][:150])


if __name__ == "__main__":
    main()
