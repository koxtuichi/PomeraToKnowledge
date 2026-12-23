# 夫婦の交換日記システム 実装計画書

作成日: 2026-03-30

---

## 1. 全体方針

### 既存システムとの関係

現在の構成は「ポメラ日記 → Gmail → GAS → Cloud Functions → Firestore」というパイプラインが稼働中である。夫（こうち）の日記投稿フローは件名 `[DIARY]` 対応で既に `checkDiaryMail()` と `process-diary` CF が機能している。つまり夫側のバックエンドは完成しており、**今回の作業の本質はフロントエンドの認証修正と妻（めぐ）の入力経路（LINE）の追加**に絞られる。

### 技術選択の理由

**静的サイト（Firebase Hosting）への移行を推奨する理由:**

既存の diary-app（Next.js on Cloud Run）は NextAuth.js の OAuth 設定が未完了であり、client_secret の再取得が必要な状態である。Cloud Run の継続稼働コスト（最低課金・コールドスタート待機）と、Firebase Hosting の無料枠（月 10GB 転送、1GB ストレージ）を比較すると、個人用途では Firebase Hosting が圧倒的に有利である。

また Firestore には既に firebase SDK（v12.11.0）が `package.json` に含まれており、クライアントサイドから直接 Firestore へアクセスする構成は追加ライブラリ不要で実現できる。Firebase Auth の Google ログインは OAuth の仕組みを Firebase が内包するため、client_secret の取り扱いが不要になりセキュリティリスクも下がる。

**LINEフロー（Cloud Function）の追加理由:**

妻の入力は LINE という既存習慣を変えない方針が最も継続率が高い。LINE Messaging API の Webhook を受け取る Cloud Function を新設し、テキスト+画像を Firestore と Cloud Storage に保存するパターンは、既存の `process-diary` の構造を踏襲できる。

### 廃止対象

既存の diary-app（Cloud Run）は静的サイト移行後に廃止する。ただし移行完了まで並行稼働させ、切り替えはフロントエンド完成後に行う。

---

## 2. フェーズ分け（優先度順）

| フェーズ | 内容 | 工数目安 |
|---|---|---|
| Phase 1 | 静的サイト（Firebase Hosting）の基盤構築と認証 | 3〜4時間 |
| Phase 2 | 妻のWeb入力（テキスト+画像）の移植 | 2〜3時間 |
| Phase 3 | LINEフロー（Cloud Function `process-line`）の実装 | 4〜6時間 |
| Phase 4 | 既存 diary-app の廃止と Cloud Run 停止 | 1時間 |

---

## 3. 各フェーズの詳細

### Phase 1: 静的サイト基盤構築

#### 実装内容

新しいディレクトリ `diary-static/` をプロジェクトルート直下に作成する。

**ディレクトリ構成:**

```
diary-static/
  firebase.json          # Firebase Hosting 設定
  .firebaserc            # プロジェクト pomeradriven
  public/
    index.html           # 一覧ページ（SPA）
    write.html           # 妻の投稿ページ
    diary.html           # 詳細ページ
    style.css            # 共通スタイル（既存diary-appのCSS流用）
    app.js               # Firebase SDK 初期化・認証・Firestore読み書き
    write.js             # 投稿フォームロジック
    diary.js             # 詳細表示ロジック
    firebase-config.js   # Firebase設定値（.gitignore対象）
```

**`firebase.json` の設定方針:**

```json
{
  "hosting": {
    "public": "public",
    "rewrites": [
      { "source": "/diary/**", "destination": "/diary.html" }
    ],
    "headers": [
      {
        "source": "**",
        "headers": [{ "key": "Cache-Control", "value": "no-cache" }]
      }
    ]
  }
}
```

**`app.js` の主要関数:**

- `initFirebase()`: `firebaseConfig` オブジェクトで SDK 初期化
- `signInWithGoogle()`: `signInWithPopup(auth, googleProvider)` を使用
- `onAuthStateChanged(auth, callback)`: 全ページで認証状態を監視。未認証なら TOP にリダイレクト
- `loadDiaries()`: `getDocs(query(collection(db, 'diaries'), orderBy('date', 'desc'), limit(50)))` で一覧取得
- `renderDiaryList(diaries)`: カードUI描画（既存 `page.tsx` の HTML 構造を参照）

**Firestore セキュリティルール:**

```javascript
rules_version = '2';
service cloud.firestore {
  match /databases/{database}/documents {
    match /diaries/{diaryId} {
      allow read: if request.auth != null
          && request.auth.token.email in [
              'HUSBAND_EMAIL@gmail.com',
              'WIFE_EMAIL@gmail.com'
          ];
      allow write: if request.auth != null
          && request.auth.token.email == 'WIFE_EMAIL@gmail.com';
      // 夫の書き込みはCloud Function経由のため除外
    }
  }
}
```

**Cloud Storage CORS 設定（画像表示に必要）:**

Firebase Hosting のドメインから画像が表示されるよう `cors.json` でバケット `pomeradiary` に設定する。

#### 技術的な注意点

1. **Firebase Config の管理**: `firebase-config.js` は `.gitignore` に追加。GitHub 非公開リポジトリなら直書き許容範囲。
2. **Firebase Auth 承認済みドメインの設定**: Firebase Console の Authentication > Settings > 承認済みドメインに追加必須。
3. **Firestore 複合インデックス**: `orderBy('date', 'desc').orderBy('createdAt', 'desc')` は複合インデックスが必要。既存 diary-app で動作しているなら作成済みのはず。
4. **画像の公開 URL**: GCS バケット `pomeradiary` が公開設定になっているか確認。

#### 完了条件

- `firebase deploy` でデプロイできる
- Google アカウントでのログイン・ログアウトが動作する
- 夫のポメラ日記（既存データ）が一覧・詳細で表示される
- 許可されていないアカウントはアクセス不可

---

### Phase 2: 妻のWeb入力移植

#### 実装内容

既存の `write/page.tsx` のロジックを `write.js` および `write.html` にバニラ JS で移植する。

**`write.js` の主要関数:**

- `uploadImage(file)`: Firebase Storage SDK で直接アップロード
  - `ref(storage, 'diary-images/' + uuid + ext)` で Storage 参照を作成
  - `uploadBytes(storageRef, file)` でアップロード
  - `getDownloadURL(storageRef)` で公開 URL 取得
- `submitDiary(formData)`: Firestore に直接 `addDoc` で書き込み
  ```javascript
  addDoc(collection(db, 'diaries'), {
    author: 'wife',
    authorLabel: 'めぐ',
    title: formData.title || formData.date,
    body: formData.content,
    date: formData.date,
    imageUrls: formData.imageUrls,
    source: 'web',
    createdAt: new Date().toISOString(),
  })
  ```
- `handleImageDrop(e)`: ドラッグ&ドロップ処理
- `renderImagePreview(images)`: プレビュー表示

**重要**: 既存 Cloud Run の `/api/upload` エンドポイントは廃止するため、Firebase Storage SDK への切り替えが必須。

#### 技術的な注意点

1. **Firebase Storage セキュリティルール**: 認証済みユーザーのみ書き込みできるルール設定が必要。
2. **既存 Cloud Storage バケット vs Firebase Storage**: `pomeradiary`（GCS）と Firebase Storage デフォルトバケットを統一する方針を決定する必要がある。Firebase Storage SDK から `gs://pomeradiary` を直接指定可能（`getStorage(app, 'gs://pomeradiary')`）。

#### 完了条件

- 妻がブラウザから日記を投稿できる
- 画像のドラッグ&ドロップ・プレビュー・アップロードが動作する
- 投稿後、一覧に反映される

---

### Phase 3: LINEフロー実装

#### 実装内容

新しい Cloud Function `process-line` を `cloud_functions/process_line/` ディレクトリに作成する。

**ファイル構成:**

```
cloud_functions/process_line/
  main.py          # Cloud Function エントリポイント
  requirements.txt
```

**`main.py` の処理フロー:**

1. **署名検証** (`_verify_line_signature(request)`)
   - `X-Line-Signature` ヘッダーを LINE Channel Secret で HMAC-SHA256 検証
   - 不正リクエストは 403 で即時返却

2. **イベント解析** (`_parse_events(body)`)
   - `events[].type == 'message'` のみ処理
   - `type == 'text'` → テキスト本文取得
   - `type == 'image'` → LINE API でバイナリ取得 → GCS アップロード

3. **送信者の識別** (`_identify_sender(event)`)
   - LINE の `userId` と環境変数 `LINE_WIFE_USER_ID` を照合
   - 一致すれば `author='wife'`, `authorLabel='めぐ'`

4. **テキスト処理** (`_handle_text(event)`)
   - 初期バージョン: 1メッセージ = 1エントリ（シンプル方式）
   - 将来: タイムスタンプベースのバッファリングで連続メッセージを結合

5. **画像処理** (`_handle_image(event, message_id)`)
   - `https://api-data.line.me/v2/bot/message/{messageId}/content` から画像取得
   - GCS バケット `pomeradiary` の `diary-images/line_{messageId}.jpg` にアップロード

6. **Firestore 保存** (`_save_to_firestore(author, text, image_urls, date_str)`)
   - `source: 'line'` で区別

**`requirements.txt`:**

```
functions-framework==3.*
firebase-admin>=6.0.0
google-cloud-storage==2.*
requests>=2.28.0
line-bot-sdk>=3.0.0
```

**LINE Developers 設定:**

- Messaging API チャネルを作成（無料プラン可）
- Webhook URL: `https://asia-northeast1-pomeradriven.cloudfunctions.net/process-line`
- 環境変数（Secret Manager 管理）:
  - `LINE_CHANNEL_SECRET`
  - `LINE_CHANNEL_ACCESS_TOKEN`
  - `LINE_WIFE_USER_ID`（妻の LINE userId、初回メッセージで確認）

**GAS の変更は不要。** LINE フローは LINE → Cloud Function の直接 Webhook。

#### 技術的な注意点

1. **LINE userId の取得**: 妻が初回メッセージを送った際の Cloud Logging からイベントを確認 → `LINE_WIFE_USER_ID` を設定する2段階作業が必要。
2. **マルチメッセージの結合**: 初期バージョンは1メッセージ=1エントリ。将来的にリッチメニューの「まとめる」ボタンで当日エントリを結合する機能を追加予定。
3. **CF の認証**: LINE署名検証で保護するため `--allow-unauthenticated` に設定。
4. **画像ダウンロードの期限**: Webhook受信後できるだけ早く画像をダウンロードする（LINE側で数時間後に削除される）。

#### 完了条件

- 妻が LINE でテキストを送ると Firestore に保存される
- 妻が LINE で写真を送ると GCS に保存され imageUrls に URL が入る
- 不正な Webhook リクエストは拒否される
- フロントエンドの一覧に LINE からの投稿が表示される

---

### Phase 4: 既存 diary-app の廃止

#### 実装内容

1. Cloud Run サービス `diary-app` を停止
   ```bash
   gcloud run services delete diary-app --region asia-northeast1 --project pomeradriven
   ```
2. `diary-app/` ディレクトリはリポジトリにアーカイブとして残す（削除不要）
3. GCS バケットの画像パス統一（必要な場合）

#### 完了条件

- Cloud Run サービスが停止している
- Firebase Hosting のサイトが唯一のUIとなっている

---

## 4. 依存関係

```
Phase 1（Firebase Hosting 基盤 + 一覧・詳細表示）
         ↓
Phase 2（妻のWeb入力）  ←→  Phase 3（LINEフロー）  ← 並列実行可能
         ↓
Phase 4（diary-app 廃止）
```

**Phase 1 の前提条件（実装開始前に必要なもの）:**

- Firebase Console での Firestore セキュリティルール確認・設定
- Firebase Hosting の有効化（`firebase init hosting`）
- Firebase Auth の有効化（Google プロバイダー）と承認済みドメインの設定
- Firebase Web SDK の設定値取得（Firebase Console > プロジェクトの設定 > マイアプリ）

**Phase 3 の前提条件:**

- LINE Developers アカウント
- LINE Messaging API チャネル作成（無料プラン可）
- Channel Secret と Access Token の取得
- `process-line` CF のデプロイと Webhook URL 設定

---

## 5. 工数見積もり

| フェーズ | 作業内容 | 概算工数 |
|---|---|---|
| Phase 1 | Firebase Hosting 初期化・設定、Firebase Auth 実装、Firestore 一覧・詳細表示、セキュリティルール設定 | 3〜4時間 |
| Phase 2 | 投稿フォーム移植（既存コードの JS 変換）、Firebase Storage アップロード実装 | 2〜3時間 |
| Phase 3 | `process-line` CF 実装、LINE署名検証、テキスト/画像処理、LINE側設定 | 4〜6時間 |
| Phase 4 | Cloud Run 停止、動作確認 | 30分〜1時間 |
| **合計** | | **10〜14時間** |

※ LINE の `LINE_WIFE_USER_ID` 取得に要する待機時間は含まず

---

## 6. 実装上の重要な判断事項

### 判断1: バニラ JS vs フレームワーク

静的サイトにはビルドステップなしのバニラ JS を採用。

- Firebase SDK v9 のモジュラー API は ES Modules で CDN から直接ブラウザに読み込める
- `firebase deploy` のみでデプロイ完結
- 規模拡大時は Vite + React への移行を検討

### 判断2: Next.js diary-app の認証修正 vs 静的サイト移行

client_secret の再取得には追加作業が発生するため、**静的サイト移行を推奨**。Firebase Auth は OAuth の複雑さを内包しており設定が大幅に簡単。

### 判断3: LINE 複数メッセージの結合方針

初期バージョンは **1メッセージ = 1エントリ** の割り切り方式を採用。将来的に LINE のリッチメニューで「まとめる」ボタンを追加し、当日の LINE エントリを1つにマージする機能を追加予定。

---

## 7. 関連ファイル一覧

| ファイル | 役割 |
|---|---|
| `cloud_functions/gas_cloud_functions_full.js` | GAS: Gmail監視・CF呼び出し |
| `cloud_functions/process_diary/main.py` | 夫の日記処理CF |
| `cloud_functions/process_line/main.py` | 妻のLINE処理CF（新規作成） |
| `diary-static/public/index.html` | 一覧ページ（新規作成） |
| `diary-static/public/write.html` | 妻の投稿ページ（新規作成） |
| `diary-static/public/diary.html` | 詳細ページ（新規作成） |
| `diary-static/firebase.json` | Firebase Hosting設定（新規作成） |
| `diary-app/` | 既存Next.jsアプリ（Phase 4で廃止） |
