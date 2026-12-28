# receipt-box

S3を公開せずにファイルを受け付け、受付履歴を自動で記録するファイル受付システムです。
AWSの権限設計を学ぶために作成しました。学習の過程は[1日目の学習ノート](docs/学習ノート_1日目.md)にまとめています。

![アップロード後の画面](images/uploaded.png)

## 構成

```mermaid
flowchart LR
    U[画面] -->|① ログイン| C[Cognito]
    U -->|② JWT付きで依頼| A[API Gateway]
    A --> L1[Lambda<br>create-upload-url]
    A --> L3[Lambda<br>list-uploads]
    U -->|③ 署名付きで直接送信| S[S3 非公開]
    S -->|自動で起動| L2[Lambda<br>record-upload]
    L2 -->|記録| D[DynamoDB]
    L3 -->|取得| D
```

| フォルダ | 内容 |
|---|---|
| `functions/` | Lambda関数（Python 3.15） |
| `policies/` | IAMポリシー、S3のCORS設定 |
| `web/` | 画面（HTML / JavaScript） |

## セキュリティ上の工夫

- **最小権限**：Lambdaごとにロールを分け、ログ出力のほかは1つの操作だけを許可

  | Lambda | 許可した操作 |
  |---|---|
  | `create-upload-url` | S3の`uploads/`への`s3:PutObject` |
  | `record-upload` | 履歴テーブルへの`dynamodb:PutItem` |
  | `list-uploads` | 履歴テーブルの`dynamodb:Scan` |

- **ログイン必須**：API GatewayがJWTを確認し、なければ拒否。自己登録はオフ
- **条件付きのアップロード**：5分以内、1MB以下、`text/plain`だけをS3が受け付ける
- **認証情報を持たせない**：コードにも画面にも、AWSのアクセスキーを書かない

## 動作確認

| 試したこと | 結果 |
|---|---|
| ログインしてアップロード | 受付完了、履歴に自動で追加 |
| 1MBを超えるファイル | 拒否、履歴にも残らない（[画面](images/too-large.png)） |
| ログインせずにAPIを呼び出す | `401` |
| 署名のないURLで閲覧 | AccessDenied |
| 種類が違うファイル、期限切れのURL | `403`（※） |

※ サイズの上限を付ける前の、PUT方式で確認した結果です。

<details>
<summary>セットアップ手順</summary>

1. S3バケット（パブリックアクセスはすべてブロック）と、DynamoDBのテーブル`receipt-box-uploads`（パーティションキー：`file_key`、文字列）を作る
2. `policies/`の`YOUR_BUCKET_NAME`と`YOUR_ACCOUNT_ID`を書き換えてIAMポリシーを作り、Lambdaごとのロールに`AWSLambdaBasicExecutionRole`と一緒に付ける
3. Lambda関数を3つ作り、環境変数を設定する（`create-upload-url`は`BUCKET_NAME`、ほかの2つは`TABLE_NAME`）
4. `record-upload`にS3のトリガーを追加する（すべてのオブジェクト作成イベント、プレフィックス：`uploads/`）
5. Cognitoのユーザープールを作る（SPA、ユーザー名でサインイン、自己登録はオフ、`ALLOW_USER_PASSWORD_AUTH`を有効化）
6. API GatewayのHTTP APIで`POST /upload-url`（`create-upload-url`）と`GET /uploads`（`list-uploads`）を作り、両方にJWTオーソライザーを付ける
7. CORSを設定する（S3は`policies/s3-cors.json`、API Gatewayはオリジン`http://localhost:8000`、ヘッダー`authorization`、メソッド`GET`と`POST`）
8. `web/config.example.js`を`web/config.js`にコピーして値を書き換え、`web`フォルダで次を実行して http://localhost:8000 を開く

   ```powershell
   python -m http.server 8000 --bind 127.0.0.1
   ```

</details>

<details>
<summary>そのほかの画面</summary>

ログイン

![ログイン画面](images/login.png)

APIのルートに付けたJWT認証

![ルートに付けたJWT認証](images/api-gateway-auth.png)

DynamoDBに記録された履歴

![DynamoDBに記録された受付履歴](images/dynamodb-history.png)

</details>

## 制限事項と今後の予定

- ファイルの中身は検査していない → 形式の確認、ウイルススキャンを検討
- 履歴は、ログインした人全員が同じものを見られる
- 領収書をアップロードすると、日付や金額を自動で読み取る機能を追加したい
