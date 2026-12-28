# receipt-box

S3を公開せずに、期限付きのURL（署名付きURL）でファイルを受け付け、受付履歴を自動で記録するファイル受付システムです。AWSの権限設計を学ぶために作成しています。

![アップロード後の画面](images/uploaded.png)

## 構成

```mermaid
sequenceDiagram
    participant U as 画面
    participant C as Cognito
    participant A as API Gateway
    participant L as Lambda
    participant S as S3（非公開）
    participant D as DynamoDB
    U->>C: ログイン
    C-->>U: JWT（通行証）
    U->>A: POST /upload-url（JWT付き）
    A->>L: JWTを確認してcreate-upload-urlを呼ぶ
    L-->>U: 署名付きURL（5分間有効）
    U->>S: ファイルを直接アップロード
    S->>L: record-uploadに通知
    L->>D: 受付履歴を記録
    U->>A: GET /uploads（JWT付き）
    A->>L: JWTを確認してlist-uploadsを呼ぶ
    L->>D: 履歴を取得
    L-->>U: 受付履歴
```

| ファイル | 内容 |
|---|---|
| `functions/create-upload-url/` | 署名付きURLを発行するLambda関数 |
| `functions/record-upload/` | S3からの通知を受けて、履歴を記録するLambda関数 |
| `functions/list-uploads/` | 受付履歴を返すLambda関数 |
| `policies/` | 各Lambdaの実行ロールに付けるポリシーと、S3のCORS設定 |
| `web/` | ログイン、アップロード、履歴表示の画面 |

## セキュリティ上の工夫

- **S3は非公開**：パブリックアクセスをすべてブロックしている
- **ログイン必須**：APIはCognitoが発行したJWTを確認し、なければ拒否する。利用者の自己登録はオフにしている
- **最小権限**：Lambdaごとにロールを分け、必要な操作だけを許可している（ログ出力の権限を除く）
  - `create-upload-url`：S3の`uploads/`への`s3:PutObject`だけ
  - `record-upload`：履歴テーブルへの`dynamodb:PutItem`だけ。S3のファイルは読めない
  - `list-uploads`：履歴テーブルの`dynamodb:Scan`だけ
- **呼び出し元の制限**：CORSで、ブラウザからの呼び出しを`http://localhost:8000`の画面だけに許可している
- **期限付き**：URLは5分で使えなくなる
- **種類の制限**：発行時に指定した`Content-Type`と異なるリクエストは拒否される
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
   | `list-uploads` | `policies/list-uploads.json` | `TABLE_NAME`：テーブル名 |

6. `record-upload`にS3のトリガーを追加する（すべてのオブジェクト作成イベント、プレフィックス：`uploads/`）
7. Cognitoのユーザープールを作る（SPA、ユーザー名でサインイン、自己登録はオフ）。アプリケーションクライアントで`ALLOW_USER_PASSWORD_AUTH`を有効にし、ユーザーを作る
8. API GatewayでHTTP APIを作り、両方のルートにJWTオーソライザーを付ける（発行者：ユーザープールのURL、対象者：クライアントID）

   | メソッド | パス | Lambda |
   |---|---|---|
   | POST | `/upload-url` | `create-upload-url` |
   | GET | `/uploads` | `list-uploads` |

9. CORSを設定する
   - S3：`policies/s3-cors.json`
   - API Gateway：オリジン`http://localhost:8000`、ヘッダー`authorization`、メソッド`GET`と`POST`

## 使い方

1. `web/config.example.js`を`web/config.js`という名前でコピーし、クライアントIDとAPIのURLを書き換える
2. `web`フォルダで次を実行し、http://localhost:8000 を開く

   ```powershell
   python -m http.server 8000 --bind 127.0.0.1
   ```

3. ログインし、`.txt`ファイルを選んでアップロードする

![ログイン画面](images/login.png)

## 動作確認の結果

| 試したこと | 結果 |
|---|---|
| 正しい条件でアップロード | `200 OK` |
| `Content-Type`を`image/png`に変更 | `403` SignatureDoesNotMatch |
| 発行から5分を過ぎたURLを使用 | `403` Request has expired |
| 署名のないURLで閲覧 | AccessDenied |
| アップロード後にDynamoDBを確認 | ファイル名、サイズ、受付日時が自動で記録された |
| ログインせずにAPIを呼び出す（2ルートとも） | `401` |
| ログインして画面からアップロード | 受付完了と表示され、履歴に追加された |

DynamoDBに記録された受付履歴（日時はUTC）

![DynamoDBに記録された受付履歴](images/dynamodb-history.png)

両方のルートに付けたJWT認証

![ルートに付けたJWT認証](images/api-gateway-auth.png)

## 制限事項

学習用のため、次の対策はまだ入れていません。

- ファイルサイズに上限がない
- 確認しているのは送信時の`Content-Type`だけで、ファイルの中身は検査していない
- 受付履歴は、ログインした人全員が同じものを見られる

## 今後の予定

- ファイルサイズの上限を設ける
- ファイルの中身を検査する（形式の確認、ウイルススキャン）
- 領収書をアップロードすると、日付や金額を自動で読み取って登録する
