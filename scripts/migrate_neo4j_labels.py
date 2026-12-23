import os
from neo4j_client import Neo4jClient

def sanitize_type(ntype: str, default: str) -> str:
    if not ntype:
        return default
    safe = "".join(c for c in ntype if c.isalnum() or c == "_")
    return safe or default

def migrate():
    client = Neo4jClient()
    
    with client._driver.session() as session:
        # Migrate Nodes
        print("🔍 노ードのラベルを修正中...")
        nodes = session.run("MATCH (n:Node) RETURN n.id AS id, n.type AS type")
        for record in nodes:
            nid = record["id"]
            ntype = record["type"]
            ntype_safe = sanitize_type(ntype, "Unknown")
            
            session.run(f"""
                MATCH (n:Node {{id: $id}})
                SET n:`{ntype_safe}`
            """, id=nid)
        print("✅ ノードのラベル修正完了")
        
        # Migrate Edges
        print("🔍 エッジのRelationship Typeを修正中...")
        edges = session.run("""
            MATCH (a:Node)-[r:RELATED_TO]->(b:Node)
            RETURN a.id AS source, b.id AS target, r.rel_type AS rel_type, properties(r) AS props
        """)
        for record in edges:
            source = record["source"]
            target = record["target"]
            rel_type = record["rel_type"]
            props = record["props"]
            
            if "rel_type" in props:
                del props["rel_type"]
                
            rel_type_safe = sanitize_type(rel_type, "RELATED_TO")
            
            # Create new edge with correct type and delete old one
            session.run(f"""
                MATCH (a:Node {{id: $source}})-[r:RELATED_TO]->(b:Node {{id: $target}})
                MERGE (a)-[r2:`{rel_type_safe}` {{source: $source, target: $target}}]->(b)
                SET r2 += $props
                DELETE r
            """, source=source, target=target, props=props)
            
        print("✅ エッジのRelationship Type修正完了")
        
    client.close()

if __name__ == "__main__":
    migrate()
