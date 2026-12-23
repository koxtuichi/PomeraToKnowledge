"""
main.py — Cloud Function エントリポイント：ブログ記事生成

GASからHTTPでPOSTされた BLOGメールの本文を受け取り、
ブログ記事を生成してはてなブログに下書き投稿する。

処理フロー:
  1. リクエストからブログ草案を取得
  2. Cloud Storageからナレッジグラフ・文体ガイドを読込
  3. Geminiでブログ記事を生成
  4. 自己レビューと修正
  5. はてなブログに下書き投稿
  6. Cloud Storageに記事を保存
  7. GitHubにも保存
"""
import os
import json
import re
from datetime import datetime

import functions_framework

import gcs_io
import blog_article_writer
import hatena_publisher


@functions_framework.http
def process_blog(request):
    """GASからHTTPで呼ばれるブログ処理エントリポイント。"""

    if request.method == "OPTIONS":
        headers = {
            "Access-Control-Allow-Origin": "*",
            "Access-Control-Allow-Methods": "POST",
            "Access-Control-Allow-Headers": "Content-Type",
            "Access-Control-Max-Age": "3600",
        }
        return ("", 204, headers)

    try:
        data = request.get_json(silent=True)
        if not data:
            return json.dumps({"error": "リクエストボディが空です"}), 400

        body = data.get("body", "")
        subject = data.get("subject", "")

        if not body:
            return json.dumps({"error": "メール本文が空です"}), 400

        print(f"📝 ブログ草案を受信: 件名={subject}, 文字数={len(body)}")

        # ── 文体ガイドを読込 ──
        writing_style = gcs_io.load_text_from_gcs("writing_style.md")

        # ── コンテキスト抽出 (Neo4j) ──
        context = ""
        try:
            from neo4j_blog_queries import Neo4jBlogContextClient
            client = Neo4jBlogContextClient()
            context = client.extract_blog_context()
            client.close()
        except Exception as e:
            print(f"⚠️ Neo4jコンテキストの取得に失敗 (処理は継続): {e}")

        # ── ブログ記事を生成 ──
        print("🔄 Geminiでブログ記事を生成中...")
        article_data = blog_article_writer.generate_blog_article(
            body, context, style_guide=writing_style
        )

        if not article_data:
            return json.dumps({"error": "記事の生成に失敗しました"}), 500

        title = article_data.get("title", "無題")
        article_body = article_data.get("body", "")
        categories = article_data.get("categories", [])

        print(f"✅ 記事生成完了: {title}")

        # ── はてなブログに下書き投稿 ──
        hatena_url = None
        try:
            result = hatena_publisher.post_to_hatena(
                title=title,
                content=article_body,
                categories=categories,
                draft=True
            )
            if result:
                hatena_url = result.get("url", "")
                print(f"✅ はてなブログに下書き投稿: {hatena_url}")
        except Exception as e:
            print(f"⚠️ はてなブログへの投稿に失敗: {e}")

        # ── Cloud Storageに保存 ──
        date_str = datetime.now().strftime("%Y%m%d")
        safe_title = re.sub(r'[\\/*?:"<>|]', '', title)[:50]

        md_content = f"---\ntitle: {title}\ncategories: {json.dumps(categories, ensure_ascii=False)}\ndate: {datetime.now().isoformat()}\n---\n\n{article_body}"
        gcs_io.save_text_to_gcs(f"blog_ready/{date_str}_{safe_title}.md", md_content)

        meta = {
            "title": title,
            "categories": categories,
            "generated_at": datetime.now().isoformat(),
            "source_subject": subject,
            "hatena_url": hatena_url,
        }
        gcs_io.save_json_to_gcs(f"blog_ready/{date_str}_{safe_title}_meta.json", meta)

        # ── GitHubにも保存 ──
        gcs_io.push_file_to_github(
            f"blog_ready/{date_str}_{safe_title}.md",
            md_content,
            f"Auto-sync: Blog article {title} [skip ci]"
        )

        result = {
            "status": "ok",
            "title": title,
            "categories": categories,
            "hatena_url": hatena_url,
        }
        print(f"✅ 処理完了: {json.dumps(result, ensure_ascii=False)}")
        return json.dumps(result, ensure_ascii=False), 200

    except Exception as e:
        import traceback
        print(f"❌ エラー: {e}\n{traceback.format_exc()}")
        return json.dumps({"error": str(e)}), 500
