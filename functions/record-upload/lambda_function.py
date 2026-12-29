import os
from urllib.parse import unquote, unquote_plus

import boto3

s3 = boto3.client("s3")
table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])

# 仮置き場所と、検査に通ったファイルだけを置く正式な場所
TEMP_PREFIX = "uploads/"
ACCEPTED_PREFIX = "accepted/"

# 画像ファイルの先頭に必ず入っているデータ
SIGNATURES = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
}


def check_content(bucket, key):
    # 先頭の8バイトだけを読み、申告された種類と中身が合うか確認する
    res = s3.get_object(Bucket=bucket, Key=key, Range="bytes=0-7")
    signature = SIGNATURES.get(res["ContentType"])
    matched = signature is not None and res["Body"].read().startswith(signature)
    name = unquote(res["Metadata"].get("name", ""))
    return ("OK" if matched else "NG"), res["ETag"], name


def accept(bucket, key, etag):
    # 検査のあとに差し替えられていたら（ETagが違ったら）、コピーは失敗する
    s3.copy_object(
        Bucket=bucket,
        Key=ACCEPTED_PREFIX + key.removeprefix(TEMP_PREFIX),
        CopySource={"Bucket": bucket, "Key": key},
        CopySourceIfMatch=etag,
    )


def lambda_handler(event, context):
    # 同じ通知が2回届いても、同じキーを上書きするだけなので重複しない
    for record in event["Records"]:
        bucket = record["s3"]["bucket"]["name"]
        obj = record["s3"]["object"]
        key = unquote_plus(obj["key"])
        result, etag, name = check_content(bucket, key)
        if result == "OK":
            accept(bucket, key, etag)
        table.put_item(
            Item={
                "file_key": key,
                "user_id": key.split("/")[1],  # uploads/利用者ID/ファイル名
                "display_name": name,
                "size": obj["size"],
                "uploaded_at": record["eventTime"],
                "check_result": result,
            }
        )
        # 途中で失敗してもやり直せるよう、仮置きのファイルは最後に削除する
        s3.delete_object(Bucket=bucket, Key=key)
