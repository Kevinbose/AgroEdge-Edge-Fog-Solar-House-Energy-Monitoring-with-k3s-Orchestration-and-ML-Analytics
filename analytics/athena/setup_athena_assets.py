#!/usr/bin/env python3
"""Create Athena workgroup and execute analytics SQL for DynamoDB federated catalog."""

import argparse
import pathlib
import time

import boto3
from botocore.exceptions import ClientError


def split_sql_statements(sql_text: str):
    statements = []
    current = []
    for line in sql_text.splitlines():
        current.append(line)
        if line.strip().endswith(';'):
            stmt = "\n".join(current).strip()
            if stmt:
                statements.append(stmt)
            current = []

    trailing = "\n".join(current).strip()
    if trailing:
        statements.append(trailing)
    return statements


def ensure_workgroup(athena, workgroup, result_output):
    try:
        athena.get_work_group(WorkGroup=workgroup)
        athena.update_work_group(
            WorkGroup=workgroup,
            ConfigurationUpdates={
                "ResultConfigurationUpdates": {
                    "OutputLocation": result_output,
                    "RemoveOutputLocation": False,
                },
                "EnforceWorkGroupConfiguration": False,
                "PublishCloudWatchMetricsEnabled": True,
            },
        )
        print(f"[LOG] Updated workgroup: {workgroup}")
    except athena.exceptions.InvalidRequestException:
        athena.create_work_group(
            Name=workgroup,
            Description="Fog analytics workgroup",
            Configuration={
                "ResultConfiguration": {"OutputLocation": result_output},
                "EnforceWorkGroupConfiguration": False,
                "PublishCloudWatchMetricsEnabled": True,
            },
        )
        print(f"[LOG] Created workgroup: {workgroup}")


def run_query(athena, workgroup, sql, output):
    resp = athena.start_query_execution(
        QueryString=sql,
        WorkGroup=workgroup,
        ResultConfiguration={"OutputLocation": output},
    )
    qid = resp["QueryExecutionId"]

    while True:
        q = athena.get_query_execution(QueryExecutionId=qid)
        state = q["QueryExecution"]["Status"]["State"]
        if state in {"SUCCEEDED", "FAILED", "CANCELLED"}:
            if state != "SUCCEEDED":
                reason = q["QueryExecution"]["Status"].get("StateChangeReason", "Unknown")
                raise RuntimeError(f"Query failed ({state}): {reason}\nSQL:\n{sql}")
            return qid
        time.sleep(1)


def main():
    parser = argparse.ArgumentParser(description="Setup Athena analytics assets")
    parser.add_argument("--catalog", required=True, help="Athena DynamoDB catalog name, e.g. fog_dynamodb")
    parser.add_argument("--region", default="ap-south-1", help="AWS region")
    parser.add_argument("--workgroup", default="fog-analytics-wg", help="Athena workgroup")
    parser.add_argument("--output", required=True, help="Athena output S3 path, e.g. s3://bucket/athena/results/")
    args = parser.parse_args()

    sql_file = pathlib.Path(__file__).parent / "sql" / "01_create_views.sql"
    sql_text = sql_file.read_text(encoding="utf-8").replace("<DDB_CATALOG>", args.catalog)
    statements = split_sql_statements(sql_text)

    athena = boto3.client("athena", region_name=args.region)

    ensure_workgroup(athena, args.workgroup, args.output)

    print(f"[LOG] Executing {len(statements)} SQL statements...")
    for idx, stmt in enumerate(statements, start=1):
        qid = run_query(athena, args.workgroup, stmt, args.output)
        print(f"[LOG] Statement {idx}/{len(statements)} succeeded (QueryExecutionId={qid})")

    print("[SUCCESS] Athena analytics assets are ready.")


if __name__ == "__main__":
    try:
        main()
    except (ClientError, RuntimeError, ValueError) as exc:
        print(f"[ERROR] {exc}")
        raise SystemExit(1)
