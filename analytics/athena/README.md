# Athena Setup for DynamoDB Predictions

This setup uses Athena Federated Query with the DynamoDB connector to query table `fog-ml-predictions` and expose dashboard-friendly views for QuickSight.

## 1) Prerequisites

- Region: `ap-south-1`
- DynamoDB table exists: `fog-ml-predictions`
- Athena query result S3 bucket configured
- IAM permissions for Athena, Glue, Lambda, S3, and DynamoDB

## 2) Deploy Athena DynamoDB Connector

Use Athena console:

1. Open Athena in `ap-south-1`
2. Data sources -> Create data source
3. Choose `Amazon DynamoDB` connector (federated)
4. Deploy connector Lambda (from Serverless Application Repository)
5. Set a catalog name, e.g. `fog_dynamodb`
6. Confirm the catalog appears in Athena Query Editor

Notes:
- The catalog name from this step is required by SQL in `sql/01_create_views.sql`
- If your account uses a custom Lambda execution role, attach policies for DynamoDB read and CloudWatch logs

## 3) Configure Athena Workgroup

1. Create or use workgroup `fog-analytics-wg`
2. Set query result location to an S3 bucket path, e.g. `s3://<your-bucket>/athena/results/`
3. Enable encryption for query results (recommended)

## 4) Create Analytics Views

1. Open `sql/01_create_views.sql`
2. Replace `<DDB_CATALOG>` with your actual catalog (e.g. `fog_dynamodb`)
3. Run all statements in Athena

Expected views:
- `fog_analytics.vw_predictions`
- `fog_analytics.vw_predictions_5min`
- `fog_analytics.vw_kpi_latest_24h`

### Optional Automation

You can create the workgroup and run the SQL automatically:

```powershell
python analytics/athena/setup_athena_assets.py \
  --catalog fog_dynamodb \
  --region ap-south-1 \
  --workgroup fog-analytics-wg \
  --output s3://<your-bucket>/athena/results/
```

## 5) Validate Data in Athena

Run quick checks:

```sql
SELECT count(*) FROM fog_analytics.vw_predictions;
SELECT source_id, count(*) FROM fog_analytics.vw_predictions GROUP BY source_id;
SELECT min(event_time), max(event_time) FROM fog_analytics.vw_predictions;
```

## 6) Performance Tips

- Keep dashboard queries on views (`vw_predictions_5min`, `vw_kpi_latest_24h`) instead of raw table scans
- Use time filters in every QuickSight visual
- Consider nightly CTAS snapshots to Parquet in S3 for very large history:

```sql
CREATE TABLE fog_analytics.predictions_parquet
WITH (
  format = 'PARQUET',
  external_location = 's3://<your-bucket>/athena/predictions_parquet/'
) AS
SELECT *
FROM fog_analytics.vw_predictions;
```
