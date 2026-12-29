import json
import os

import boto3
from boto3.dynamodb.conditions import Key

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    # API Gatewayが確認したJWTの利用者ID。画面から送られた値は使わない
    user_id = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]
    # 本人の履歴だけを、新しい順に最大100件取得する
    items = table.query(
        IndexName="user-index",
        KeyConditionExpression=Key("user_id").eq(user_id),
        ScanIndexForward=False,
        Limit=100,
    )["Items"]
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(items, default=int),
    }
