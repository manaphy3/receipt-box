import json
import os

import boto3

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    # 学習用の少ない件数を想定。件数が増える場合はQueryとページ分割に変える
    items = table.scan(Limit=100)["Items"]
    items.sort(key=lambda item: item["uploaded_at"], reverse=True)
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(items, default=int),
    }
