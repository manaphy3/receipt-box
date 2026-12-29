import json
import os
import uuid

import boto3
from botocore.config import Config

REGION = os.environ["AWS_REGION"]
MAX_BYTES = 1024 * 1024  # 1MB
# 受け付ける種類と、保存するときの拡張子
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png"}

s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def lambda_handler(event, context):
    content_type = (event.get("queryStringParameters") or {}).get("type")
    if content_type not in EXTENSIONS:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "UnsupportedType"}),
        }

    # API Gatewayが確認したJWTの利用者ID。画面から送られた値は使わない
    user_id = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]

    # 条件に合わないアップロードは、S3が拒否する
    post = s3.generate_presigned_post(
        Bucket=os.environ["BUCKET_NAME"],
        Key=f"uploads/{user_id}/{uuid.uuid4()}.{EXTENSIONS[content_type]}",
        Fields={"Content-Type": content_type},
        Conditions=[
            {"Content-Type": content_type},
            ["content-length-range", 1, MAX_BYTES],
        ],
        ExpiresIn=300,
    )
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(post),
    }
