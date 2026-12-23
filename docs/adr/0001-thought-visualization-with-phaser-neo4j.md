# ADR 0001: Neo4j と Phaser.js によるポメラ思考ワールド可視化

## Status

Proposed

## Date

2026-05-09

## Context

ポメラは、通知やアプリ切り替えから離れて考える時間を確保するための道具である。そこで書かれるテキストには、仕事、プライベート、計画、遊び、悩み、日記など、性質の異なる思考が混在する。

既存リポジトリ `ポメラtoナレッジグラフ` には、すでに以下の処理が存在する。

```text
Pomera
  -> Gmail
  -> GAS
  -> Cloud Functions
  -> Firestore / GCS / GitHub Pages / Neo4j
```

GAS 側では `cloud_functions/gas_cloud_functions_full.js` により、件名ベースで複数の Cloud Functions に処理を振り分けている。

- `[DIARY]` / `POMERA`: 日記、思考ログ、ナレッジグラフ更新
- `BLOG`: ブログ記事生成
- `[ERANDA]`: えらんだもの紹介記事生成
- `[SECBLOG]`: セキュリティメモ記事生成
- `FINCTX`: 家計・金融系コンテキスト更新

日記処理の中核は `cloud_functions/process_diary/main.py` である。処理の流れは以下になっている。

1. GAS から日記本文と件名を HTTP POST で受け取る
2. Firestore の `diaries` に日記本文を保存する
3. 日記テキストを GCS の `diary/` に保存する
4. GCS から `knowledge_graph.jsonld` を読み込む
5. Gemini で日記本文からノード・エッジを抽出する
6. 日記ノード、人物ノード、言及エッジなどのメタデータを追加する
7. 既存グラフとのセマンティック重複を解決する
8. `daily_graph.json` と `knowledge_graph.jsonld` を GCS に保存する
9. `graph_data.js`、日記ファイル、分析レポートを GitHub に push する
10. GitHub Pages 側の可視化を更新する

グラフ抽出では、`llm_graph_builder.py` により以下のノード種別が扱われている。

- `課題`
- `解決策`
- `結果`
- `感想`
- `知見`
- `感情`
- `タスク`
- `日記`
- `人物`

また、`graph_merger.py` では以下のような処理が既に行われている。

- 日次グラフとマスターグラフのマージ
- ノードの `weight` 減衰
- 感情ノードの `active_sentiment` 減衰
- `update_history` の更新
- Neo4j Aura Free への差分同期

Neo4j 連携は `neo4j_client.py`、`scripts/migrate_to_neo4j.py`、`scripts/export_neo4j_to_graphdata.py`、`cloud_functions/neo4j_keepalive/` などで既に実装されている。

現状の可視化は、主に以下の形で存在する。

- `index.html`: D3.js ベースの Antigravity Advisor
- `dashboard.html`: ダッシュボード表示
- `guild_master.html`: ゲーム風 UI の実験
- `graph_data.js`: GitHub Pages 用の静的グラフデータ
- `sprites/` / `assets/`: ワールドやキャラクター表現用の画像アセット

このため、本ADRの論点は「Neo4j を新規採用するか」ではない。既存のグラフ処理を前提に、Neo4j を思考可視化の中核データソースとして整理し、Phaser.js を新しいドット絵ワールドの表現層として採用するかを決めることである。

## Decision

ポメラ由来の思考ログを可視化する新しい UI として、Phaser.js を採用する。

思考ワールドの意味構造、関係性、重み、感情状態、履歴は Neo4j を起点に取得する。

ただし、Phaser.js から Neo4j に直接接続しない。Cloud Functions または静的生成スクリプトで Neo4j から可視化用の中間データを生成し、Phaser.js はその中間データを読み込んで描画する。

```text
Neo4j
  -> world-view generator
  -> thought_world.json
  -> Phaser.js pixel world
```

既存の Firestore、GCS、GitHub Pages、`knowledge_graph.jsonld` はすぐに廃止しない。

- Firestore: 夫婦日記アプリ、一覧・詳細・画像付き日記の保存
- GCS: 日記本文、JSON-LD、レポートのバックアップと Cloud Functions 間の受け渡し
- GitHub Pages: 静的表示、既存 D3 可視化、成果物の公開
- Neo4j: 思考同士の関係探索、クエリ、可視化用ビュー生成の中心
- Phaser.js: 思考グラフをドット絵の探索体験に変換する表現層

## Problem

### 思考は一覧や時系列だけでは捉えきれない

ポメラで書かれる内容は、単一の日記ログではなく、複数の文脈をまたぐ思考の蓄積である。

同じ課題が別の日に再登場する。ある感情がタスクの阻害要因になる。仕事のメモがブログの種になる。家族の予定が家計や行動計画に影響する。

既存の `knowledge_graph.jsonld` はこの関係性を持っているが、静的な JSON と D3 のグラフ表示だけでは、日々の思考がどのように育っているかを体験として把握しにくい。

### グラフをそのまま描画すると複雑すぎる

Neo4j のグラフは、思考の関係性を表すには適している。一方で、全ノード・全エッジをそのまま画面に出すと、視覚的には混雑しやすい。

特に Phaser.js でドット絵ワールドとして表現する場合、必要なのは「生のグラフ」ではなく「ゲーム画面として意味のある配置」である。

たとえば、課題ノードは洞窟や岩、知見ノードは本棚や灯り、タスクノードは掲示板や工房、感情ノードは天気や光として表現した方が、グラフの線を大量に表示するより直感的になる。

### 既存パイプラインが複数あり、保存層の責務が混ざりやすい

既存システムには、日記、ブログ、金融、記事生成、チャットなど複数の用途がある。すべてを Neo4j に寄せすぎると、Firestore や GCS が担っている役割と混線する。

一方で、Phaser.js 側が `knowledge_graph.jsonld` や `graph_data.js` を直接解釈し始めると、画面側にグラフ処理の責務が漏れる。

そのため、Neo4j を中心にしつつ、可視化用の中間モデルを設ける必要がある。

### ポメラの体験と、管理画面の体験は違う

ポメラは「考える時間を守る」ためのガジェットである。可視化も、単なる管理画面ではなく、考えた時間が世界として立ち上がる体験にしたい。

既存のダッシュボードは分析には有効だが、ポメラで積み重ねた思考を眺める体験としては、より静かで探索的な UI が向いている。

## Benefits

### Neo4j を中心にするメリット

Neo4j は、思考同士の関係性を第一級のデータとして扱える。

既存実装では、以下のような関係がすでに抽出・保存されている。

- 日記が各ノードに `言及する`
- 感情や課題がタスクを `阻害する`
- 感情や知見がタスクを `促進する`
- 解決策が課題に対応する
- 結果が解決策から生まれる
- 課題、知見、解決策に `update_history` が蓄積される

さらに、`weight` や `active_sentiment` の減衰があるため、最近よく考えていること、時間とともに薄れていること、まだ強く残っている感情を扱える。

これはドット絵ワールドに変換しやすい。

- `weight` が高いノード: 大きな建物、明るい灯り、中心に近い配置
- `active_sentiment` が高い感情: 晴れ、光、暖色の演出
- `active_sentiment` が低い感情: 雨、霧、暗い洞窟
- `status = 未解決`: 閉じた扉、岩、未踏エリア
- `status = 解決済`: 橋、旗、花、灯台
- `update_history` が多いノード: 成長する建物、太い道、常連NPC

### Phaser.js を使うメリット

Phaser.js は、2D ゲーム表現に向いた JavaScript フレームワークである。

今回作りたいものは、単なるチャートやグラフではなく、思考ログを歩ける世界として表現する UI である。タイルマップ、スプライト、カメラ、クリック判定、簡単なアニメーション、会話ウィンドウなどを自然に扱える点で Phaser.js は適している。

既存リポジトリには `guild_master.html` や `sprites/`、`scripts/generate_world_sprites.py` があり、ゲーム的表現やドット絵アセット生成の試行錯誤もすでに始まっている。Phaser.js を採用することで、この方向性をアプリケーションとして育てやすくなる。

### 既存資産を壊さずに追加できる

Phaser.js の導入は、既存の D3 可視化やダッシュボードを置き換える必要がない。

まずは `thought_world.json` のような可視化専用データを生成し、それを新しい Phaser.js 画面で読むだけにできる。

この構成なら、既存の以下を維持できる。

- GAS のメール検知と振り分け
- `process_diary` の日記処理
- GCS の `knowledge_graph.jsonld`
- GitHub Pages の `graph_data.js`
- Firestore の日記保存
- Neo4j の差分同期
- チャットやブログ生成への Neo4j コンテキスト活用

## Proposed Architecture

```text
Pomera
  -> Gmail
  -> GAS
  -> process-diary
       -> Firestore: diary app storage
       -> GCS: diary text, daily_graph, knowledge_graph.jsonld
       -> Gemini: graph extraction / Antigravity analysis
       -> graph_merger: merge, weight decay, sentiment decay
       -> Neo4j: nodes, relationships, weights, active sentiments
       -> GitHub: graph_data.js, reports, diary text

Neo4j
  -> world-view generator
       -> thought_world.json
  -> Phaser.js
       -> pixel map
       -> objects / NPCs / weather / paths
       -> click-to-read detail panels
```

Phaser.js 側の入力は、Neo4j の生データではなく、以下のような中間モデルにする。

```json
{
  "generatedAt": "2026-05-09T00:00:00+09:00",
  "areas": [
    {
      "id": "private",
      "label": "プライベート",
      "theme": "home_village",
      "weather": "clear"
    }
  ],
  "objects": [
    {
      "id": "課題:自己分析ゲーム化",
      "label": "自己分析ゲーム化",
      "nodeType": "課題",
      "area": "private",
      "sprite": "cave",
      "state": "active",
      "weight": 2.4,
      "position": { "x": 14, "y": 8 }
    }
  ],
  "paths": [
    {
      "source": "日記:2026-03-05",
      "target": "課題:自己分析ゲーム化",
      "kind": "言及する",
      "strength": 1.0
    }
  ]
}
```

## Consequences

### Positive

- 既存の Neo4j 同期、減衰、分析クエリを活かせる
- 思考の関係性を、グラフではなくワールドとして表現できる
- ポメラで書くほど世界が育つ体験を作れる
- `weight` や `active_sentiment` を視覚表現に変換できる
- D3、ダッシュボード、チャット、ブログ生成と共存できる
- 画面側に Neo4j の認証情報を出さずに済む

### Negative

- Neo4j と JSON-LD/GCS の二重系になるため、整合性確認が必要になる
- 生グラフからゲームマップへの変換ロジックが新しく必要になる
- Phaser.js の画面実装は、通常の HTML ダッシュボードより工数がかかる
- ノードやリレーションが増えすぎると、ワールド側の配置ルールが破綻しやすい
- Neo4j Aura Free を使う場合、休止や接続遅延への対策が必要になる

### Mitigation

- Phaser.js は Neo4j に直接接続せず、生成済みの `thought_world.json` を読む
- 最初は全グラフではなく、直近30日または `weight` 上位ノードだけを対象にする
- ノード種別ごとのスプライト対応表を明示する
- 既存の `neo4j_keepalive` を活用し、必要に応じて Cloud Scheduler から定期 ping する
- JSON-LD はバックアップ兼 GitHub Pages 用として残し、Neo4j を探索クエリの中心にする
- `process_diary` の既存処理は壊さず、world-view generator を後段に追加する

## Alternatives Considered

### D3.js の既存グラフを拡張する

既存の `index.html` は D3.js ベースであり、グラフ構造を確認するには有効である。一方で、今回欲しい体験はノードリンク図の改善ではなく、思考が地形や建物として育つゲーム的表現である。

分析画面としては D3.js を残し、探索画面として Phaser.js を追加する方が責務が分かれる。

### React + Canvas で実装する

React + Canvas は通常の UI と統合しやすい。ただし、タイルマップ、スプライト、カメラ移動、オブジェクト選択、アニメーションを作るなら Phaser.js の方が自然である。

### `knowledge_graph.jsonld` を Phaser.js が直接読む

初期実装は簡単だが、画面側がグラフの解釈や配置まで抱え込む。結果として Phaser.js 側が重くなり、Neo4j に蓄積したクエリ能力も活かしにくい。

### Firestore を可視化データの中心にする

Firestore は日記アプリや画像付き投稿の保存には向いている。一方で、思考ノード同士の多対多関係、関係の強さ、再登場、減衰、派生を探索するには Neo4j の方が適している。

### BigQuery を可視化データの中心にする

BigQuery は集計には強いが、個人の思考のつながりを歩く体験には過剰であり、関係探索の表現にも向きにくい。

## Initial Scope

最初のプロトタイプは「思考の島」とする。

対象は直近30日または `weight` 上位のノードに限定する。

初期ビューは `context` をベースに4エリアへ分ける。

- `private`: 家、庭、焚き火、日記、本棚
- `knowbe`: 工房、掲示板、会議室、道具箱
- `saiteki`: 研究塔、実験室、クリスタル
- `shared`: 広場、橋、共通倉庫

ノード種別の初期マッピングは以下にする。

| ノード種別 | 表現 |
|---|---|
| 日記 | 本、看板、日付石碑 |
| 課題 | 洞窟、岩、閉じた扉 |
| タスク | 掲示板、作業台、旗 |
| 感情 | 天気、灯り、炎、霧 |
| 知見 | 本棚、灯台、クリスタル |
| 解決策 | 橋、道具、作業台 |
| 結果 | 旗、花、完成した建物 |
| 人物 | NPC |

最初の操作は以下に絞る。

1. マップを歩く、またはドラッグで移動する
2. オブジェクトをクリックするとノード詳細を表示する
3. 日付、文脈、ノード種別で表示を切り替える
4. 関係の強いノード同士を道や橋でつなぐ
5. 未解決の課題を暗く、解決済みや知見を明るく表示する

## Non-Goals

初期段階では以下をやらない。

- Phaser.js から Neo4j に直接書き込む
- すべてのノードとエッジを一画面に出す
- 完全な RPG や戦闘システムを作る
- リアルタイム同期を実装する
- 既存の D3 ダッシュボードを廃止する

## Implementation Notes

追加する場合の候補は以下。

```text
cloud_functions/build_world_view/
  main.py
  requirements.txt

phaser-world/
  package.json
  src/
    main.ts
    scenes/WorldScene.ts
    data/thought_world.json
```

`build_world_view` は Neo4j から必要なノードと関係だけを取得し、Phaser.js 用の `thought_world.json` を生成する。

Neo4j クエリでは、以下を優先して取得する。

- 直近の日記ノード
- `weight` が高いノード
- `status` が `未解決` または `進行中` の課題・タスク
- `active_sentiment` の絶対値が大きい感情ノード
- `update_history` が多い長期テーマ
- `context` ごとの代表ノード

Phaser.js 側では、ノードIDや本文全文ではなく、表示に必要なラベル、要約、状態、参照IDを使う。本文詳細を読む必要がある場合は、既存の Firestore 日記詳細や GCS/GitHub 上のファイルへの導線を検討する。

## Open Questions

- Phaser.js の配置は `GitHub Pages` に置くか、Firebase Hosting に置くか
- `thought_world.json` は Cloud Functions で都度生成するか、日記処理後に静的生成して push するか
- `context` の4分類をそのまま島にするか、タグ・テーマ単位の島にするか
- 思考ワールドに本文をどこまで表示するか
- 既存 `guild_master.html` を残すか、Phaser.js のプロトタイプに吸収するか
- スプライトは既存 `sprites/` を使うか、Phaser 用にタイルセットとして再生成するか
- Neo4j と GCS の不整合を検知するチェックをどこに置くか

## Recommendation

既存システムの本流は変えず、Neo4j から Phaser.js 用の中間データを生成する小さな後段処理を追加する。

最初に作るべきものは、完全なゲームではなく、直近の思考を歩いて眺められる「思考の島」である。

この形なら、ポメラで書いたテキストが、単なるログやタスクではなく、自分の内側にある地形として見える。既存の Antigravity 分析やナレッジグラフとも接続でき、今の実装資産をちゃんと活かせる。

