-- Dashboard-ready Athena queries for QuickSight

-- Q1: Time-series trend (power + predictions)
SELECT
    event_minute,
    source_id,
    avg(pv_power) AS pv_power,
    avg(load_power) AS load_power,
    avg(load_h15_avg) AS predicted_load_h15,
    avg(solar_h15_avg) AS predicted_solar_h15
FROM fog_analytics.vw_predictions
WHERE event_time >= current_timestamp - INTERVAL '7' DAY
GROUP BY event_minute, source_id
ORDER BY event_minute;

-- Q2: Anomaly heatmap dataset
SELECT
    date(event_time) AS event_date,
    hour(event_time) AS event_hour,
    source_id,
    sum(is_anomaly) AS anomalies,
    count(*) AS total,
    100.0 * sum(is_anomaly) / nullif(count(*), 0) AS anomaly_rate_pct
FROM fog_analytics.vw_predictions
WHERE event_time >= current_timestamp - INTERVAL '30' DAY
GROUP BY 1, 2, 3
ORDER BY 1, 2;

-- Q3: Sensor comparison table
SELECT
    source_id,
    count(*) AS records,
    avg(load_anomaly_score) AS avg_load_anomaly_score,
    avg(solar_anomaly_score) AS avg_solar_anomaly_score,
    avg(renewable_utilization) AS avg_renewable_utilization,
    avg(grid_dependency) AS avg_grid_dependency,
    100.0 * sum(is_anomaly) / nullif(count(*), 0) AS anomaly_rate_pct
FROM fog_analytics.vw_predictions
WHERE event_time >= current_timestamp - INTERVAL '30' DAY
GROUP BY 1
ORDER BY anomaly_rate_pct DESC;

-- Q4: Forecast drift (actual vs prediction)
SELECT
    event_minute,
    source_id,
    avg(load_power) AS actual_load,
    avg(load_h15_avg) AS forecast_load_h15,
    avg(abs(load_power - load_h15_avg)) AS mae_load_h15,
    avg(pv_power) AS actual_solar,
    avg(solar_h15_avg) AS forecast_solar_h15,
    avg(abs(pv_power - solar_h15_avg)) AS mae_solar_h15
FROM fog_analytics.vw_predictions
WHERE event_time >= current_timestamp - INTERVAL '14' DAY
GROUP BY 1, 2
ORDER BY 1;

-- Q5: Latest KPI cards
SELECT *
FROM fog_analytics.vw_kpi_latest_24h
ORDER BY source_id;
