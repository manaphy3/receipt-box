import json
import os
import uuid
from urllib.parse import quote

import boto3
from botocore.config import Config

REGION = os.environ["AWS_REGION"]
MAX_BYTES = 1024 * 1024  # 1MB
MAX_NAME_LENGTH = 100
# 受け付ける種類と、保存するときの拡張子
EXTENSIONS = {"image/jpeg": "jpg", "image/png": "png"}

s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def lambda_handler(event, context):
    params = event.get("queryStringParameters") or {}
    content_type = params.get("type")
    if content_type not in EXTENSIONS:
        return {
            "statusCode": 400,
            "headers": {"Content-Type": "application/json"},
            "body": json.dumps({"error": "UnsupportedType"}),
        }

    # API Gatewayが確認したJWTの利用者ID。画面から送られた値は使わない
    user_id = event["requestContext"]["authorizer"]["jwt"]["claims"]["sub"]

    # 表示用の名前。S3のメタデータには英数字しか入れられないため、変換しておく
    name = quote(params.get("name", "").strip()[:MAX_NAME_LENGTH], safe="")

    # 条件に合わないアップロードは、S3が拒否する
    post = s3.generate_presigned_post(
        Bucket=os.environ["BUCKET_NAME"],
        Key=f"uploads/{user_id}/{uuid.uuid4()}.{EXTENSIONS[content_type]}",
        Fields={"Content-Type": content_type, "x-amz-meta-name": name},
        Conditions=[
            {"Content-Type": content_type},
            {"x-amz-meta-name": name},
            ["content-length-range", 1, MAX_BYTES],
        ],
        ExpiresIn=300,
    )
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(post),
    }
