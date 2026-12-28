# receipt-box

S3を公開せずに、期限付きのURL（署名付きURL）でファイルを受け付け、受付履歴を自動で記録する仕組みです。AWSの権限設計を学ぶために作成しています。

## 構成

```mermaid
sequenceDiagram
    participant U as 利用者
    participant L as create-upload-url
    participant S as S3（非公開）
    participant R as record-upload
    participant D as DynamoDB
    U->>L: URLの発行を依頼
    L-->>U: 署名付きURL（5分間有効）
    U->>S: URLを使ってファイルを直接アップロード
    S-->>U: 200 OK / 条件に合わなければ 403
    S->>R: アップロードを通知
    R->>D: 受付履歴を記録
```

現在は、Lambdaのコンソールからテスト実行してURLを発行します。外部から呼び出すAPIはまだありません。

| ファイル | 内容 |
|---|---|
| `functions/create-upload-url/` | 署名付きURLを発行するLambda関数 |
| `functions/record-upload/` | S3からの通知を受けて、履歴を記録するLambda関数 |
| `policies/` | 各Lambdaの実行ロールに付けるポリシー |

## セキュリティ上の工夫

- **S3は非公開**：パブリックアクセスをすべてブロックしている
- **最小権限**：Lambdaごとにロールを分け、必要な操作だけを許可している（ログ出力の権限を除く）
  - `create-upload-url`：S3の`uploads/`への`s3:PutObject`だけ
  - `record-upload`：履歴テーブルへの`dynamodb:PutItem`だけ。S3のファイルは読めない
- **期限付き**：URLは5分で使えなくなる
- **種類の制限**：発行時に指定した`Content-Type`と異なるリクエストは拒否される（ファイルの中身までは検査しない）
- **アクセスキーを使わない**：権限はIAMロールで渡し、コードには認証情報を書かない

## セットアップ

1. S3バケットを作る（パブリックアクセスはすべてブロック）
2. DynamoDBのテーブル`receipt-box-uploads`を作る（パーティションキー：`file_key`、文字列）
3. `policies/`の`YOUR_BUCKET_NAME`と`YOUR_ACCOUNT_ID`を書き換え、IAMポリシーを作る
4. IAMロールをLambdaごとに作り、対応するポリシーと`AWSLambdaBasicExecutionRole`を付ける
5. ロールを指定してLambda関数（Python 3.15）を作り、コードをデプロイして環境変数を設定する

   | 関数 | ポリシー | 環境変数 |
   |---|---|---|
   | `create-upload-url` | `policies/create-upload-url.json` | `BUCKET_NAME`：バケット名 |
   | `record-upload` | `policies/record-upload.json` | `TABLE_NAME`：テーブル名 |

6. `record-upload`にS3のトリガーを追加する（すべてのオブジェクト作成イベント、プレフィックス：`uploads/`）

## 使い方

`create-upload-url`をテスト実行し、返ってきたURLを使ってアップロードします（PowerShellの例）。

```powershell
curl.exe -i -X PUT -H "Content-Type: text/plain" --upload-file test.txt "発行されたURL"
```

署名付きURLは、期限内なら誰でも使えます。他人に見せたり、リポジトリに載せたりしないでください。

## 動作確認の結果

| 試したこと | 結果 |
|---|---|
| 正しい条件でアップロード | `200 OK` |
| `Content-Type`を`image/png`に変更 | `403` SignatureDoesNotMatch |
| 発行から5分を過ぎたURLを使用 | `403` Request has expired |
| 署名のないURLで閲覧 | AccessDenied |
| アップロード後にDynamoDBを確認 | ファイル名、サイズ、受付日時が自動で記録された |

DynamoDBに記録された受付履歴（日時はUTC）

![DynamoDBに記録された受付履歴](images/dynamodb-history.png)

## 今後の予定

- API Gatewayと認証を追加する
- 受付履歴を表示する画面を作る
