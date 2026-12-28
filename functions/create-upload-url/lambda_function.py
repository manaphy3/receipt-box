import json
import os
import uuid

import boto3
from botocore.config import Config

REGION = os.environ["AWS_REGION"]
s3 = boto3.client(
    "s3",
    region_name=REGION,
    endpoint_url=f"https://s3.{REGION}.amazonaws.com",
    config=Config(signature_version="s3v4", s3={"addressing_style": "virtual"}),
)


def lambda_handler(event, context):
    key = f"uploads/{uuid.uuid4()}.txt"
    url = s3.generate_presigned_url(
        "put_object",
        Params={
            "Bucket": os.environ["BUCKET_NAME"],
            "Key": key,
            "ContentType": "text/plain",
        },
        ExpiresIn=300,
    )
    return {"statusCode": 200, "body": json.dumps({"key": key, "url": url})}
