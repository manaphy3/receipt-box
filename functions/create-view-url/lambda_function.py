import json
import os
import re

import boto3
from botocore.config import Config

REGION = os.environ["AWS_REGION"]
# create-upload-urlが付ける名前（UUID + 拡張子）だけを受け付ける
FILE_NAME = re.compile(r"[0-9a-f-]{36}\.(jpg|png)")

s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def respond(status, body):
    return {
        "statusCode": status,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    name = (event.get("queryStringParameters") or {}).get("name", "")
    if not FILE_NAME.fullmatch(name):
        return respond(400, {"error": "InvalidName"})

    # 保存先をJWTの利用者IDから組み立てるので、他人のファイルのURLは作れない
    user_id = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]
    url = s3.generate_presigned_url(
        "get_object",
        Params={"Bucket": os.environ["BUCKET_NAME"], "Key": f"accepted/{user_id}/{name}"},
        ExpiresIn=60,
    )
    return respond(200, {"url": url})
