/**
 * receiveLine.js
 * LINE Messaging API の Webhook エンドポイント。
 * テキスト・画像メッセージを受け取り Firestore に保存する。
 *
 * 環境変数:
 *   LINE_CHANNEL_SECRET          : 署名検証用
 *   LINE_CHANNEL_ACCESS_TOKEN    : Profile API & Content API 呼び出し用
 *   LINE_WIFE_USER_ID            : 妻の LINE userId（任意。設定すれば badge が rose になる）
 *   LINE_HUSBAND_USER_ID         : 夫の LINE userId（任意。設定すれば badge が blue になる）
 *   LINE_NOTIFY_USER_IDS         : 通知先 userId（任意。カンマ区切り。未設定なら夫婦の userId に通知）
 */

const { onRequest } = require("firebase-functions/v2/https");
const admin = require("firebase-admin");
const crypto = require("crypto");
const https = require("https");
const { notifyDiaryPosted } = require("./notification");

if (!admin.apps.length) admin.initializeApp();
const db = admin.firestore();

function getBucket() {
    return admin.storage().bucket();
}

/** LINE リクエストの署名を検証する */
function verifyLineSignature(channelSecret, rawBody, signature) {
    const hash = crypto
        .createHmac("SHA256", channelSecret)
        .update(rawBody)
        .digest("base64");
    return hash === signature;
}

/** LINE Profile API からユーザーの表示名を取得する */
function getLineDisplayName(userId, accessToken) {
    return new Promise((resolve) => {
        const options = {
            hostname: "api.line.me",
            path: `/v2/bot/profile/${userId}`,
            headers: { Authorization: `Bearer ${accessToken}` },
        };
        const req = https.get(options, (res) => {
            let data = "";
            res.on("data", (chunk) => { data += chunk; });
            res.on("end", () => {
                try {
                    const profile = JSON.parse(data);
                    resolve(profile.displayName || "Unknown");
                } catch {
                    resolve("Unknown");
                }
            });
        });
        req.on("error", () => resolve("Unknown"));
    });
}

/** LINE Content API から画像をダウンロードして Buffer で返す */
function downloadLineImage(messageId, accessToken) {
    return new Promise((resolve, reject) => {
        const options = {
            hostname: "api-data.line.me",
            path: `/v2/bot/message/${messageId}/content`,
            headers: { Authorization: `Bearer ${accessToken}` },
        };
        const req = https.get(options, (res) => {
            const chunks = [];
            res.on("data", (chunk) => chunks.push(chunk));
            res.on("end", () => resolve({
                buffer: Buffer.concat(chunks),
                contentType: res.headers["content-type"] || "image/jpeg",
            }));
        });
        req.on("error", reject);
    });
}

/** 画像を Cloud Storage にアップロードして Firebase Storage ダウンロード URL を返す */
async function uploadImage(buffer, contentType, filename) {
    const filePath = `diary-images/${filename}`;
    const bucket = getBucket();
    const file = bucket.file(filePath);
    await file.save(buffer, { metadata: { contentType } });
    // makePublic() は Uniform Bucket-Level Access が有効な場合に機能しないため、
    // Firebase Storage のダウンロード URL 形式を使用する（storage.rules の read 設定が適用される）
    const encodedPath = encodeURIComponent(filePath);
    return `https://firebasestorage.googleapis.com/v0/b/${bucket.name}/o/${encodedPath}?alt=media`;
}

/** userId から author 種別を判定する */
function resolveAuthor(userId) {
    const wifeId = process.env.LINE_WIFE_USER_ID;
    const husbandId = process.env.LINE_HUSBAND_USER_ID;
    if (wifeId && userId === wifeId) return "wife";
    if (husbandId && userId === husbandId) return "husband";
    return "line"; // 未設定 or 不明
}

exports.receiveLine = onRequest(
    { region: "asia-northeast1" },
    async (req, res) => {
        if (req.method !== "POST") return res.status(405).send("Method Not Allowed");

        const channelSecret = process.env.LINE_CHANNEL_SECRET;
        const accessToken = process.env.LINE_CHANNEL_ACCESS_TOKEN;

        if (!channelSecret) {
            console.error("LINE_CHANNEL_SECRET が設定されていません");
            return res.status(500).send("Server configuration error");
        }

        // 署名検証
        const signature = req.headers["x-line-signature"];
        const rawBody = req.rawBody || Buffer.from(JSON.stringify(req.body));
        if (!verifyLineSignature(channelSecret, rawBody, signature)) {
            return res.status(401).send("Invalid signature");
        }

        const events = req.body.events || [];

        for (const event of events) {
            if (event.type !== "message") continue;

            const userId = event.source.userId;
            const today = new Date().toLocaleDateString("sv-SE", { timeZone: "Asia/Tokyo" });
            const author = resolveAuthor(userId);

            // LINE 表示名を取得
            const authorLabel = accessToken
                ? await getLineDisplayName(userId, accessToken)
                : userId;

            console.log(`📨 メッセージ受信: userId=${userId} displayName=${authorLabel} type=${event.message.type}`);

            // ── テキストメッセージ ──────────────────────────
            if (event.message.type === "text") {
                const text = event.message.text.trim();
                const lines = text.split("\n");
                const title = lines.length > 1 ? lines[0].trim() : today;
                const body = lines.length > 1 ? lines.slice(1).join("\n").trim() : text;
                const docId = `${today}-line-${userId.slice(-6)}-${Date.now()}`;

                await db.collection("diaries").doc(docId).set({
                    date: today,
                    title,
                    body,
                    author,
                    authorLabel,
                    lineUserId: userId,
                    imageUrls: [],
                    updatedAt: admin.firestore.FieldValue.serverTimestamp(),
                });
                console.log(`✅ テキスト日記を保存: ${docId} (${authorLabel})`);

                await notifyDiaryPosted({
                    docId,
                    date: today,
                    title,
                    body,
                    authorLabel,
                    posterLineUserId: userId,
                    kind: "text",
                }).catch((err) => console.error("LINE通知エラー:", err));
            }

            // ── 画像メッセージ ──────────────────────────────
            if (event.message.type === "image") {
                if (!accessToken) {
                    console.error("LINE_CHANNEL_ACCESS_TOKEN が設定されていません");
                    continue;
                }
                try {
                    const messageId = event.message.id;
                    const { buffer, contentType } = await downloadLineImage(messageId, accessToken);

                    const ext = contentType.includes("png") ? "png" : "jpg";
                    const filename = `${today}-${userId.slice(-6)}-${messageId}.${ext}`;
                    const imageUrl = await uploadImage(buffer, contentType, filename);

                    // 同日・同ユーザーの最新ドキュメントに追記
                    const snap = await db.collection("diaries")
                        .where("date", "==", today)
                        .where("lineUserId", "==", userId)
                        .orderBy("updatedAt", "desc")
                        .limit(1)
                        .get();

                    if (!snap.empty) {
                        const diary = snap.docs[0].data();
                        await snap.docs[0].ref.update({
                            imageUrls: admin.firestore.FieldValue.arrayUnion(imageUrl),
                            updatedAt: admin.firestore.FieldValue.serverTimestamp(),
                        });
                        console.log(`✅ 既存日記に画像を追記: ${snap.docs[0].id} (${authorLabel})`);

                        await notifyDiaryPosted({
                            docId: snap.docs[0].id,
                            date: today,
                            title: diary.title || today,
                            body: diary.body || "",
                            authorLabel,
                            posterLineUserId: userId,
                            kind: "image",
                        }).catch((err) => console.error("LINE通知エラー:", err));
                    } else {
                        const docId = `${today}-line-${userId.slice(-6)}-${Date.now()}`;
                        await db.collection("diaries").doc(docId).set({
                            date: today,
                            title: today,
                            body: "",
                            author,
                            authorLabel,
                            lineUserId: userId,
                            imageUrls: [imageUrl],
                            updatedAt: admin.firestore.FieldValue.serverTimestamp(),
                        });
                        console.log(`✅ 画像日記を新規保存: ${docId} (${authorLabel})`);

                        await notifyDiaryPosted({
                            docId,
                            date: today,
                            title: today,
                            body: "",
                            authorLabel,
                            posterLineUserId: userId,
                            kind: "image",
                        }).catch((err) => console.error("LINE通知エラー:", err));
                    }
                } catch (err) {
                    console.error("画像処理エラー:", err);
                }
            }
        }

        return res.status(200).json({ ok: true });
    }
);
