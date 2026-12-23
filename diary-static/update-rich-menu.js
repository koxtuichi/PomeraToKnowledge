#!/usr/bin/env node
/**
 * update-rich-menu.js
 * リッチメニューの URL を LIFF URL に更新するスクリプト。
 */

require("dotenv").config({ path: "./functions/.env" });
const https = require("https");
const fs = require("fs");
const path = require("path");

const ACCESS_TOKEN = process.env.LINE_CHANNEL_ACCESS_TOKEN;
const LIFF_URL = "https://liff.line.me/2009693388-CoAYvfG8";
const IMAGE_PATH = path.join(__dirname, "rich_menu.jpg");

if (!ACCESS_TOKEN) { console.error("LINE_CHANNEL_ACCESS_TOKEN が未設定"); process.exit(1); }
if (!fs.existsSync(IMAGE_PATH)) { console.error("rich_menu.jpg が見つかりません"); process.exit(1); }

function lineRequest(method, path, body, binary = false) {
    return new Promise((resolve, reject) => {
        const options = {
            hostname: binary ? "api-data.line.me" : "api.line.me",
            path,
            method,
            headers: {
                Authorization: `Bearer ${ACCESS_TOKEN}`,
                ...(binary ? { "Content-Type": "image/jpeg" } : { "Content-Type": "application/json" }),
            },
        };
        const req = https.request(options, (res) => {
            let data = "";
            res.on("data", (c) => { data += c; });
            res.on("end", () => { try { resolve(JSON.parse(data)); } catch { resolve(data); } });
        });
        req.on("error", reject);
        if (body) { if (binary) req.write(body); else req.write(JSON.stringify(body)); }
        req.end();
    });
}

async function main() {
    console.log("🔧 リッチメニューを LIFF URL に更新します...\n");

    // 既存メニューをすべて削除
    const existing = await lineRequest("GET", "/v2/bot/richmenu/list");
    for (const m of (existing.richmenus || [])) {
        await lineRequest("DELETE", `/v2/bot/richmenu/${m.richMenuId}`);
        console.log(`  🗑 削除: ${m.richMenuId}`);
    }

    // 新しいメニューを作成（LIFF URL を使用）
    const menu = await lineRequest("POST", "/v2/bot/richmenu", {
        size: { width: 800, height: 270 },
        selected: true,
        name: "journal_liff_menu",
        chatBarText: "📖 journal を開く",
        areas: [
            {
                bounds: { x: 0, y: 0, width: 800, height: 270 },
                action: { type: "uri", label: "journal を開く", uri: LIFF_URL },
            },
        ],
    });

    if (!menu.richMenuId) { console.error("作成失敗:", menu); process.exit(1); }
    console.log(`✅ メニュー作成: ${menu.richMenuId}`);

    const imageData = fs.readFileSync(IMAGE_PATH);
    await lineRequest("POST", `/v2/bot/richmenu/${menu.richMenuId}/content`, imageData, true);
    console.log("✅ 画像アップロード完了");

    await lineRequest("POST", `/v2/bot/user/all/richmenu/${menu.richMenuId}`);
    console.log("✅ デフォルトメニューに設定");

    console.log(`\n🎉 完了! タップで ${LIFF_URL} が開きます`);
}

main().catch((e) => { console.error(e); process.exit(1); });
