# Analytics Setup Index

This folder contains Athena + QuickSight assets for the DynamoDB prediction table.

## Files

- `athena/README.md`: federated Athena connector + workgroup + setup
- `athena/sql/01_create_views.sql`: core analytics views
- `athena/sql/02_dashboard_queries.sql`: dashboard query pack
- `quicksight/DASHBOARD_BLUEPRINT.md`: dashboard layout and calculated fields

## Recommended Setup Order

1. Configure Athena DynamoDB connector
2. Run `athena/sql/01_create_views.sql`
3. Validate row counts and timestamps
4. Create QuickSight dataset from `fog_analytics.vw_predictions`
5. Build visuals using `quicksight/DASHBOARD_BLUEPRINT.md`
