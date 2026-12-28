import os
from urllib.parse import unquote_plus

import boto3

table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def lambda_handler(event, context):
    # 同じ通知が2回届いても、同じキーを上書きするだけなので重複しない
    for record in event["Records"]:
        obj = record["s3"]["object"]
        table.put_item(
            Item={
                "file_key": unquote_plus(obj["key"]),
                "size": obj["size"],
                "uploaded_at": record["eventTime"],
            }
        )
