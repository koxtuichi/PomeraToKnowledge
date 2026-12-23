import os
import functions_framework
from neo4j import GraphDatabase

@functions_framework.http
def neo4j_keepalive(request):
    """Neo4j Aura Freeのインスタンス休止を防ぐためのPing用Cloud Function。
    Cloud Scheduler等から定期的に呼び出されることを想定。
    """
    uri = os.environ.get("NEO4J_URI")
    user = os.environ.get("NEO4J_USERNAME")
    password = os.environ.get("NEO4J_PASSWORD")
    database = os.environ.get("NEO4J_DATABASE", "").strip()

    if not all([uri, user, password]):
        print("Error: Neo4j credentials are not correctly configured.")
        return ("Neo4j credentials are not set", 500)

    try:
        driver = GraphDatabase.driver(uri, auth=(user, password))
        
        # 非常に軽量なクエリを実行して接続を確認
        query = "RETURN 1 AS is_alive"
        if database:
            records, _, _ = driver.execute_query(query, database_=database)
        else:
            records, _, _ = driver.execute_query(query)
        
        is_alive = False
        if records and len(records) > 0:
            is_alive = records[0]["is_alive"] == 1
            
        driver.close()
        
        if is_alive:
            print("Neo4j keepalive ping successful.")
            return ("OK", 200)
        else:
            print("Neo4j returned unexpected result.")
            return ("Unexpected result", 500)

    except Exception as e:
        print(f"Error connecting to Neo4j: {e}")
        return (f"Error: {str(e)}", 500)
