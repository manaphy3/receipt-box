# receipt-box

S3を公開せずに画像を受け付け、中身の検査に通ったものだけを登録するファイル受付システムです。受付履歴は自動で記録され、履歴も画像も本人だけが見られます。
AWSの権限設計を学ぶために作成しました。学習の過程は学習ノート（[1日目](docs/学習ノート_1日目.md)、[2日目](docs/学習ノート_2日目.md)）にまとめています。

![アップロード後の画面](images/main.png)

## 構成

```mermaid
flowchart LR
    U[画面] -->|① ログイン| C[Cognito]
    U -->|② JWT付きで依頼| A[API Gateway]
    A --> L1[Lambda<br>create-upload-url]
    A --> L3[Lambda<br>list-uploads]
    A --> L4[Lambda<br>create-view-url]
    U -->|③ 署名付きで直接送信| S[S3 仮置き<br>uploads/]
    S -->|自動で起動| L2[Lambda<br>record-upload<br>中身を検査]
    L2 -->|OKだけ登録| P[S3 正式な場所<br>accepted/]
    L2 -->|結果を記録| D[DynamoDB]
    L2 -.->|エラー| W[CloudWatch<br>アラーム]
    W -.->|メールで通知| N[SNS]
    L3 -->|本人の分だけ取得| D
    U -->|④ 閲覧用の署名付きURLで表示| P
```

仮置きのファイルは、検査の結果にかかわらず、検査後に削除します。検査が途中で失敗して残ったファイルも、S3のライフサイクルルールで1日後に自動で削除します。

| フォルダ | 内容 |
|---|---|
| `functions/` | Lambda関数（Python 3.15） |
| `policies/` | IAMポリシー、S3のCORS設定 |
| `web/` | 画面（HTML / JavaScript） |

## セキュリティ上の工夫

- **最小権限**：Lambdaごとにロールを分け、ログ出力のほかは必要な操作だけを許可

  | Lambda | 許可した操作 |
  |---|---|
  | `create-upload-url` | S3の`uploads/`への`s3:PutObject` |
  | `record-upload` | S3の`uploads/`の`s3:GetObject`と`s3:DeleteObject`、`accepted/`への`s3:PutObject`、履歴テーブルへの`dynamodb:PutItem` |
  | `list-uploads` | 履歴テーブルの索引への`dynamodb:Query` |
  | `create-view-url` | S3の`accepted/`の`s3:GetObject` |

- **ログイン必須**：API GatewayがJWTを確認し、なければ拒否。自己登録はオフ
- **条件付きのアップロード**：5分以内、1MB以下、指定した種類（JPEGかPNG）だけをS3が受け付ける
- **中身の検査**：種類は自己申告で偽れるため、ファイルの先頭のデータを読み、本物のJPEGかPNGか確認する
- **仮置きと登録の分離**：検査に通ったファイルだけを`accepted/`に登録する。検査後に差し替えられたファイルは登録しない
- **利用者ごとの分離**：履歴も画像の保存先も、API Gatewayが確認したJWTの利用者IDで決める。画面から送られたIDは使わない
- **閲覧は60秒だけ**：S3は非公開のまま、短い期限の署名付きURLで画像を表示する
- **保存名と表示名の分離**：利用者が付けた名前は表示にだけ使い、保存名にはランダムなUUIDを使う
- **認証情報を持たせない**：コードにも画面にも、AWSのアクセスキーを書かない

## 運用の工夫

- **エラーの通知**：`record-upload`でエラーが5分間に1回でも起きたら、CloudWatchアラームがSNSを通してメールで知らせる。通知には、影響と、次に見るログの場所を書いている
- **消し忘れの防止**：仮置きのファイルが残っても、1日後に自動で削除する

## 動作確認

| 試したこと | 結果 |
|---|---|
| ログインして画像（PNG、JPEG）をアップロード | 受付完了、`accepted/`に登録、履歴に自動で追加 |
| 履歴の名前を押す | 画像が表示される（[画面](images/view-image.png)） |
| テキストの拡張子を`.png`に変えたファイル | 検査で拒否、`accepted/`に登録されない（[画面](images/rejected.png)） |
| テキストファイル | アップロード用の署名を発行せずに拒否 |
| 別の利用者でログイン | 自分の履歴だけが表示される（[demo](images/history-demo.png)、[demo2](images/history-demo2.png)） |
| 1MBを超えるファイル | 拒否、履歴にも残らない（[画面](images/too-large.png)）（※1） |
| `record-upload`でわざとエラーを起こす | 約5分後に、通知メールが届く（[通知の一部](images/alarm-mail.png)） |
| ログインせずにAPIを呼び出す | `401` |
| 署名のないURLで閲覧 | AccessDenied |
| 申告と違う種類での送信、期限切れのURL | `403`（※2） |

※1 テキストファイルを受け付けていたときに確認した結果です。サイズの条件は変えていません。<br>
※2 サイズの上限を付ける前の、PUT方式で確認した結果です。

<details>
<summary>セットアップ手順</summary>

1. S3バケット（パブリックアクセスはすべてブロック）と、DynamoDBのテーブル`receipt-box-uploads`（パーティションキー：`file_key`、文字列）を作る。テーブルには索引`user-index`（パーティションキー：`user_id`、ソートキー：`uploaded_at`、どちらも文字列）を付ける
2. `policies/`の`YOUR_BUCKET_NAME`と`YOUR_ACCOUNT_ID`を書き換えてIAMポリシーを作り、Lambdaごとのロールに`AWSLambdaBasicExecutionRole`と一緒に付ける
3. Lambda関数を4つ作り、環境変数を設定する（`create-upload-url`と`create-view-url`は`BUCKET_NAME`、`record-upload`と`list-uploads`は`TABLE_NAME`）。`record-upload`のタイムアウトは10秒にする
4. `record-upload`にS3のトリガーを追加する（すべてのオブジェクト作成イベント、プレフィックス：`uploads/`）。プレフィックスを空にすると、`accepted/`への登録にも反応して処理が繰り返されるため、必ず設定する
5. Cognitoのユーザープールを作る（SPA、ユーザー名でサインイン、自己登録はオフ、`ALLOW_USER_PASSWORD_AUTH`を有効化）
6. API GatewayのHTTP APIで`POST /upload-url`（`create-upload-url`）、`GET /uploads`（`list-uploads`）、`GET /view-url`（`create-view-url`）を作り、すべてにJWTオーソライザーを付ける
7. CORSを設定する（S3は`policies/s3-cors.json`、API Gatewayはオリジン`http://localhost:8000`、ヘッダー`authorization`、メソッド`GET`と`POST`）
8. S3のライフサイクルルールで、`uploads/`のファイルを1日後に削除する
9. SNSのトピックにメールアドレスを登録し、`record-upload`の`Errors`（5分間の合計が1以上）を見るCloudWatchアラームの通知先にする。欠落データは「適正」として扱う
10. `web/config.example.js`を`web/config.js`にコピーして値を書き換え、`web`フォルダで次を実行して http://localhost:8000 を開く

    ```powershell
    python -m http.server 8000 --bind 127.0.0.1
    ```

</details>

<details>
<summary>そのほかの画面</summary>

受け付けた画像の表示

![受け付けた画像の表示](images/view-image.png)

ログイン

![ログイン画面](images/login.png)

APIのルートに付けたJWT認証

![ルートに付けたJWT認証](images/api-gateway-auth.png)

</details>

## 制限事項と今後の予定

- 検査で見ているのは、ファイルの先頭のデータだけ → 実際のサービスでは、ウイルススキャンなども必要
- 履歴の表示は、新しい順に100件まで
- 領収書の自動読み取りは、利用料金がかかるため見送った
