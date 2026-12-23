/**
 * receiveGmail.js
 * GAS（Google Apps Script）から呼び出されるHTTPエンドポイント。
 * ポメラで書いてGmailで送ったメール本文を受け取り、Firestoreに保存する。
 *
 * GASが送るペイロード（JSON POST）:
 *   { "subject": "DIARY タイトル", "body": "本文", "source": "pomera" }
 *
 * 旧形式も受け付ける:
 *   { "date": "2025-03-31", "title": "タイトル", "body": "本文" }
 */

const functions = require("firebase-functions/v2/https");
const admin = require("firebase-admin");
const { notifyDiaryPosted } = require("./notification");

if (!admin.apps.length) admin.initializeApp();
const db = admin.firestore();

exports.receiveGmail = functions.onRequest(
    { region: "asia-northeast1", cors: false },
    async (req, res) => {
        if (req.method !== "POST") {
            return res.status(405).send("Method Not Allowed");
        }

        const { subject, body, source, date, title } = req.body;

        if (!body) {
            return res.status(400).json({ error: "body is required" });
        }

        // POメラからの投稿は受け付けない（LINEからの投稿のみ許可）
        if (source === "pomera") {
            console.log("⛔ POメラからの投稿を拒否しました");
            return res.status(403).json({ error: "pomera source is not allowed" });
        }

        // 日付の決定（GAS形式: subject から取得 / 旧形式: date フィールド）
        const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Tokyo" });
        let entryDate = date || today;

        // subject "DIARY 2026-04-07" のように日付が含まれていれば抽出
        if (!date && subject) {
            const dateMatch = subject.match(/(\d{4}-\d{2}-\d{2})/);
            if (dateMatch) entryDate = dateMatch[1];
        }

        // タイトルの決定（subject から DIARY タグを除いた部分 / title フィールド）
        let entryTitle = title || entryDate;
        if (!title && subject) {
            const cleaned = subject.replace(/\[?DIARY\]?/gi, "").trim();
            if (cleaned) entryTitle = cleaned;
        }

        // 同じ日に複数エントリを保持するため、日付 + ミリ秒 をドキュメントIDに
        const docId = source === "pomera"
            ? `${entryDate}_gmail_${Date.now()}`
            : entryDate;

        await db.collection("diaries").doc(docId).set({
            date: entryDate,
            title: entryTitle,
            body: body.trim(),
            author: "husband",
            authorLabel: "杉本光一",
            imageUrls: [],
            updatedAt: admin.firestore.FieldValue.serverTimestamp(),
        });

        console.log(`✅ 日記保存: date=${entryDate} title=${entryTitle}`);
        await notifyDiaryPosted({
            docId,
            date: entryDate,
            title: entryTitle,
            body: body.trim(),
            authorLabel: "杉本光一",
            posterLineUserId: process.env.LINE_HUSBAND_USER_ID,
            kind: "text",
        }).catch((err) => console.error("LINE通知エラー:", err));

        return res.status(200).json({ ok: true, date: entryDate, title: entryTitle });
    }
);
