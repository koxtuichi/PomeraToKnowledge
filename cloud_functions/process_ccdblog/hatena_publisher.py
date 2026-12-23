"""
hatena_publisher.py — はてなブログ AtomPub API 投稿（CCD ブログ用）

生成されたブログ記事をはてなブログ「CCD」に下書きとして投稿する。
WSSE認証を使用し、AtomPub APIで記事を投稿する。
"""

import os
import hashlib
import base64
import datetime
import random
import string
from typing import Optional
import requests

# 設定 — CCD ブログ
HATENA_ID = os.getenv("HATENA_CCD_ID", "kakikukekoichi")
HATENA_BLOG_ID = os.getenv("HATENA_CCD_BLOG_ID", "kakikukekoichi-ccd.hateblo.jp")
HATENA_API_KEY = os.getenv("HATENA_API_KEY")


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# WSSE認証
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def generate_wsse_header(username: str, api_key: str) -> str:
    """WSSE認証ヘッダーを生成する。"""
    nonce = ''.join(random.choices(string.ascii_letters + string.digits, k=40))
    nonce_bytes = nonce.encode('utf-8')
    created = datetime.datetime.now(datetime.timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    digest_input = nonce_bytes + created.encode('utf-8') + api_key.encode('utf-8')
    password_digest = base64.b64encode(hashlib.sha1(digest_input).digest()).decode('utf-8')
    nonce_b64 = base64.b64encode(nonce_bytes).decode('utf-8')

    return (
        f'UsernameToken Username="{username}", '
        f'PasswordDigest="{password_digest}", '
        f'Nonce="{nonce_b64}", '
        f'Created="{created}"'
    )


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# はてなブログ投稿
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

def create_entry_xml(title: str, content: str, categories: list = None, draft: bool = True) -> str:
    """AtomPub形式のXMLエントリーを作成する。"""
    category_xml = ""
    if categories:
        for cat in categories:
            category_xml += f'  <category term="{cat}" />\n'

    draft_value = "yes" if draft else "no"

    content_escaped = (content
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;"))

    return (
        '<?xml version="1.0" encoding="utf-8"?>\n'
        '<entry xmlns="http://www.w3.org/2005/Atom"\n'
        '       xmlns:app="http://www.w3.org/2007/app">\n'
        f'  <title>{title}</title>\n'
        f'  <author><name>{HATENA_ID}</name></author>\n'
        f'  <content type="text/x-markdown">{content_escaped}</content>\n'
        f'{category_xml}'
        '  <app:control>\n'
        f'    <app:draft>{draft_value}</app:draft>\n'
        '  </app:control>\n'
        '</entry>'
    )


def post_to_hatena(title: str, content: str, categories: list = None, draft: bool = True) -> Optional[dict]:
    """はてなブログ「えらんだもの」に記事を投稿する。"""
    if not HATENA_API_KEY:
        print("ERROR HATENA_API_KEY が設定されていません。")
        return None

    endpoint = f"https://blog.hatena.ne.jp/{HATENA_ID}/{HATENA_BLOG_ID}/atom/entry"

    wsse = generate_wsse_header(HATENA_ID, HATENA_API_KEY)
    headers = {
        "X-WSSE": wsse,
        "Content-Type": "application/xml",
        "Accept": "application/xml"
    }

    xml_body = create_entry_xml(title, content, categories, draft)

    try:
        response = requests.post(endpoint, headers=headers, data=xml_body.encode('utf-8'))

        if response.status_code == 201:
            print(f"投稿成功 {'下書き' if draft else '公開'} {HATENA_BLOG_ID}")
            entry_url = extract_url_from_response(response.text)
            return {
                "status": "success",
                "draft": draft,
                "url": entry_url,
                "title": title
            }
        else:
            print(f"投稿失敗: {response.status_code}")
            print(f"レスポンス: {response.text[:500]}")
            return None

    except Exception as e:
        print(f"投稿中にエラー: {e}")
        return None


def extract_url_from_response(xml_text: str) -> str:
    """レスポンスXMLから記事URLを抽出する。"""
    import re
    match = re.search(r'<link rel="alternate"[^>]*href="([^"]+)"', xml_text)
    if match:
        return match.group(1)
    return ""


# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
# Ping送信
# ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

BLOG_TITLE = "CCD駆動"
BLOG_URL = "https://kakikukekoichi-ccd.hateblo.jp/"
PING_URLS = [
    "https://ping.blogmura.com/xmlrpc/7d5erbtdg9mu/",
]


def send_ping(blog_title: str = BLOG_TITLE, blog_url: str = BLOG_URL):
    """ブログ更新pingを送信する。"""
    xml_body = f"""<?xml version="1.0" encoding="UTF-8"?>
<methodCall>
  <methodName>weblogUpdates.ping</methodName>
  <params>
    <param><value><string>{blog_title}</string></value></param>
    <param><value><string>{blog_url}</string></value></param>
  </params>
</methodCall>"""

    headers = {"Content-Type": "text/xml"}

    for ping_url in PING_URLS:
        try:
            response = requests.post(ping_url, data=xml_body.encode("utf-8"), headers=headers, timeout=10)
            if response.status_code == 200:
                print(f"✅ Ping送信成功: {ping_url}")
            else:
                print(f"⚠️ Ping送信失敗 ({response.status_code}): {ping_url}")
        except Exception as e:
            print(f"⚠️ Ping送信エラー ({ping_url}): {e}")
