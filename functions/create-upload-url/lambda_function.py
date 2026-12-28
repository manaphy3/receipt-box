import json
import os
import uuid

import boto3
from botocore.config import Config

REGION = os.environ["AWS_REGION"]
MAX_BYTES = 1024 * 1024  # 1MB
CONTENT_TYPE = "text/plain"

s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def lambda_handler(event, context):
    # 条件に合わないアップロードは、S3が拒否する
    post = s3.generate_presigned_post(
        Bucket=os.environ["BUCKET_NAME"],
        Key=f"uploads/{uuid.uuid4()}.txt",
        Fields={"Content-Type": CONTENT_TYPE},
        Conditions=[
            {"Content-Type": CONTENT_TYPE},
            ["content-length-range", 1, MAX_BYTES],
        ],
        ExpiresIn=300,
    )
    return {
        "statusCode": 200,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(post),
    }
