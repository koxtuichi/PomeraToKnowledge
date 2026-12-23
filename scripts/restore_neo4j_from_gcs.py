"""
restore_neo4j_from_gcs.py — GCSバックアップからNeo4jを復元する

GCS上の knowledge_graph.jsonld を取得し、
Neo4j Aura Free にノード・エッジを一括インポートする。

使い方:
    pip install google-cloud-storage neo4j
    NEO4J_URI=neo4j+s://... NEO4J_USER=neo4j NEO4J_PASSWORD=... \\
    GOOGLE_CLOUD_PROJECT=pomeradriven python3 scripts/restore_neo4j_from_gcs.py
"""
import os
import json
import sys
from google.cloud import storage


# ── 設定 ──────────────────────────────────────────
GCS_BUCKET = os.getenv("GCS_BUCKET", "pomera-knowledge-data")
GCS_KEY    = "knowledge_graph.jsonld"
NEO4J_URI  = os.getenv("NEO4J_URI", "")
NEO4J_USER = os.getenv("NEO4J_USER", "neo4j")
NEO4J_PASS = os.getenv("NEO4J_PASSWORD", "")
BATCH_SIZE = 100


# ── GCSからグラフ読み込み ─────────────────────────
def load_graph_from_gcs() -> dict:
    client = storage.Client()
    bucket = client.bucket(GCS_BUCKET)
    blob   = bucket.blob(GCS_KEY)
    data   = blob.download_as_text(encoding="utf-8")
    graph  = json.loads(data)
    print(f"✅ GCSから読み込み完了: ノード{len(graph.get('nodes',[]))}件 / エッジ{len(graph.get('edges',[]))}件")
    return graph


def flatten_props(props: dict) -> dict:
    """Neo4jが受け付けないMap型プロパティを除去してフラット化する。
    プリミティブ型（str, int, float, bool）とそのリストのみ残す。
    ネストしたdictやlist-of-dictはJSON文字列に変換する。
    """
    result = {}
    for k, v in props.items():
        if v is None:
            continue
        elif isinstance(v, (str, int, float, bool)):
            result[k] = v
        elif isinstance(v, list):
            # プリミティブのリストはOK、dictを含む場合はJSON化
            if all(isinstance(x, (str, int, float, bool)) for x in v):
                result[k] = v
            else:
                result[k] = json.dumps(v, ensure_ascii=False)
        elif isinstance(v, dict):
            result[k] = json.dumps(v, ensure_ascii=False)
    return result


# ── Neo4jへのバルクインポート ─────────────────────
def clear_database(driver) -> None:
    print("🗑️  Neo4jのデータをクリア中...")
    with driver.session() as session:
        session.run("MATCH ()-[r]->() DELETE r")
        session.run("MATCH (n) DELETE n")
    print("✅ クリア完了")


def import_to_neo4j(graph: dict) -> None:
    from neo4j import GraphDatabase

    if not NEO4J_URI or not NEO4J_PASS:
        print("❌ NEO4J_URI または NEO4J_PASSWORD が未設定です。")
        sys.exit(1)

    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))

    clear_database(driver)

    nodes = graph.get("nodes", [])
    edges = graph.get("edges", [])

    # ── ノードをバッチで upsert ──
    print(f"📤 ノード {len(nodes)}件 をインポート中...")
    for i in range(0, len(nodes), BATCH_SIZE):
        batch = [flatten_props(n) for n in nodes[i:i + BATCH_SIZE]]
        with driver.session() as session:
            session.run(
                """
                UNWIND $batch AS n
                MERGE (node:Node {id: n.id})
                SET node += n
                """,
                batch=batch
            )
        print(f"   ✔ ノード {min(i + BATCH_SIZE, len(nodes))}/{len(nodes)}件")

    # ── エッジをリレーションタイプ別に upsert ──
    print(f"📤 エッジ {len(edges)}件 をインポート中...")
    edge_types = list(set(e.get("type", "関連する") for e in edges))
    for edge_type in edge_types:
        type_edges = [flatten_props(e) for e in edges if e.get("type") == edge_type]
        cypher = f"""
            UNWIND $batch AS e
            MATCH (src:Node {{id: e.source}})
            MATCH (tgt:Node {{id: e.target}})
            MERGE (src)-[r:`{edge_type}`]->(tgt)
            SET r += e
        """
        with driver.session() as session:
            try:
                session.run(cypher, batch=type_edges)
                print(f"   ✔ '{edge_type}': {len(type_edges)}件")
            except Exception as ex:
                print(f"   ⚠️ '{edge_type}' 失敗: {ex}")

    driver.close()
    print("✅ Neo4jへのインポート完了！")



def verify_import(graph: dict) -> None:
    from neo4j import GraphDatabase
    driver = GraphDatabase.driver(NEO4J_URI, auth=(NEO4J_USER, NEO4J_PASS))
    with driver.session() as session:
        node_count = session.run("MATCH (n) RETURN count(n) AS c").single()["c"]
        edge_count = session.run("MATCH ()-[r]->() RETURN count(r) AS c").single()["c"]
    driver.close()
    expected_nodes = len(graph.get("nodes", []))
    expected_edges = len(graph.get("edges", []))
    print(f"\n📊 検証結果:")
    print(f"   ノード: {node_count}/{expected_nodes}件")
    print(f"   エッジ: {edge_count}/{expected_edges}件")
    if node_count == expected_nodes:
        print("✅ ノード数一致")
    else:
        print("⚠️ ノード数に差異あり")


if __name__ == "__main__":
    graph = load_graph_from_gcs()
    import_to_neo4j(graph)
    verify_import(graph)
