#!/usr/bin/env python3
"""
Export a Neo4j-backed knowledge graph into a Phaser dashboard data file.

This script intentionally does not read knowledge_graph.jsonld. It connects to
Neo4j, queries the current graph, and writes game_dashboard_data.js for the
browser prototype.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DEFAULT_OUTPUT = ROOT_DIR / "game_dashboard_data.js"
CONTEXTS = ["private", "knowbe", "saiteki", "shared"]


def _load_env() -> None:
    try:
        from dotenv import load_dotenv

        load_dotenv(ROOT_DIR / ".env")
    except Exception:
        env_path = ROOT_DIR / ".env"
        if not env_path.exists():
            return
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))

    yaml_path = ROOT_DIR / ".env.yaml"
    if yaml_path.exists():
        for line in yaml_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or ":" not in line:
                continue
            key, _, value = line.partition(":")
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def _parse_jsonish(value: Any) -> Any:
    if not isinstance(value, str):
        return value
    text = value.strip()
    if not text or text[0] not in "[{":
        return value
    try:
        return json.loads(text)
    except Exception:
        return value


def _normalize_node(raw: dict[str, Any]) -> dict[str, Any]:
    node = {key: _parse_jsonish(value) for key, value in raw.items()}
    node.setdefault("id", "")
    node.setdefault("label", node.get("id", ""))
    node.setdefault("type", "Unknown")
    node.setdefault("context", "shared")
    if node.get("context") not in CONTEXTS:
        node["context"] = "shared"
    return node


def _load_graph_from_neo4j() -> dict[str, Any]:
    _load_env()
    sys.path.insert(0, str(SCRIPT_DIR))
    from neo4j_client import Neo4jClient

    with Neo4jClient() as client:
        graph = client.export_graph()
    return graph


def _number(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def _date_score(value: Any) -> float:
    if not isinstance(value, str) or len(value) < 10:
        return 0.0
    try:
        dt = datetime.fromisoformat(value[:10])
    except ValueError:
        return 0.0
    now = datetime.now()
    days = max((now - dt).days, 0)
    return max(0.0, 2.0 - math.log(days + 1, 10))


def _history_count(node: dict[str, Any]) -> int:
    history = node.get("update_history")
    if isinstance(history, list):
        return len(history)
    return 0


def _node_score(node: dict[str, Any]) -> float:
    ntype = node.get("type", "")
    status = node.get("status", "")
    weight = _number(node.get("weight"), 1.0)
    active_sentiment = _number(node.get("active_sentiment"), _number(node.get("sentiment"), 0.0))
    gravity = _number(node.get("gravity"), 0.0)

    type_bonus = {
        "課題": 2.8,
        "タスク": 2.4,
        "感情": 2.0,
        "知見": 1.8,
        "解決策": 1.6,
        "結果": 1.4,
        "日記": 1.2,
        "人物": 1.0,
    }.get(ntype, 0.8)

    status_bonus = {
        "未解決": 2.4,
        "改善中": 2.0,
        "進行中": 1.8,
        "未着手": 1.5,
        "保留": 0.8,
        "完了": 0.4,
        "解決済": 0.3,
    }.get(status, 0.0)

    return (
        type_bonus
        + status_bonus
        + min(weight, 4.0)
        + abs(active_sentiment) * 1.8
        + min(gravity, 3.0)
        + min(_history_count(node) * 0.35, 2.0)
        + _date_score(node.get("date"))
    )


def _hash_int(text: str) -> int:
    return int(hashlib.sha1(text.encode("utf-8")).hexdigest()[:12], 16)


def _area_definitions() -> list[dict[str, Any]]:
    return [
        {
            "id": "private",
            "label": "プライベート",
            "theme": "home",
            "origin": {"x": 2, "y": 2},
            "size": {"w": 18, "h": 14},
            "color": "#6abf69",
        },
        {
            "id": "knowbe",
            "label": "Knowbe",
            "theme": "workshop",
            "origin": {"x": 24, "y": 2},
            "size": {"w": 18, "h": 14},
            "color": "#5b9bd5",
        },
        {
            "id": "saiteki",
            "label": "Saiteki",
            "theme": "tower",
            "origin": {"x": 2, "y": 20},
            "size": {"w": 18, "h": 14},
            "color": "#b084cc",
        },
        {
            "id": "shared",
            "label": "共有",
            "theme": "plaza",
            "origin": {"x": 24, "y": 20},
            "size": {"w": 18, "h": 14},
            "color": "#d3a44d",
        },
    ]


def _sprite_for(node: dict[str, Any]) -> str:
    ntype = node.get("type")
    status = node.get("status", "")
    if ntype == "日記":
        return "diary"
    if ntype == "課題":
        return "cave" if status not in ("解決済", "完了") else "flag"
    if ntype == "タスク":
        return "board" if status not in ("完了", "解決済") else "flag"
    if ntype == "感情":
        sentiment = _number(node.get("active_sentiment"), _number(node.get("sentiment"), 0.0))
        return "flame" if sentiment >= 0 else "mist"
    if ntype == "知見":
        return "crystal"
    if ntype == "解決策":
        return "bridge"
    if ntype == "結果":
        return "flower"
    if ntype == "人物":
        return "person"
    return "stone"


def _place_nodes(nodes: list[dict[str, Any]]) -> list[dict[str, Any]]:
    area_map = {area["id"]: area for area in _area_definitions()}
    placed: list[dict[str, Any]] = []
    used: set[tuple[int, int]] = set()

    for node in nodes:
        area = area_map.get(node.get("context"), area_map["shared"])
        origin = area["origin"]
        size = area["size"]
        seed = _hash_int(node["id"])
        max_cells = max(size["w"] * size["h"], 1)

        for offset in range(max_cells):
            slot = (seed + offset * 7) % max_cells
            x = origin["x"] + slot % size["w"]
            y = origin["y"] + slot // size["w"]
            if (x, y) not in used:
                used.add((x, y))
                break
        else:
            x, y = origin["x"], origin["y"]

        item = {
            "id": node.get("id"),
            "label": node.get("label") or node.get("id"),
            "type": node.get("type", "Unknown"),
            "context": node.get("context", "shared"),
            "detail": node.get("current_state") or node.get("detail") or "",
            "status": node.get("status", ""),
            "date": node.get("date", ""),
            "weight": round(_number(node.get("weight"), 1.0), 3),
            "sentiment": round(_number(node.get("sentiment"), 0.0), 3),
            "activeSentiment": round(
                _number(node.get("active_sentiment"), _number(node.get("sentiment"), 0.0)),
                3,
            ),
            "gravity": round(_number(node.get("gravity"), 0.0), 3),
            "historyCount": _history_count(node),
            "score": round(_node_score(node), 3),
            "sprite": _sprite_for(node),
            "position": {"x": x, "y": y},
        }
        placed.append(item)

    return placed


def _select_nodes(graph: dict[str, Any], limit: int) -> list[dict[str, Any]]:
    raw_nodes = [_normalize_node(n) for n in graph.get("nodes", []) if n.get("id")]
    sorted_nodes = sorted(raw_nodes, key=_node_score, reverse=True)

    selected: dict[str, dict[str, Any]] = {}
    for node in sorted_nodes[:limit]:
        selected[node["id"]] = node

    # Keep the most recent diaries visible even if their score is modest.
    diaries = sorted(
        [n for n in raw_nodes if n.get("type") == "日記" and n.get("date")],
        key=lambda n: n.get("date", ""),
        reverse=True,
    )
    for node in diaries[:8]:
        selected.setdefault(node["id"], node)

    return sorted(selected.values(), key=_node_score, reverse=True)[:limit]


def _select_edges(graph: dict[str, Any], selected_ids: set[str], limit: int) -> list[dict[str, Any]]:
    edges: list[dict[str, Any]] = []
    for raw in graph.get("edges", []):
        source = raw.get("source")
        target = raw.get("target")
        if source not in selected_ids or target not in selected_ids:
            continue
        weight = _number(raw.get("weight"), 1.0)
        edges.append(
            {
                "source": source,
                "target": target,
                "type": raw.get("type", raw.get("rel_type", "関連する")),
                "label": raw.get("label", ""),
                "weight": round(weight, 3),
            }
        )

    edges.sort(key=lambda edge: edge["weight"], reverse=True)
    return edges[:limit]


def _stats(nodes: list[dict[str, Any]], edges: list[dict[str, Any]], source_graph: dict[str, Any]) -> dict[str, Any]:
    by_type: dict[str, int] = {}
    by_context: dict[str, int] = {}
    open_items = 0
    strong_emotions = 0

    for node in nodes:
        by_type[node["type"]] = by_type.get(node["type"], 0) + 1
        by_context[node["context"]] = by_context.get(node["context"], 0) + 1
        if node.get("status") in ("未解決", "改善中", "進行中", "未着手"):
            open_items += 1
        if node.get("type") == "感情" and abs(node.get("activeSentiment", 0)) >= 0.5:
            strong_emotions += 1

    return {
        "visibleNodes": len(nodes),
        "visibleEdges": len(edges),
        "sourceNodes": len(source_graph.get("nodes", [])),
        "sourceEdges": len(source_graph.get("edges", [])),
        "openItems": open_items,
        "strongEmotions": strong_emotions,
        "byType": by_type,
        "byContext": by_context,
    }


def build_dashboard_data(limit_nodes: int, limit_edges: int) -> dict[str, Any]:
    graph = _load_graph_from_neo4j()
    selected = _select_nodes(graph, limit_nodes)
    placed = _place_nodes(selected)
    selected_ids = {node["id"] for node in placed}
    edges = _select_edges(graph, selected_ids, limit_edges)

    return {
        "source": "neo4j",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "areas": _area_definitions(),
        "nodes": placed,
        "edges": edges,
        "stats": _stats(placed, edges, graph),
    }


def write_js(data: dict[str, Any], output: Path) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    output.write_text(
        "// Generated by scripts/export_neo4j_game_dashboard.py\n"
        "// Source: Neo4j. This file does not read knowledge_graph.jsonld.\n"
        f"window.GAME_DASHBOARD_DATA = {payload};\n",
        encoding="utf-8",
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Export Neo4j data for game_dashboard.html")
    parser.add_argument("--output", default=str(DEFAULT_OUTPUT), help="Output JS path")
    parser.add_argument("--limit-nodes", type=int, default=72, help="Visible node limit")
    parser.add_argument("--limit-edges", type=int, default=140, help="Visible edge limit")
    args = parser.parse_args()

    data = build_dashboard_data(args.limit_nodes, args.limit_edges)
    output = Path(args.output)
    write_js(data, output)

    stats = data["stats"]
    print(
        "wrote {path}: {visibleNodes} nodes / {visibleEdges} edges "
        "from Neo4j source {sourceNodes} nodes / {sourceEdges} edges".format(
            path=output,
            **stats,
        )
    )


if __name__ == "__main__":
    main()
