# Beginner Step-by-Step: Athena + QuickSight Dashboard

This guide is for first-time AWS analytics users.
Follow in order. Do not skip steps.

## What You Will Build

- Athena queries over your DynamoDB table: fog-ml-predictions
- QuickSight dashboard with trends, anomalies, and forecast insights
- A polished dashboard named: Fog ML Prediction Command Center

## Before You Start

- AWS region for everything: ap-south-1
- DynamoDB table exists and has data: fog-ml-predictions
- You can run Python from this project folder

---

## Step 1: Create an S3 Bucket for Athena Query Results

Athena always needs an S3 location to store query outputs.

1. Open AWS Console -> S3
2. Click Create bucket
3. Bucket name example: fog-athena-results-<your-unique-suffix>
4. Region: ap-south-1
5. Keep defaults (or block public access ON)
6. Create bucket

You will use this path later:
- s3://YOUR-BUCKET-NAME/athena/results/

---

## Step 2: Open Athena and Create/Use a Workgroup

1. Open AWS Console -> Athena
2. Confirm region is ap-south-1
3. In Workgroups, create or use: fog-analytics-wg
4. Set Query result location to:
   - s3://YOUR-BUCKET-NAME/athena/results/

---

## Step 3: Create Athena Data Source for DynamoDB

This is the key step (federated query connector).

1. In Athena, go to Data sources
2. Click Create data source
3. Choose connector for Amazon DynamoDB
4. Deploy connector (Lambda app flow shown by Athena)
5. Give catalog a short name, for example: fog_dynamodb
6. Finish deployment and confirm catalog is visible in Athena query editor

Important:
- Save this catalog name. You need it in the next command.

---

## Step 4: Auto-Create Analytics Views (One Command)

From this project root folder, run:

```powershell
C:/Users/Kevin_BOSE_J/AppData/Local/Microsoft/WindowsApps/python3.11.exe analytics/athena/setup_athena_assets.py --catalog fog_dynamodb --region ap-south-1 --workgroup fog-analytics-wg --output s3://YOUR-BUCKET-NAME/athena/results/
```

Replace:
- fog_dynamodb with your real Athena catalog name
- YOUR-BUCKET-NAME with your S3 bucket

This command creates:
- database fog_analytics
- view fog_analytics.vw_predictions
- view fog_analytics.vw_predictions_5min
- view fog_analytics.vw_kpi_latest_24h

---

## Step 5: Validate Data in Athena

In Athena Query Editor, run these queries one by one:

```sql
SELECT count(*) AS total_rows FROM fog_analytics.vw_predictions;
```

```sql
SELECT source_id, count(*) AS cnt
FROM fog_analytics.vw_predictions
GROUP BY source_id
ORDER BY source_id;
```

```sql
SELECT min(event_time) AS min_time, max(event_time) AS max_time
FROM fog_analytics.vw_predictions;
```

If rows are returned, Athena is ready.

---

## Step 6: Enable QuickSight (First Time Only)

1. Open AWS Console -> QuickSight
2. Complete account signup if prompted
3. During setup, allow access to:
   - Athena
   - S3 (the Athena results bucket)
4. Save

---

## Step 7: Create QuickSight Dataset from Athena

1. QuickSight -> Datasets -> New dataset
2. Choose Athena
3. Data source name: fog-athena
4. Workgroup: fog-analytics-wg
5. Database: fog_analytics
6. Table/View: vw_predictions
7. Choose Import to SPICE (recommended for speed)
8. Click Visualize

---

## Step 8: Build the Dashboard (Exact Visuals)

Create these visuals in this order.

1. KPI cards
- Total records
- Anomaly rate %
- Avg renewable utilization
- Avg grid dependency

2. Time-series line chart
- X-axis: event_time
- Y-axis: pv_power and load_power
- Group/Color: source_id

3. Forecast vs actual line chart
- X-axis: event_time
- Y-axis: load_power and load_h15_avg
- Optional second chart for pv_power and solar_h15_avg

4. Anomaly heatmap
- Rows: date(event_time)
- Columns: hour(event_time)
- Color: anomaly rate

5. Source comparison bar chart
- Dimension: source_id
- Measure: anomaly rate %

6. Details table (latest anomalies)
- event_time, source_id, load_anomaly_score, solar_anomaly_score, load_is_anomaly, solar_is_anomaly

---

## Step 9: Add Filters and Controls

Add controls at top:

1. Date range filter on event_time (default last 7 days)
2. Multi-select filter on source_id
3. Toggle filter for anomaly-only rows (is_anomaly = 1)

---

## Step 10: Make It Stunning and Executive-Friendly

Use this style:

- Solar line color: #F4B400
- Load line color: #1A73E8
- Anomaly highlight: #D93025
- Background: #F8FAFC
- Keep top row for KPI cards only
- Use clear titles and units (W, %, score)
- Add subtitle with active date range

---

## Step 11: Publish and Share

1. Click Share -> Publish dashboard
2. Name: Fog ML Prediction Command Center
3. Share with your team (read-only viewers)
4. Set SPICE refresh schedule (for example every 15 minutes)

---

## If Something Fails (Fast Fixes)

1. Error: Access denied to S3
- Ensure Athena workgroup result location is in your bucket
- Ensure your IAM user/role has S3 read/write for that bucket

2. Error: Catalog not found
- Recheck Athena data source catalog name
- Re-run setup command with exact catalog name

3. Error: QuickSight cannot see Athena data
- In QuickSight security permissions, enable Athena and your S3 bucket

4. Dashboard looks empty
- Remove strict filters
- Expand date range to All time
- Run row count query in Athena again

---

## Project Files You Can Use

- [analytics/README.md](analytics/README.md)
- [analytics/athena/README.md](analytics/athena/README.md)
- [analytics/athena/sql/01_create_views.sql](analytics/athena/sql/01_create_views.sql)
- [analytics/athena/sql/02_dashboard_queries.sql](analytics/athena/sql/02_dashboard_queries.sql)
- [analytics/athena/setup_athena_assets.py](analytics/athena/setup_athena_assets.py)
- [analytics/quicksight/SETUP_STEPS.md](analytics/quicksight/SETUP_STEPS.md)
- [analytics/quicksight/DASHBOARD_BLUEPRINT.md](analytics/quicksight/DASHBOARD_BLUEPRINT.md)
