# receipt-box

S3を公開せずに、期限付きのURL（署名付きURL）でファイルのアップロードだけを受け付ける仕組みです。AWSの権限設計を学ぶために作成しています。

## 構成

```mermaid
sequenceDiagram
    participant U as 利用者
    participant L as Lambda
    participant S as S3（非公開）
    U->>L: URLの発行を依頼
    L-->>U: 署名付きURL（5分間有効）
    U->>S: URLを使ってファイルを直接アップロード
    S-->>U: 200 OK / 条件に合わなければ 403
```

現在は、Lambdaのコンソールからテスト実行してURLを発行します。外部から呼び出すAPIはまだありません。

| ファイル | 内容 |
|---|---|
| `lambda_function.py` | 署名付きURLを発行するLambda関数 |
| `iam-policy.json` | Lambdaの実行ロールに付けるポリシー |

## セキュリティ上の工夫

- **S3は非公開**：パブリックアクセスをすべてブロックしている
- **最小権限**：S3に対して許可する操作は、`uploads/`への`s3:PutObject`だけ。閲覧、一覧表示、削除は許可していない
- **期限付き**：URLは5分で使えなくなる
- **種類の制限**：発行時に指定した`Content-Type`と異なるリクエストは拒否される（ファイルの中身までは検査しない）
- **アクセスキーを使わない**：権限はIAMロールで渡し、コードには認証情報を書かない

## セットアップ

1. S3バケットを作る（パブリックアクセスはすべてブロック）
2. `iam-policy.json`の`YOUR_BUCKET_NAME`を書き換え、IAMポリシーを作る
3. Lambda用のIAMロールを作り、2のポリシーと`AWSLambdaBasicExecutionRole`を付ける
4. 3のロールを指定して、Lambda関数（Python 3.15）を作り、`lambda_function.py`をデプロイする
5. 環境変数`BUCKET_NAME`にバケット名を設定する

## 使い方

Lambdaをテスト実行し、返ってきたURLを使ってアップロードします（PowerShellの例）。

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

## 今後の予定

- API Gatewayと認証を追加する
- アップロードをきっかけに、受付履歴をDynamoDBへ記録する
