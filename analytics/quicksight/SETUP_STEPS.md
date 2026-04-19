# QuickSight Setup Steps (Athena Source)

## 1) Create Data Source

1. Open QuickSight in `ap-south-1`
2. Manage data -> New data set -> Athena
3. Data source name: `fog-athena`
4. Choose workgroup: `fog-analytics-wg`
5. Pick database: `fog_analytics`
6. Pick table/view: `vw_predictions`

Choose SPICE for faster dashboard performance if your refresh interval allows it.

## 2) Build Analysis

1. New analysis from dataset `vw_predictions`
2. Add filter controls:
- Date range on `event_time`
- Multi-select on `source_id`
- Toggle filter on `is_anomaly`

3. Add visuals:
- Line chart: `event_time` vs `pv_power`, `load_power` (group by `source_id`)
- Line chart: `event_time` vs `load_power`, `load_h15_avg`
- Heatmap: `hour(event_time)` by `date(event_time)` colored by anomaly rate
- KPI cards: anomaly rate, avg renewable utilization, avg grid dependency
- Table: latest anomaly events with timestamps and scores

## 3) Add Calculated Fields

Use formulas from `DASHBOARD_BLUEPRINT.md`.

## 4) Polish for Executive Readability

- Use consistent units and decimal precision
- Keep anomaly visuals in red accents only
- Put KPI cards on top row with clear titles
- Use dynamic title with active source/date filter context

## 5) Publish

- Publish dashboard name: `Fog ML Prediction Command Center`
- Share with read-only stakeholders
- Set SPICE refresh schedule (for example every 15 minutes)
