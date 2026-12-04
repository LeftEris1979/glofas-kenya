# GloFAS flood forecast – Kenya: how to read and use the alerts

Produced by the UNESCO Regional Office for Eastern Africa (ROEA). Model-based information. It is not an official flood warning. Official warnings are issued by the competent national authorities.

## 1. What this dataset is

Every day the pipeline downloads the Copernicus GloFAS river discharge forecast (51 ensemble members, up to 15 days ahead, 0.05 degree grid) for Kenya, compares each member with the official GloFAS v4 flood thresholds for the 2-, 5- and 20-year return periods, and publishes where and when rivers are likely to exceed them.

The share of ensemble members above a threshold is the exceedance probability. For example, 0.6 for the 5-year flood means 60% of members forecast a flow above the 5-year flood level.

## 2. Alert levels

| Level | Name | Rule (any of the conditions) |
|---|---|---|
| 0 | None | none of the conditions below |
| 1 | Watch | at least 30% of members above the 2-year flood |
| 2 | Warning | at least 30% of members above the 5-year flood, or at least 60% above the 2-year flood |
| 3 | Severe | at least 30% of members above the 20-year flood, or at least 60% above the 5-year flood |

These rules are provisional. They have not yet been calibrated against gauge observations.

## 3. Files, in the order to use them

1. **Alert summary by river point** – start here. Highest level in the next 15 days, the first day with a Watch or higher, peak flow and probabilities, for 15 river points.
2. **Viewer layers with legend (Terria file)** – upload it in the map viewer (Upload data) to see the river network and river points with a colour legend, the forecast dates and click-through information.
3. **Alert map: river points** and **Alert map: river network (pixels)** – the data behind the viewer layers, for Terria or a GIS, already coloured: map layers for Terria or a GIS, already coloured: green none, light green a few ensemble members above the 2-year flood, yellow Watch, orange Warning, red Severe. The river-network layer shows every river pixel, so a green river means no flood is forecast.
4. **Daily forecast by river point** – day-by-day median, 10th/90th percentile, maximum, probabilities and level, with the point's latitude and longitude.
5. **Flood thresholds at river points** – the 2-, 5- and 20-year discharge used for each point, with latitude and longitude.
6. **Run quality report** – check it if results look unusual.

## 4. A simple daily routine

1. Open the alert summary. Look at `max_alert_level` and `first_watch_lead_day`.
2. For any point at Watch or higher, open the daily forecast for that point and see the day the level rises and how many members agree.
3. Look at the river-network map to see which other reaches are affected.
4. Compare with the Kenya Meteorological Department forecast, upstream gauge and reservoir levels, and local information before acting.
5. Check the issue date (`init_date`). Forecasts are issued daily and appear on the portal after the data reach the Early Warning Data Store, so a forecast can be one day old.

## 5. What to keep in mind

- **Lead time depends on river size.** On large rivers such as the Tana, the April 2024 back-test gave a signal about two weeks ahead and a Warning about 10 days before the forecast peak. On smaller, faster rivers such as the Mara and Sondu, the first alerts already appeared on the first forecast day.
- **Thresholds are model values.** They describe how unusual a flow is in the GloFAS model, not a level at a gauge. In the back-test, the Nzoia thresholds appeared too high and no alert was raised for the Nzoia, although flooding was reported there.
- **Dams and abstractions.** Regulated rivers such as the Turkwel and the Seven Forks cascade on the Tana may behave differently from the model.
- **River points are estimated.** They are snapped to the river pixel of the model within about 13 km of the nominal location. Check `verify_location` and `snap_km` in the summary.
- **Alert rules are provisional** and will be revised when gauge data from the Water Resources Authority are used for calibration.
- **Model version.** GloFAS moves to version 5 on 10 December 2026. Thresholds and forecasts must come from the same model version, so the pipeline will be updated at that time.

## 6. Source and citation

Copernicus Emergency Management Service (CEMS) / ECMWF, Global Flood Awareness System (GloFAS), accessed through the Early Warning Data Store. Processed by UNESCO ROEA. The product contains modified Copernicus Emergency Management Service information.
