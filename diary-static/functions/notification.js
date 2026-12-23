const https = require("https");

function compactText(text, maxLength = 80) {
    const value = String(text || "").replace(/\s+/g, " ").trim();
    if (value.length <= maxLength) return value;
    return `${value.slice(0, maxLength - 1)}…`;
}

function parseCsvEnv(value) {
    return String(value || "")
        .split(",")
        .map((id) => id.trim())
        .filter(Boolean);
}

function getLineNotificationRecipients() {
    const explicitRecipients = parseCsvEnv(process.env.LINE_NOTIFY_USER_IDS);
    const defaultRecipients = [
        process.env.LINE_WIFE_USER_ID,
        process.env.LINE_HUSBAND_USER_ID,
    ].filter(Boolean);

    const recipients = explicitRecipients.length > 0
        ? explicitRecipients
        : defaultRecipients;

    return [...new Set(recipients)].filter(Boolean);
}

function buildDiaryNotificationText({ docId, date, authorLabel, title, body, kind }) {
    const summary = compactText(body) || (kind === "image" ? "画像が追加されました" : title || date);

    return [
        `${authorLabel || "誰か"}さんが日記を投稿しました`,
        summary,
    ].filter(Boolean).join("\n");
}

function pushLineTextMessage(accessToken, to, text) {
    return new Promise((resolve, reject) => {
        const body = JSON.stringify({
            to,
            messages: [{ type: "text", text }],
        });

        const req = https.request({
            hostname: "api.line.me",
            path: "/v2/bot/message/push",
            method: "POST",
            headers: {
                Authorization: `Bearer ${accessToken}`,
                "Content-Type": "application/json",
                "Content-Length": Buffer.byteLength(body),
            },
        }, (res) => {
            let data = "";
            res.on("data", (chunk) => { data += chunk; });
            res.on("end", () => {
                if (res.statusCode >= 200 && res.statusCode < 300) {
                    resolve();
                    return;
                }

                reject(new Error(`LINE push failed: ${res.statusCode} ${data}`));
            });
        });

        req.on("error", reject);
        req.write(body);
        req.end();
    });
}

async function notifyDiaryPosted(entry) {
    const accessToken = process.env.LINE_CHANNEL_ACCESS_TOKEN;
    if (!accessToken) {
        console.warn("LINE_CHANNEL_ACCESS_TOKEN が未設定のため通知をスキップしました");
        return;
    }

    const recipients = getLineNotificationRecipients();
    if (recipients.length === 0) {
        console.warn("通知先 LINE userId が未設定のため通知をスキップしました");
        return;
    }

    const text = buildDiaryNotificationText(entry);
    await Promise.all(recipients.map((to) => pushLineTextMessage(accessToken, to, text)));
    console.log(`LINE通知を送信しました: docId=${entry.docId} recipients=${recipients.length}`);
}

module.exports = {
    notifyDiaryPosted,
};
