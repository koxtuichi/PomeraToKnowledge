#!/usr/bin/env node
/**
 * setup-rich-menu.js
 * LINE リッチメニューを作成して全ユーザーに設定するワンタイム実行スクリプト。
 *
 * 使い方:
 *   1. チャット内の「rich_menu.jpg」ファイルを diary-static に保存する
 *   2. cd /Users/sugimotokoichi/Documents/ポメラtoナレッジグラフ/diary-static
 *   3. node setup-rich-menu.js
 */

require("dotenv").config({ path: "./functions/.env" });
const https = require("https");
const fs = require("fs");
const path = require("path");

const ACCESS_TOKEN = process.env.LINE_CHANNEL_ACCESS_TOKEN;
const DIARY_URL = "https://pomeradriven.web.app";
const IMAGE_PATH = path.join(__dirname, "rich_menu.jpg");

if (!ACCESS_TOKEN) {
    console.error("❌ LINE_CHANNEL_ACCESS_TOKEN が functions/.env に設定されていません");
    process.exit(1);
}

if (!fs.existsSync(IMAGE_PATH)) {
    console.error("❌ rich_menu.jpg が見つかりません。diary-static/ に保存してください");
    process.exit(1);
}

function lineRequest(method, path, body, binary = false) {
    return new Promise((resolve, reject) => {
        const options = {
            hostname: binary ? "api-data.line.me" : "api.line.me",
            path,
            method,
            headers: {
                Authorization: `Bearer ${ACCESS_TOKEN}`,
                ...(binary
                    ? { "Content-Type": "image/jpeg" }
                    : { "Content-Type": "application/json" }),
            },
        };
        const req = https.request(options, (res) => {
            let data = "";
            res.on("data", (chunk) => { data += chunk; });
            res.on("end", () => {
                try { resolve(JSON.parse(data)); }
                catch { resolve(data); }
            });
        });
        req.on("error", reject);
        if (body) {
            if (binary) req.write(body);
            else req.write(JSON.stringify(body));
        }
        req.end();
    });
}

async function main() {
    console.log("🔧 LINE リッチメニューのセットアップを開始します...\n");

    // 1. リッチメニューを作成
    const menu = await lineRequest("POST", "/v2/bot/richmenu", {
        size: { width: 800, height: 270 },
        selected: true,
        name: "journal_menu",
        chatBarText: "📖 journal を開く",
        areas: [
            {
                bounds: { x: 0, y: 0, width: 800, height: 270 },
                action: {
                    type: "uri",
                    label: "journal を開く",
                    uri: DIARY_URL,
                },
            },
        ],
    });

    if (!menu.richMenuId) {
        console.error("❌ リッチメニューの作成に失敗しました:", menu);
        process.exit(1);
    }
    console.log(`✅ リッチメニューを作成しました: ${menu.richMenuId}`);

    // 2. 画像をアップロード
    const imageData = fs.readFileSync(IMAGE_PATH);
    await lineRequest(
        "POST",
        `/v2/bot/richmenu/${menu.richMenuId}/content`,
        imageData,
        true
    );
    console.log("✅ メニュー画像をアップロードしました");

    // 3. 全ユーザーのデフォルトメニューに設定
    await lineRequest("POST", `/v2/bot/user/all/richmenu/${menu.richMenuId}`);
    console.log("✅ 全ユーザーのデフォルトメニューに設定しました");

    console.log("\n🎉 完了! LINE のトーク画面下部に「journal を開く」が表示されます。");
    console.log(`   タップすると ${DIARY_URL} が開きます。`);
}

main().catch((err) => {
    console.error("❌ エラー:", err);
    process.exit(1);
});
