/**
 * PomeraToKnowledge — Gmail → Cloud Functions トリガー
 * 
 * 全ての処理をCloud Functionsに移行した完全版。
 * GASの役割: メール検知 → Cloud FunctionsにHTTPリクエスト
 * 
 * ■ Cloud Functions エンドポイント
 *   - process-diary:   日記 → ナレッジグラフ更新
 *   - process-blog:    ブログ草案 → 記事生成 → はてな投稿
 *   - process-story:   小説テーマ → フィクション生成 → はてな投稿
 *   - process-finance: 家計テキスト → 分析レポート生成
 *   - process-eranda:  えらんだもの → 紹介記事生成 → はてな投稿
 *   - process-secblog: セキュリティメモ → 対話形式記事生成 → はてな投稿
 *   - neo4j-keepalive: Neo4j Aura Free の休止防止
 * 
 * ■ 重複防止策（3層防御）
 *   1. LockService: 同時実行を排他制御
 *   2. 既読化を先に実行: 次のポーリングで検知されない
 *   3. メッセージID記録: 処理済みメールをスキップ
 */

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 設定
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

var CONFIG = {
    GITHUB_OWNER: 'koxtuichi',
    GITHUB_REPO: 'PomeraToKnowledge',
    GMAIL_QUERY: 'subject:POMERA is:unread newer_than:1h',
    LABEL_NAME: 'PomeraProcessed'
};

// Cloud Functions のURL
var CLOUD_FUNCTIONS_BASE = 'https://asia-northeast1-pomeradriven.cloudfunctions.net';

var CLOUD_FUNCTIONS = {
    DIARY: CLOUD_FUNCTIONS_BASE + '/process-diary',
    BLOG: CLOUD_FUNCTIONS_BASE + '/process-blog',
    STORY: CLOUD_FUNCTIONS_BASE + '/process-story',
    FINANCE: CLOUD_FUNCTIONS_BASE + '/process-finance',
    ERANDA: CLOUD_FUNCTIONS_BASE + '/process-eranda',
    SECBLOG: CLOUD_FUNCTIONS_BASE + '/process-secblog',
    CCDBLOG: CLOUD_FUNCTIONS_BASE + '/process-ccdblog',
    NEO4J_KEEPALIVE: CLOUD_FUNCTIONS_BASE + '/neo4j-keepalive'
};

var BLOG_CONFIG = {
    GMAIL_QUERY: 'subject:BLOG is:unread newer_than:1h -subject:POMERA'
};

var STORY_CONFIG = {
    GMAIL_QUERY: 'subject:STORY is:unread newer_than:1h -subject:POMERA -subject:BLOG'
};

var DIARY_CONFIG = {
    GMAIL_QUERY: 'subject:[DIARY] is:unread newer_than:1h'
};

var FINCTX_CONFIG = {
    GMAIL_QUERY: 'subject:FINCTX is:unread newer_than:24h'
};

var ERANDA_CONFIG = {
    GMAIL_QUERY: 'subject:[ERANDA] is:unread newer_than:1h'
};

var SECBLOG_CONFIG = {
    GMAIL_QUERY: 'subject:[SECBLOG] is:unread newer_than:1h'
};

var CCDBLOG_CONFIG = {
    GMAIL_QUERY: 'subject:[CCDBLOG] is:unread newer_than:1h'
};

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// ユーティリティ
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * メールの本文をプレーンテキストで取得する。
 */
function getPlainBody(message) {
    var body = message.getPlainBody();
    if (!body || body.trim().length === 0) {
        body = message.getBody();
        body = body.replace(/<br\s*\/?>/gi, '\n');
        body = body.replace(/<\/p>/gi, '\n');
        body = body.replace(/<[^>]+>/g, '');
        body = body.replace(/&nbsp;/g, ' ');
        body = body.replace(/&amp;/g, '&');
        body = body.replace(/&lt;/g, '<');
        body = body.replace(/&gt;/g, '>');
    }
    return body.trim();
}

/**
 * Cloud Functions を HTTP POST で呼ぶ。
 */
function callCloudFunction(url, payload) {
    var options = {
        method: 'post',
        contentType: 'application/json',
        payload: JSON.stringify(payload),
        muteHttpExceptions: true
    };

    try {
        var response = UrlFetchApp.fetch(url, options);
        var code = response.getResponseCode();

        if (code === 200) {
            var result = JSON.parse(response.getContentText());
            console.log('✅ Cloud Function 成功: ' + JSON.stringify(result));
            return result;
        } else {
            console.error('❌ Cloud Function エラー: ' + code + ' - ' + response.getContentText().substring(0, 300));
            return null;
        }
    } catch (e) {
        console.error('❌ Cloud Function 呼び出し失敗: ' + e.message);
        return false;
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 重複防止ユーティリティ
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function isAlreadyProcessed(messageId, category) {
    var props = PropertiesService.getScriptProperties();
    var key = 'PROCESSED_' + category;
    var raw = props.getProperty(key) || '[]';

    var processedIds;
    try {
        processedIds = JSON.parse(raw);
    } catch (e) {
        processedIds = [];
    }

    if (processedIds.indexOf(messageId) !== -1) {
        console.log('⏭️ メッセージID ' + messageId + ' は処理済み。スキップします');
        return true;
    }
    return false;
}

function markAsProcessed(messageId, category) {
    var props = PropertiesService.getScriptProperties();
    var key = 'PROCESSED_' + category;
    var raw = props.getProperty(key) || '[]';

    var processedIds;
    try {
        processedIds = JSON.parse(raw);
    } catch (e) {
        processedIds = [];
    }

    processedIds.push(messageId);
    if (processedIds.length > 20) {
        processedIds = processedIds.slice(-20);
    }

    props.setProperty(key, JSON.stringify(processedIds));
    console.log('📌 メッセージID ' + messageId + ' を処理済みとして記録');
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// POMERA日記メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkPomeraMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のPOMERAトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('📬 ' + threads.length + ' 件のPOMERAメールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();

        if (isAlreadyProcessed(msgId, 'POMERA')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (!body || body.length === 0) {
            console.error('⚠️ メール本文が空です');
            return;
        }

        var result = callCloudFunction(CLOUD_FUNCTIONS.DIARY, {
            subject: subject,
            body: body
        });

        if (result) {
            markAsProcessed(msgId, 'POMERA');
            console.log('✅ Cloud Functions で日記処理完了');

        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// [DIARY] 夫婦日記メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkDiaryMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のDIARYトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(DIARY_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('📔 ' + threads.length + ' 件の[DIARY]メールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();

        if (isAlreadyProcessed(msgId, 'DIARY')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (!body || body.length === 0) {
            console.error('⚠️ メール本文が空です');
            return;
        }

        var result = callCloudFunction(CLOUD_FUNCTIONS.DIARY, {
            subject: subject,
            body: body
        });

        if (result) {
            markAsProcessed(msgId, 'DIARY');
            console.log('✅ Cloud Functions で日記処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// BLOG メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkBlogMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のBLOGトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(BLOG_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('📝 ' + threads.length + ' 件のBLOGメールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();
        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'BLOG')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.BLOG, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'BLOG');
            console.log('✅ Cloud Functions でブログ処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// STORY メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkStoryMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のSTORYトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(STORY_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('📖 ' + threads.length + ' 件のSTORYメールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();
        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'STORY')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.STORY, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'STORY');
            console.log('✅ Cloud Functions で小説処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// FINCTX 家計コンテキスト メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkFinCtxMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のFINCTXトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(FINCTX_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('💰 ' + threads.length + ' 件のFINCTXメールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessages().length - 1];
        var msgId = msg.getId();
        var subject = msg.getSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'FINCTX')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.FINANCE, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'FINCTX');
            console.log('✅ Cloud Functions で家計処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// [ERANDA] えらんだもの メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkErandaMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のERANDAトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(ERANDA_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('🛍️ ' + threads.length + ' 件の[ERANDA]メールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();
        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'ERANDA')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.ERANDA, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'ERANDA');
            console.log('✅ Cloud Functions でえらんだもの処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// [SECBLOG] セキュリティブログ メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkSecblogMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のSECBLOGトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(SECBLOG_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('🔒 ' + threads.length + ' 件の[SECBLOG]メールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();
        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'SECBLOG')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.SECBLOG, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'SECBLOG');
            console.log('✅ Cloud Functions でセキュリティブログ処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// [CCDBLOG] CD・音楽・コンテンツ メール検知
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function checkCcdblogMail() {
    var lock = LockService.getScriptLock();
    if (!lock.tryLock(3000)) {
        console.log('⏳ 他のCCDBLOGトリガーが処理中。スキップします');
        return;
    }

    try {
        var threads = GmailApp.search(CCDBLOG_CONFIG.GMAIL_QUERY);
        if (threads.length === 0) return;

        console.log('🎵 ' + threads.length + ' 件の[CCDBLOG]メールを検出');

        var msg = threads[0].getMessages()[threads[0].getMessageCount() - 1];
        var msgId = msg.getId();
        var subject = threads[0].getFirstMessageSubject();
        var body = getPlainBody(msg);

        if (isAlreadyProcessed(msgId, 'CCDBLOG')) {
            threads.forEach(function (t) { t.markRead(); });
            return;
        }

        threads.forEach(function (t) { t.markRead(); });

        var success = callCloudFunction(CLOUD_FUNCTIONS.CCDBLOG, {
            subject: subject,
            body: body
        });

        if (success) {
            markAsProcessed(msgId, 'CCDBLOG');
            console.log('✅ Cloud Functions でCCDBLOG処理完了');
        } else {
            threads.forEach(function (t) { t.markUnread(); });
            console.error('⚠️ Cloud Functions 失敗のため未読に戻しました');
        }

    } finally {
        lock.releaseLock();
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// テスト用
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function testDiaryTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.DIARY, {
        subject: '[TEST] POMERAテスト送信',
        body: 'テスト日記です。Cloud Functionsの動作確認。'
    });
    console.log(result ? '✅ 日記テスト成功！' : '❌ 日記テスト失敗');
}

function testBlogTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.BLOG, {
        subject: '[TEST] BLOGテスト送信',
        body: 'テスト: ポメラで書くことの楽しさについて'
    });
    console.log(result ? '✅ ブログテスト成功！' : '❌ ブログテスト失敗');
}

function testStoryTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.STORY, {
        subject: '[TEST] STORYテスト送信',
        body: 'テーマ: テクノロジーと人間\nジャンル: SF\nトーン: 哲学的\n伝えたいこと: 便利さの裏にある代償'
    });
    console.log(result ? '✅ 小説テスト成功！' : '❌ 小説テスト失敗');
}

function testErandaTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.ERANDA, {
        subject: '[ERANDA] テスト送信',
        body: 'えらんだもの: 最近買ってよかったもの。コーヒーミルを新調した。以前は安いもので済ませていたが、やっぱり豆を挽きたての香りが違う。'
    });
    console.log(result ? '✅ ERANDAテスト成功！' : '❌ ERANDAテスト失敗');
}

function testSecblogTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.SECBLOG, {
        subject: '[SECBLOG] テスト送信',
        body: 'XSSについて考えた。クロスサイトスクリプティングは、Webサイトに悪意のあるスクリプトを埋め込む攻撃手法だと思う。入力値をそのままHTMLに出力するのが危険なのはわかるけど、どうやって防ぐのかまだよく理解できていない。'
    });
    console.log(result ? '✅ SECBLOGテスト成功！' : '❌ SECBLOGテスト失敗');
}

function testCcdblogTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.CCDBLOG, {
        subject: '[CCDBLOG] テスト送信',
        body: '恋しくて買ったCDが届いた。中学のころから好きだったバンドのアルバムで、和革のリマスター盤だ。若い頃に聴いていたときとは適当に適当に聴き流していたので、ちゃんと向き合って聴くのは初めてかもしれない。'
    });
    console.log(result ? '✅ CCDBLOGテスト成功！' : '❌ CCDBLOGテスト失敗');
}

function testFinanceTrigger() {
    var result = callCloudFunction(CLOUD_FUNCTIONS.FINANCE, {
        subject: '[TEST] FINCTXテスト送信',
        body: '収入: Knowbe 650000円\n副業: Saiteki 80000円\nセゾンゴールド 171412円'
    });
    console.log(result ? '✅ 家計テスト成功！' : '❌ 家計テスト失敗');
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// 処理済みID管理用ユーティリティ
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

function showProcessedIds() {
    var props = PropertiesService.getScriptProperties();
    var categories = ['POMERA', 'DIARY', 'BLOG', 'STORY', 'FINCTX', 'ERANDA', 'SECBLOG', 'CCDBLOG'];

    categories.forEach(function (cat) {
        var raw = props.getProperty('PROCESSED_' + cat) || '[]';
        console.log(cat + ': ' + raw);
    });
}

function resetProcessedIds() {
    var props = PropertiesService.getScriptProperties();
    var categories = ['POMERA', 'DIARY', 'BLOG', 'STORY', 'FINCTX', 'ERANDA', 'SECBLOG', 'CCDBLOG'];

    categories.forEach(function (cat) {
        props.deleteProperty('PROCESSED_' + cat);
        console.log('🗑️ ' + cat + ' の処理済みIDをリセットしました');
    });
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// Neo4j AuraDB Free キープアライブ
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

/**
 * Neo4j AuraDB Free は数日アクセスがないと休止するため、
 * 既存の neo4j-keepalive Cloud Function 経由で軽いクエリを実行する。
 *
 * GAS 側に Neo4j の接続情報を置かず、Secret/環境変数は Cloud Functions 側に寄せる。
 * 時間主導トリガーで1日1回実行する想定。
 */
function keepAliveNeo4j() {
    var props = PropertiesService.getScriptProperties();
    var keepAliveUrl = props.getProperty('NEO4J_KEEPALIVE_URL') || CLOUD_FUNCTIONS.NEO4J_KEEPALIVE;
    var options = {
        method: 'post',
        contentType: 'application/json',
        payload: JSON.stringify({
            source: 'gas-keepalive',
            requestedAt: new Date().toISOString()
        }),
        muteHttpExceptions: true
    };

    try {
        var response = UrlFetchApp.fetch(keepAliveUrl, options);
        var code = response.getResponseCode();
        if (code === 200) {
            console.log('✅ Neo4j キープアライブ成功 (' + new Date().toISOString() + ')');
        } else {
            console.error('⚠️ Neo4j キープアライブ失敗: ' + code + ' - ' + response.getContentText().substring(0, 200));
        }
    } catch (e) {
        console.error('❌ Neo4j キープアライブ エラー: ' + e.message);
    }
}

function testKeepAliveNeo4j() {
    keepAliveNeo4j();
}

function installNeo4jKeepAliveTrigger() {
    var existing = ScriptApp.getProjectTriggers().filter(function(trigger) {
        return trigger.getHandlerFunction() === 'keepAliveNeo4j';
    });

    if (existing.length > 0) {
        console.log('ℹ️ keepAliveNeo4j の時間主導トリガーは既に存在します');
        return;
    }

    ScriptApp.newTrigger('keepAliveNeo4j')
        .timeBased()
        .everyDays(1)
        .atHour(9)
        .create();

    console.log('✅ keepAliveNeo4j の1日1回トリガーを作成しました');
}
