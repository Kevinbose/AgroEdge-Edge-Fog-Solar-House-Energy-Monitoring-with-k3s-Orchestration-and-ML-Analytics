# QuickSight Dashboard Blueprint (Fog Predictions)

## Dashboard Theme (stunning but clear)

- Style: clean industrial energy-monitoring look
- Palette:
  - Solar: `#F4B400`
  - Load: `#1A73E8`
  - Net/Grid: `#0F9D58`
  - Anomaly accent: `#D93025`
  - Background: `#F8FAFC`
- Typography: Source Sans Pro (or similar), bold KPI cards, compact chart labels

## Dataset

Source: Athena

- Primary view: `fog_analytics.vw_predictions`
- Optional fast aggregates: `fog_analytics.vw_predictions_5min`, `fog_analytics.vw_kpi_latest_24h`

## Recommended Calculated Fields

Create these in QuickSight if needed:

1. `anomaly_rate_pct`
```
100 * sum(is_anomaly) / count(is_anomaly)
```

2. `forecast_error_load`
```
abs(load_power - load_h15_avg)
```

3. `forecast_error_solar`
```
abs(pv_power - solar_h15_avg)
```

4. `renewable_minus_grid`
```
renewable_utilization - grid_dependency
```

## Layout (single-page executive view)

Row 1: KPI Cards
- Total records (last 24h)
- Anomaly rate % (last 24h)
- Avg renewable utilization (last 24h)
- Avg grid dependency (last 24h)

Row 2: Primary Trends
- Line chart: `event_time` vs `pv_power`, `load_power`, split by `source_id`
- Dual-axis line: `actual_load` vs `forecast_load_h15`

Row 3: Risk + Quality
- Heatmap: hour of day vs day, color = anomaly rate
- Bar chart: anomaly rate by `source_id`
- Box plot: `forecast_error_load` by `source_id`

Row 4: Operational Diagnostics
- Area chart: `renewable_utilization` and `grid_dependency` over time
- Table: latest anomalies with `event_time`, `source_id`, scores, flags

## Interactivity

Controls:
- Date range picker (default last 7 days)
- Multi-select source filter (`esp32-1`, `esp32-2`)
- Toggle filter for anomaly-only rows (`is_anomaly = 1`)

Actions:
- Click anomaly bar -> cross-filter trend + details table
- Click source_id legend -> lock dashboard to selected sensor

## Polish Checklist

- Use consistent units in axis labels (W, %, score)
- Show trendlines on anomaly and forecast-error visuals
- Add dynamic titles: `concat('Energy Trend - ', ${source_id})`
- Add threshold reference lines:
  - anomaly rate at 5%
  - forecast error benchmark from last 30 days average

## Publishing

- Publish as `Fog ML Prediction Command Center`
- Enable auto-refresh (SPICE schedule or direct query cadence)
- Share with least-privilege IAM group for stakeholders
