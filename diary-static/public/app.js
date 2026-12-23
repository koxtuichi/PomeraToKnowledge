/**
 * app.js
 * Firestore を使った日記閲覧ロジック。
 * 認証不要 — URLを知っていれば誰でも閲覧可能。
 */

import { initializeApp } from "https://www.gstatic.com/firebasejs/10.12.2/firebase-app.js";
import {
    getFirestore,
    collection,
    doc,
    getDocs,
    getDoc,
    query,
    orderBy,
    limit,
} from "https://www.gstatic.com/firebasejs/10.12.2/firebase-firestore.js";

// ── 初期化 ──────────────────────────────────────────────────
const app = initializeApp(window.__firebaseConfig);
const db = getFirestore(app);

// ── Firestore 読み取り ────────────────────────────────────────
export async function loadDiaries(n = 30) {
    const q = query(
        collection(db, "diaries"),
        orderBy("date", "desc"),
        limit(n)
    );
    const snap = await getDocs(q);
    return snap.docs.map((d) => ({ id: d.id, ...d.data() }));
}

export async function loadDiary(id) {
    const snap = await getDoc(doc(db, "diaries", id));
    if (!snap.exists()) return null;
    return { id: snap.id, ...snap.data() };
}

// ── 表示ユーティリティ ────────────────────────────────────────
export function authorBadgeHtml(author, authorLabel) {
    const label = authorLabel || (author === "wife" ? "妻" : "夫");
    let cls = "badge-husband";
    if (author === "wife") cls = "badge-wife";
    else if (author === "line") cls = "badge-line";
    return `<span class="author-badge ${cls}">${label}</span>`;
}

export function formatDate(dateStr) {
    if (!dateStr) return "";
    const [y, m, d] = dateStr.split("-");
    return `${y}年${parseInt(m)}月${parseInt(d)}日`;
}
