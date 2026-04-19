-- Athena setup for DynamoDB table: fog-ml-predictions
-- Replace <DDB_CATALOG> with your Athena data source catalog name
-- Example: fog_dynamodb

CREATE DATABASE IF NOT EXISTS fog_analytics;

CREATE OR REPLACE VIEW fog_analytics.vw_predictions AS
SELECT
    source_id,
    try(from_iso8601_timestamp(event_ts)) AS event_time,
    date_trunc('minute', try(from_iso8601_timestamp(event_ts))) AS event_minute,
    cast(load_anomaly_score AS double) AS load_anomaly_score,
    cast(solar_anomaly_score AS double) AS solar_anomaly_score,
    cast(load_h15_avg AS double) AS load_h15_avg,
    cast(load_h30_avg AS double) AS load_h30_avg,
    cast(solar_h15_avg AS double) AS solar_h15_avg,
    cast(solar_h30_avg AS double) AS solar_h30_avg,
    CAST(load_is_anomaly AS boolean) AS load_is_anomaly,
    CAST(solar_is_anomaly AS boolean) AS solar_is_anomaly,
    CASE WHEN CAST(load_is_anomaly AS boolean) OR CAST(solar_is_anomaly AS boolean) THEN 1 ELSE 0 END AS is_anomaly,
    cast(ttl_epoch AS bigint) AS ttl_epoch,
    gsi_prediction_type,
    gsi_anomaly_flag,
    raw_payload,
    cast(json_extract_scalar(raw_payload, '$.pv_power') AS double) AS pv_power,
    cast(json_extract_scalar(raw_payload, '$.load_power') AS double) AS load_power,
    cast(json_extract_scalar(raw_payload, '$.net_power') AS double) AS net_power,
    cast(json_extract_scalar(raw_payload, '$.renewable_utilization') AS double) AS renewable_utilization,
    cast(json_extract_scalar(raw_payload, '$.grid_dependency') AS double) AS grid_dependency,
    json_extract_scalar(raw_payload, '$.source') AS prediction_source
FROM <DDB_CATALOG>."fog-ml-predictions";

CREATE OR REPLACE VIEW fog_analytics.vw_predictions_5min AS
SELECT
    source_id,
    date_trunc('minute', event_time) - INTERVAL '1' MINUTE * (minute(event_time) % 5) AS window_5m,
    avg(pv_power) AS pv_power_avg,
    avg(load_power) AS load_power_avg,
    avg(net_power) AS net_power_avg,
    avg(renewable_utilization) AS renewable_utilization_avg,
    avg(grid_dependency) AS grid_dependency_avg,
    avg(load_h15_avg) AS load_h15_avg,
    avg(solar_h15_avg) AS solar_h15_avg,
    avg(load_anomaly_score) AS load_anomaly_score_avg,
    avg(solar_anomaly_score) AS solar_anomaly_score_avg,
    sum(is_anomaly) AS anomaly_count,
    count(*) AS record_count,
    100.0 * sum(is_anomaly) / nullif(count(*), 0) AS anomaly_rate_pct
FROM fog_analytics.vw_predictions
WHERE event_time IS NOT NULL
GROUP BY 1, 2;

CREATE OR REPLACE VIEW fog_analytics.vw_kpi_latest_24h AS
SELECT
    source_id,
    count(*) AS records_24h,
    sum(is_anomaly) AS anomalies_24h,
    100.0 * sum(is_anomaly) / nullif(count(*), 0) AS anomaly_rate_pct_24h,
    avg(pv_power) AS avg_pv_power_24h,
    avg(load_power) AS avg_load_power_24h,
    avg(renewable_utilization) AS avg_renewable_utilization_24h,
    avg(grid_dependency) AS avg_grid_dependency_24h
FROM fog_analytics.vw_predictions
WHERE event_time >= current_timestamp - INTERVAL '24' HOUR
GROUP BY source_id;
