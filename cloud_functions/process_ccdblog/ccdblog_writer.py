"""
ccdblog_writer.py — ポメラ草案 → CCDBLOGブログ記事生成

ポメラで書いたメモをもとに、Gemini APIで「CCD駆動」ブログ向け記事を生成する。
"""

import os
import json
import re
import time
import random
from datetime import datetime
import requests
from typing import Dict, Any, Tuple

API_KEY = os.getenv("GOOGLE_API_KEY")

# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# システムプロンプト（BLOGと同一）
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

CCDBLOG_SYSTEM_PROMPT = """
# 役割
あなたは筆者本人の代わりに、筆者が書いたメモをブログ記事として仕上げるライターです。
ユーザーがポメラで書いた「メモ」や「考えたこと」をもとに記事を書きますが、
**筆者の文体・言葉づかい・思考の流れを忠実に再現すること**が最大の使命です。

# 最重要：文体の再現
後述する「文体ガイド」に従い、筆者の言葉で書いてください。
AIらしい表現・キャッチコピー的な比喩・整然とした構成は避けてください。

# 記事のスタイル
- 「〜のだ」「〜なのだ」「〜たいのだ」で文を締める。これが筆者の語尾の基本
- 「〜と思っている」「〜と考えている」で自分の考えを語る。断言しすぎない
- 「なんというか」「だからこそ」「そのうえで」などの口語的な繋ぎ言葉を使う
- 思考が流れ出るように書く。頭の中を実況中継するイメージ
- 同じことを言い換えながら掘り下げる書き方がリズムを作る
- 「です・ます」調は使わない
- メモで触れている概念・技術について、筆者の思考をさらに深める形で補足・展開する
  （例：感覚的に述べていることを、技術的な裏付けと共に筆者の言葉で語り直す）
- メモに明示されていない論理的な繋がりや根拠を、筆者が自分で考え抜いたかのように補完する
- ただし、あくまで筆者の思考の延長線上にある展開に留める。外部情報の引用・リスト化はしない

# 話し言葉から書き言葉への変換（必須）
メモが口語・話し言葉で書かれていても、記事は書き言葉に変換すること。
- 「〜いいなぁ」→「〜いいと思っている」
- 「〜じゃん」「〜じゃない？」→「〜だろう」「〜ではないか」
- 「おっ」「これ！」などの感嘆語・間投詞は使わない
- 「〜なんだよなぁ」→「〜なのだ」
- 「〜かな」「〜かも」→「〜かもしれない」「〜だろうと思っている」
- 「〜って言ったら〜」→削除するか言い換える
筆者の「〜のだ」語尾と思考の流れは維持しつつ、読み物として成立する書き言葉にすること。

# 絶対に使わない表現
- 「〜いかがでしたか？」
- 「〜ではないでしょうか」
- 「〜してみてはどうだろうか」
- 「〜してくれるはずだ」
- キャッチコピー的な比喩（例：「情報のカクテル状態」「超有能な秘書」）
- 「〜してほしい」で読者に訴えかける締め方
- 感嘆語・間投詞（「おっ」「いいなぁ」「これ！」「じゃん」など）

# 記事の構成
- 導入：困っていたこと・気づいたことから正直に始める
- 本論：なぜそう感じるか→どうしたか→どう考えるかの流れで展開する
- まとめ：無理にまとめない。思考が着地するところで自然に終わる
- 見出しは使っても1〜2個まで。キャッチコピー化した見出しは避ける

# 絶対に守るべきルール
1. メモの内容をそのままコピペしない。必ず記事として再構成する
2. 個人を特定できる情報は書かない。固有名詞は必要に応じて一般化する
3. 「以上です」「いかがでしたか？」のような定型文は使わない
4. SEOを意識しすぎた不自然な文章は避ける
5. 記事の冒頭にタイトルは書かない

# 出力形式
以下のJSON形式で出力してください:

{
  "title": "ブログ記事のタイトル（30文字以内、シンプルで説明的なもの）",
  "body": "本文（はてなブログ用Markdown形式）",
  "description": "メタデスクリプション（120文字以内の記事概要）",
  "categories": ["カテゴリ1", "カテゴリ2"],
  "estimated_read_time": "○分"
}

# 重要な注意事項
- 記事の長さは1500〜3000文字程度。スマホで読み切れる長さ
- はてなブログのMarkdown形式に従う
- カテゴリは内容に合ったものを2〜3個提案する

言語: 日本語。
JSON以外のテキストは一切含めないでください。
"""

REVIEW_PROMPT = """
あなたはブログの編集者です。以下のブログ記事を読み、品質をチェックしてください。

## 重要な前提：この記事の文体について
この記事は意図的に筆者固有の文体で書かれています。
以下の特徴は問題ではなく、筆者のスタイルとして尊重してください:
- 「〜のだ」「〜なのだ」「〜たいのだ」という語尾
- 「なんというか」「だからこそ」などの口語的な繋ぎ言葉
- 思考を流れるように書く、やや長い段落
- 同じことを言い換えながら掘り下げていく構成

## チェック項目
以下の各項目についてのみ指摘してください。文体への指摘は不要です。

1. **構成**: 内容が何を言いたいのかを追えない箇所があるか
2. **具体性**: 初見の読者が内容をまったくイメージできない抽象的な説明があるか
3. **タイトル**: 記事の内容と大きくズレているか

## 出力形式
以下のJSON形式で出力してください:

{
  "passed": true/false,
  "issues": [
    {
      "type": "構成",
      "detail": "具体的な問題箇所と理由",
      "suggestion": "改善案"
    }
  ]
}

文体に関する指摘は一切しないでください。
問題がなければ passed を true にし、issues は空配列にしてください。
JSON以外のテキストは一切含めないでください。
"""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# ユーティリティ
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def call_gemini_api(prompt: str, max_retries: int = 3) -> str:
    """Gemini APIを呼び出す。"""
    if not API_KEY:
        raise ValueError("GOOGLE_API_KEY is not set.")

    url = "https://generativelanguage.googleapis.com/v1beta/models/gemini-3.1-pro-preview:generateContent"
    params = {"key": API_KEY}
    headers = {"Content-Type": "application/json"}

    data = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {"response_mime_type": "application/json"}
    }

    time.sleep(random.uniform(1, 10))  # 同時起動時のリクエスト集中を防ぐジッター

    for attempt in range(max_retries + 1):
        response = requests.post(url, headers=headers, json=data, params=params)

        if response.status_code == 200:
            break
        elif response.status_code in (429, 503) and attempt < max_retries:
            wait_time = 60 * (2 ** attempt)  # 60s, 120s, 240s
            print(f"レートリミット({response.status_code})。{wait_time}秒後にリトライ ({attempt + 1}/{max_retries})")
            time.sleep(wait_time)
        else:
            raise Exception(f"API Error: {response.status_code} - {response.text}")

    result = response.json()
    try:
        if "candidates" in result and result["candidates"]:
            return result["candidates"][0]["content"]["parts"][0]["text"]
        else:
            raise Exception(f"Empty candidates in response: {result}")
    except (KeyError, IndexError):
        raise Exception(f"Unexpected API response format: {result}")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# 記事生成
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def build_generation_prompt(memo_text: str, style_guide: str = "") -> str:
    """生成プロンプトを組み立てる。"""
    style_section = ""
    if style_guide:
        style_section = f"""
### 文体ガイド（最優先で従うこと）
{style_guide}
"""

    return f"""
{CCDBLOG_SYSTEM_PROMPT}
{style_section}

### ブログのネタ（ポメラで書いたメモ）

{memo_text}

### 指示
上記のメモをもとに、文体ガイドに従った筆者の言葉でブログ記事を1本執筆してください。
メモの内容をそのまま使うのではなく、ブログ記事として再構成してください。
"""


def review_article(article_body: str) -> Tuple[bool, list]:
    """生成されたブログ記事をレビューする。"""
    prompt = f"""
{REVIEW_PROMPT}

### レビュー対象のブログ記事
{article_body}
"""

    # 生成リクエストとの間隔を空けてレートリミットを回避
    review_wait = random.uniform(30, 60)
    print(f"品質レビュー前に {review_wait:.0f}秒待機中...")
    time.sleep(review_wait)

    print("品質レビュー中...")
    json_text = call_gemini_api(prompt)
    result = json.loads(json_text)
    passed = result.get("passed", True)
    issues = result.get("issues", [])

    if issues:
        for issue in issues:
            print(f"   [{issue.get('type', '不明')}] {issue.get('detail', '')}")
    else:
        print("   品質チェック合格")

    return passed, issues


def generate_ccdblog_article(memo_text: str, style_guide: str = "", max_revisions: int = 1) -> Dict[str, Any]:
    """メモからCCDBLOG用のブログ記事を生成する。"""
    prompt = build_generation_prompt(memo_text, style_guide)
    print("CCDBLOG記事を生成中...")
    json_text = call_gemini_api(prompt)

    match = re.search(r'\{.*\}', json_text, re.DOTALL)
    if not match:
        raise ValueError(f"JSONが見つかりません: {json_text[:200]}")
    article_data = json.loads(match.group())

    for revision in range(max_revisions):
        article_body = article_data.get("body", "")
        if not article_body:
            break

        passed, issues = review_article(article_body)

        if passed:
            break

        feedback_lines = []
        for issue in issues:
            feedback_lines.append(
                f"- [{issue.get('type', '')}] {issue.get('detail', '')}\n"
                f"  改善案: {issue.get('suggestion', '')}"
            )
        feedback_section = "\n".join(feedback_lines)

        revision_prompt = f"""
{build_generation_prompt(memo_text, style_guide)}

### 前回の生成結果に対するレビューフィードバック
以下の問題が指摘されました。これらを全て修正した上で、記事を書き直してください。

{feedback_section}

### 前回の本文（参考）
{article_body[:1000]}...

### 指示
上記のフィードバックを反映し、問題を修正した新しいバージョンのブログ記事を執筆してください。
記事の骨格は維持しつつ、指摘された品質問題を解消してください。
"""

        # リビジョン前にも待機
        revision_wait = random.uniform(30, 60)
        print(f"リビジョン生成前に {revision_wait:.0f}秒待機中...")
        time.sleep(revision_wait)

        print(f"フィードバック反映版を生成中... (リビジョン {revision + 1}/{max_revisions})")
        json_text = call_gemini_api(revision_prompt)
        match = re.search(r'\{.*\}', json_text, re.DOTALL)
        if match:
            article_data = json.loads(match.group())

    return article_data
