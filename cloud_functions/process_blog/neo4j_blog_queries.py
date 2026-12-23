import os
from neo4j import GraphDatabase

class Neo4jBlogContextClient:
    def __init__(self):
        uri = os.environ.get("NEO4J_URI")
        user = os.environ.get("NEO4J_USERNAME")
        password = os.environ.get("NEO4J_PASSWORD")
        if not all([uri, user, password]):
            raise ValueError("Neo4j環境変数 (NEO4J_URI, NEO4J_USERNAME, NEO4J_PASSWORD) が設定されていません。")
            
        self.driver = GraphDatabase.driver(uri, auth=(user, password))

    def close(self):
        self.driver.close()

    def get_recent_nodes(self, node_types: list, limit: int = 10):
        """指定されたノードタイプの直近に更新されたノードを取得する。
        update_historyが存在する場合は最後の日付、なければdateまたはlast_seenを見る。
        """
        # NodeタイプリストをCypherのIN句などで使える形にするには、UNWINDかWHERE INを使います。
        types_clause = " OR ".join([f"n.type = '{t}'" for t in node_types])
        
        query = f"""
        MATCH (n)
        WHERE {types_clause}
        WITH n,
             CASE
               WHEN n.date IS NOT NULL THEN n.date
               WHEN n.last_seen IS NOT NULL THEN n.last_seen
               ELSE '1970-01-01'
             END AS updated_at
        ORDER BY updated_at DESC
        LIMIT $limit
        RETURN n.type AS type, n.id AS id, coalesce(n.current_state, n.detail, '') AS detail, n.sentiment AS sentiment, updated_at
        """
        
        database = os.environ.get("NEO4J_USERNAME", "neo4j")
        records, _, _ = self.driver.execute_query(
            query,
            limit=limit,
            database_=database
        )
        return [dict(r) for r in records]

    def extract_blog_context(self) -> str:
        """ブログ記事執筆のためのコンテキスト文字列を生成する。"""
        context = "### 筆者の最近の関心事（記事に深みを持たせるための背景情報）\n"
        
        # 1. 課題と解決のプロセス
        process_nodes = self.get_recent_nodes(["課題", "解決策", "結果", "感想"], limit=10)
        if process_nodes:
            context += "\n**最近のプロセス（課題・解決策・感想など）:**\n"
            for n in process_nodes:
                detail_text = n['detail'][:100] + "..." if len(n['detail']) > 100 else n['detail']
                context += f"- [{n['type']}] {n['id']}: {detail_text} (更新: {n['updated_at']})\n"

        # 2. 最近の気づき (知見)
        insight_nodes = self.get_recent_nodes(["知見"], limit=8)
        if insight_nodes:
            context += "\n**最近の気づき:**\n"
            for n in insight_nodes:
                detail_text = n['detail'][:80] + "..." if len(n['detail']) > 80 else n['detail']
                context += f"- {n['id']}: {detail_text}\n"

        # 3. 最近の感情傾向
        emotion_nodes = self.get_recent_nodes(["感情"], limit=5)
        if emotion_nodes:
            context += "\n**最近の感情傾向:**\n"
            for n in emotion_nodes:
                sentiment = n.get('sentiment', 0)
                tone = "ポジティブ" if sentiment > 0 else "ネガティブ" if sentiment < 0 else "ニュートラル"
                context += f"- {n['id']}（{tone}）\n"

        # 4. 最近取り組んでいること (タスク)
        task_nodes = self.get_recent_nodes(["タスク"], limit=5)
        if task_nodes:
            context += "\n**最近取り組んでいること:**\n"
            for n in task_nodes:
                context += f"- {n['id']}\n"

        return context
