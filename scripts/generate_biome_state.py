#!/usr/bin/env python3
"""Generate an ecological biome state from Pomera diary analysis reports."""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


SCRIPT_DIR = Path(__file__).resolve().parent
ROOT_DIR = SCRIPT_DIR.parent
DEFAULT_OUTPUT_JSON = ROOT_DIR / "biome_state.json"
DEFAULT_OUTPUT_JS = ROOT_DIR / "biome_state.js"

MAP_DEFINITION = {
    "id": "world",
    "label": "Pomera Biome",
    "origin": {"x": 0, "y": 0},
    "size": {"w": 72, "h": 72},
}

AREA_DEFINITIONS = [MAP_DEFINITION]
BASE_MAP_SIZE = {"w": 128, "h": 128}

SEVERITY_WEIGHTS = {
    "高": 3.0,
    "中": 2.0,
    "低": 1.0,
    "high": 3.0,
    "medium": 2.0,
    "low": 1.0,
}

TOPIC_TERMS = {
    "family": ["家族", "妻", "沙也香", "蒼馬", "育児", "保育園", "むぎ", "散歩", "ペット"],
    "creative": ["絵", "描", "YouTube", "動画", "ブログ", "創作", "物語", "配信", "モンスター"],
    "work": ["仕事", "業務", "MTG", "会議", "社内", "資料", "フロー", "チーム", "タスク"],
    "health": ["疲労", "眠気", "睡眠", "休息", "首", "痛み", "鍼", "凝り", "リフレッシュ"],
    "finance": ["確定申告", "税", "カード", "請求", "支出", "給与", "手取り", "納税"],
    "learning": ["知見", "学習", "整理", "理解", "問い", "研究", "読書", "資料"],
}

SIGNAL_TERMS = {
    "stress": ["不安", "ストレス", "重圧", "圧迫", "怖", "恐怖", "焦", "心配", "負担", "罪悪感", "もや"],
    "recovery": ["休息", "睡眠", "寝る", "リフレッシュ", "回復", "安心", "充足", "笑", "散歩", "納得"],
    "fatigue": ["疲", "眠気", "痛み", "寝違え", "首", "肩", "凝り", "体調", "しんど", "つら"],
    "uncertainty": ["不透明", "不確実", "不明確", "未確定", "わからない", "分からない", "迷い", "漠然"],
    "maintenance": ["整理", "更新", "確認", "郵送", "運用", "掃除", "メンテナンス", "家計", "資料", "定着"],
}

CONSTRAINT_TYPES = {
    "emotional": ["感情", "心理", "不安", "恐怖", "負い目", "罪悪感", "モチベーション"],
    "physical": ["物理", "身体", "疲労", "眠気", "痛み", "首", "体調", "健康"],
    "time": ["時間", "稼働", "スケジュール", "両立"],
    "technical": ["技術", "設計", "実装", "要件", "仕様"],
    "resource": ["リソース", "お金", "税", "支出", "費用", "給与"],
    "social": ["組織", "チーム", "コミュニケーション", "相談", "周知"],
}

BIOME_CATALOG = {
    "hearth_grove": {
        "label": "炉辺の照葉森",
        "summary": "家族や日常の手入れが水分となり、低い木々と花が密に育つ温かな森。",
        "terrain": ["forest_floor", "garden_soil", "moss_path", "flower_meadow"],
        "flora": ["低木", "花群落", "果樹", "苔の小径"],
        "fauna": ["小鳥", "羽虫", "家のそばに寄る小動物"],
        "landforms": ["小さな畑", "焚き火跡", "丸石の休憩地"],
        "palette": ["#3f6f3a", "#8fbf66", "#d8a64f", "#e9d7a6", "#7d4f2a"],
        "ambient": ["leaf_sway", "warm_firefly", "soft_breeze"],
    },
    "mist_wetland": {
        "label": "内省の霧湿地",
        "summary": "不安や不透明さが霧になり、足元に湿った草地と浅い水路を作る湿地帯。",
        "terrain": ["wetland", "shadow_moss", "mudflat", "still_pool"],
        "flora": ["葦", "水草", "白い小花", "湿地苔"],
        "fauna": ["水辺の虫", "夜に鳴く小さな生き物"],
        "landforms": ["霧の溜まり", "浅い沼", "沈んだ石道"],
        "palette": ["#3f5f59", "#7ca7a0", "#c9d9c9", "#5a6458", "#d9e7e2"],
        "ambient": ["rolling_mist", "slow_ripple", "dim_glow"],
    },
    "crystal_ridge": {
        "label": "結晶の高地",
        "summary": "気づきや言語化が鉱脈となり、透明な結晶が尾根に沿って育つ高地。",
        "terrain": ["crystal_gravel", "rocky_slope", "clear_ridge", "thin_grass"],
        "flora": ["高山草", "白い花", "乾いた苔"],
        "fauna": ["高地を渡る鳥", "鉱脈に集まる光虫"],
        "landforms": ["結晶脈", "見晴らし台", "澄んだ泉"],
        "palette": ["#415b6f", "#77b7d5", "#bde8f0", "#d7c98a", "#5d6d7a"],
        "ambient": ["crystal_pulse", "thin_wind", "sparkle"],
    },
    "gravity_highlands": {
        "label": "重力の岩稜",
        "summary": "未解決の課題や疲労が地殻を押し上げ、岩場と洞窟が連なる荒い高地。",
        "terrain": ["rocky_slope", "basalt", "dry_scrub", "cave_mouth"],
        "flora": ["乾いた低木", "岩苔", "耐寒草"],
        "fauna": ["岩場を渡る小動物", "洞窟に住む夜行性の生き物"],
        "landforms": ["重い岩塊", "洞窟", "崩れた坂道"],
        "palette": ["#343834", "#6d6e62", "#9c875d", "#c2a86a", "#2e3b38"],
        "ambient": ["dust_wind", "falling_pebble", "low_hum"],
    },
    "ember_steppe": {
        "label": "熾火の草原",
        "summary": "創作や前進の熱量が風に乗り、短い草と火の花が広がる乾いた草原。",
        "terrain": ["ember_grass", "dry_grass", "warm_soil", "open_path"],
        "flora": ["火色の草", "乾いた花", "種を飛ばす草本"],
        "fauna": ["草地の虫", "風に乗る小鳥"],
        "landforms": ["焚き火の輪", "風の道", "小さな丘"],
        "palette": ["#8a5a2b", "#c5863c", "#e0b35f", "#684331", "#9e6f3b"],
        "ambient": ["grass_wave", "ember_glow", "fast_cloud"],
    },
    "bloom_meadow": {
        "label": "花暦の草原",
        "summary": "継続量と達成感が養分となり、花が季節のように増えていく明るい草原。",
        "terrain": ["flower_meadow", "soft_grass", "garden_soil", "clear_stream"],
        "flora": ["野花", "若木", "実りの草", "小さな畑"],
        "fauna": ["花に集まる虫", "草地の小鳥"],
        "landforms": ["花畑", "小川", "開けた丘"],
        "palette": ["#5f8d55", "#d9b85f", "#e7dba0", "#b75f67", "#6aa4a5"],
        "ambient": ["flower_bob", "pollinator_drift", "sun_fleck"],
    },
    "diary_mosaic": {
        "label": "日記の混交林",
        "summary": "仕事、家族、創作、身体感覚がまだ一つに固まりきらず、複数の植生がまだらに共存する森。",
        "terrain": ["soft_grass", "moss_path", "garden_soil", "thin_grass"],
        "flora": ["混交樹", "低木", "草花", "若い芽"],
        "fauna": ["森の小鳥", "地表の虫"],
        "landforms": ["分岐路", "小さな広場", "記録石"],
        "palette": ["#4f7a49", "#91784f", "#c6b274", "#5f7f8a", "#d6c292"],
        "ambient": ["light_wind", "soft_glow", "page_rustle"],
    },
}


def clamp(value: float, low: float = 0.0, high: float = 100.0) -> float:
    return max(low, min(high, value))


def rounded(value: float) -> float:
    return round(clamp(value), 3)


def saturating(value: float, scale: float) -> float:
    if scale <= 0:
        return 0.0
    return 100.0 * (1.0 - math.exp(-max(value, 0.0) / scale))


def number(value: Any, default: float = 0.0) -> float:
    try:
        if value is None:
            return default
        return float(value)
    except (TypeError, ValueError):
        return default


def compact_date(value: str) -> str:
    return value.replace("-", "")


def relative(path: Path) -> str:
    try:
        return str(path.relative_to(ROOT_DIR))
    except ValueError:
        return str(path)


def hash_float(*parts: Any) -> float:
    text = "|".join(str(part) for part in parts)
    raw = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return int(raw, 16) / float(0xFFFFFFFFFFFF)


def hash_id(*parts: Any) -> str:
    text = "|".join(str(part) for part in parts)
    return hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]


def map_x(value: float) -> float:
    return value * (MAP_DEFINITION["size"]["w"] - 1) / (BASE_MAP_SIZE["w"] - 1)


def map_y(value: float) -> float:
    return value * (MAP_DEFINITION["size"]["h"] - 1) / (BASE_MAP_SIZE["h"] - 1)


def map_len(value: float) -> float:
    sx = (MAP_DEFINITION["size"]["w"] - 1) / (BASE_MAP_SIZE["w"] - 1)
    sy = (MAP_DEFINITION["size"]["h"] - 1) / (BASE_MAP_SIZE["h"] - 1)
    return value * (sx + sy) / 2.0


def map_point(x: float, y: float) -> dict[str, float]:
    return {"x": round(map_x(x), 2), "y": round(map_y(y), 2)}


def gaussian2d(nx: float, ny: float, cx: float, cy: float, sx: float, sy: float) -> float:
    sx = max(sx, 0.001)
    sy = max(sy, 0.001)
    return math.exp(-(((nx - cx) ** 2) / (2 * sx * sx) + ((ny - cy) ** 2) / (2 * sy * sy)))


def distance_to_segment(px: float, py: float, ax: float, ay: float, bx: float, by: float) -> float:
    vx = bx - ax
    vy = by - ay
    length_sq = vx * vx + vy * vy
    if length_sq <= 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * vx + (py - ay) * vy) / length_sq))
    cx = ax + vx * t
    cy = ay + vy * t
    return math.hypot(px - cx, py - cy)


def distance_to_polyline(px: float, py: float, points: list[dict[str, float]]) -> float:
    if len(points) < 2:
        return 999.0
    return min(
        distance_to_segment(px, py, a["x"], a["y"], b["x"], b["y"])
        for a, b in zip(points, points[1:])
    )


def sample_polyline(points: list[dict[str, float]], step: float = 3.0) -> list[dict[str, float]]:
    samples: list[dict[str, float]] = []
    if not points:
        return samples
    for a, b in zip(points, points[1:]):
        length = max(math.hypot(b["x"] - a["x"], b["y"] - a["y"]), 1.0)
        count = max(int(length / step), 1)
        for index in range(count):
            t = index / count
            samples.append({"x": a["x"] + (b["x"] - a["x"]) * t, "y": a["y"] + (b["y"] - a["y"]) * t})
    samples.append(points[-1])
    return samples


def nearest_point(px: float, py: float, points: list[dict[str, float]]) -> dict[str, float]:
    if not points:
        return {"x": px, "y": py}
    return min(points, key=lambda point: math.hypot(point["x"] - px, point["y"] - py))


def walk_strings(value: Any) -> list[str]:
    if isinstance(value, str):
        return [value]
    if isinstance(value, list):
        items: list[str] = []
        for item in value:
            items.extend(walk_strings(item))
        return items
    if isinstance(value, dict):
        items = []
        for item in value.values():
            items.extend(walk_strings(item))
        return items
    return []


def extract_first_json_object(text: str) -> dict[str, Any]:
    decoder = json.JSONDecoder()
    for match in re.finditer(r"\{", text):
        try:
            value, _ = decoder.raw_decode(text[match.start() :])
        except json.JSONDecodeError:
            continue
        if isinstance(value, dict):
            return value
    raise ValueError("JSON object not found")


def infer_date(path: Path, payload: dict[str, Any]) -> str:
    match = re.search(r"(20\d{6})", path.name)
    if match:
        raw = match.group(1)
        return f"{raw[:4]}-{raw[4:6]}-{raw[6:8]}"

    for item in payload.get("upcoming_schedule", []):
        if isinstance(item, dict) and isinstance(item.get("date"), str):
            return item["date"][:10]
    return ""


def resolve_report_paths(report_glob: str, explicit_reports: list[str], include_daily_report: bool) -> list[Path]:
    paths: list[Path] = []
    paths.extend(sorted(ROOT_DIR.glob(report_glob)))
    paths.extend(Path(path) if Path(path).is_absolute() else ROOT_DIR / path for path in explicit_reports)
    if include_daily_report:
        paths.append(ROOT_DIR / "daily_report.md")

    seen: set[Path] = set()
    result: list[Path] = []
    for path in paths:
        path = path.resolve()
        if path in seen or not path.exists():
            continue
        seen.add(path)
        result.append(path)
    return result


def load_diary_stats(diary_dir: Path, date: str) -> dict[str, Any]:
    if not date:
        return {"entryCount": 0, "characterCount": 0, "files": []}
    prefix = compact_date(date)
    files = sorted(diary_dir.glob(f"{prefix}_*.txt"))
    seen_hashes: set[str] = set()
    character_count = 0
    kept_files: list[str] = []
    for path in files:
        text = path.read_text(encoding="utf-8", errors="ignore")
        digest = hashlib.sha1(text.encode("utf-8")).hexdigest()
        if digest in seen_hashes:
            continue
        seen_hashes.add(digest)
        character_count += len(text)
        kept_files.append(relative(path))
    return {"entryCount": len(kept_files), "characterCount": character_count, "files": kept_files}


def load_reports(paths: list[Path], diary_dir: Path) -> list[dict[str, Any]]:
    reports: list[dict[str, Any]] = []
    for path in paths:
        text = path.read_text(encoding="utf-8")
        payload = extract_first_json_object(text)
        date = infer_date(path, payload)
        reports.append(
            {
                "date": date,
                "path": relative(path),
                "payload": payload,
                "diary": load_diary_stats(diary_dir, date),
            }
        )
    reports.sort(key=lambda item: item["date"] or item["path"])
    return reports


def severity_weight(value: Any) -> float:
    if isinstance(value, str):
        return SEVERITY_WEIGHTS.get(value.strip(), 1.5)
    return 1.5


def classify_constraint(item: dict[str, Any]) -> str:
    text = " ".join(str(item.get(key, "")) for key in ("name", "label", "type", "constraint_type", "detail"))
    for ctype, terms in CONSTRAINT_TYPES.items():
        if any(term in text for term in terms):
            return ctype
    return "other"


def report_metrics(report: dict[str, Any]) -> dict[str, Any]:
    payload = report["payload"]
    text_blob = "\n".join(walk_strings(payload))
    emotions = payload.get("emotion_flow") if isinstance(payload.get("emotion_flow"), list) else []
    sentiments = [number(item.get("sentiment")) for item in emotions if isinstance(item, dict)]

    gravity_items = payload.get("gravity_map") if isinstance(payload.get("gravity_map"), list) else []
    constraint_weight = 0.0
    constraint_count = 0
    constraint_type_hits = {key: 0.0 for key in [*CONSTRAINT_TYPES.keys(), "other"]}
    energy_count = 0
    task_count = len(gravity_items)
    for item in gravity_items:
        if not isinstance(item, dict):
            continue
        constraints = item.get("constraints") if isinstance(item.get("constraints"), list) else []
        for constraint in constraints:
            if isinstance(constraint, dict):
                weight = severity_weight(constraint.get("severity"))
                constraint_weight += weight
                constraint_type_hits[classify_constraint(constraint)] += weight
                constraint_count += 1
        energy_sources = item.get("energy_sources") if isinstance(item.get("energy_sources"), list) else []
        energy_count += len(energy_sources)

    context_counts: dict[str, dict[str, float]] = {}
    for context in ("knowbe", "saiteki"):
        data = payload.get(context) if isinstance(payload.get(context), dict) else {}
        context_constraints = data.get("constraints") if isinstance(data.get("constraints"), list) else []
        context_tasks = data.get("tasks") if isinstance(data.get("tasks"), list) else []
        context_insights = data.get("insights") if isinstance(data.get("insights"), list) else []
        context_weight = sum(severity_weight(item.get("severity")) for item in context_constraints if isinstance(item, dict))
        for constraint in context_constraints:
            if isinstance(constraint, dict):
                constraint_type_hits[classify_constraint(constraint)] += severity_weight(constraint.get("severity"))
        context_counts[context] = {
            "constraints": float(len(context_constraints)),
            "constraintWeight": context_weight,
            "tasks": float(len(context_tasks)),
            "insights": float(len(context_insights)),
        }
        constraint_count += len(context_constraints)
        constraint_weight += context_weight
        task_count += len(context_tasks)

    family = payload.get("family_digest") if isinstance(payload.get("family_digest"), dict) else {}
    family_count = sum(
        len(family.get(key) if isinstance(family.get(key), list) else [])
        for key in ("highlights", "family_todos", "shopping_list")
    )
    insights = payload.get("insights") if isinstance(payload.get("insights"), list) else []
    actions = payload.get("antigravity_actions") if isinstance(payload.get("antigravity_actions"), list) else []
    schedules = payload.get("upcoming_schedule") if isinstance(payload.get("upcoming_schedule"), list) else []
    blog_seeds = payload.get("blog_seeds") if isinstance(payload.get("blog_seeds"), list) else []
    blog_ideas = payload.get("blog_ideas") if isinstance(payload.get("blog_ideas"), list) else []

    topic_hits = {
        topic: sum(text_blob.count(term) for term in terms)
        for topic, terms in TOPIC_TERMS.items()
    }
    signal_term_hits = {
        signal: sum(text_blob.count(term) for term in terms)
        for signal, terms in SIGNAL_TERMS.items()
    }

    return {
        "date": report["date"],
        "path": report["path"],
        "diaryCharacters": report["diary"]["characterCount"],
        "diaryEntries": report["diary"]["entryCount"],
        "sentimentSum": sum(sentiments),
        "sentimentCount": len(sentiments),
        "positiveSentiment": sum(max(value, 0.0) for value in sentiments),
        "negativeSentiment": sum(abs(min(value, 0.0)) for value in sentiments),
        "constraintWeight": constraint_weight,
        "constraintCount": constraint_count,
        "energyCount": energy_count,
        "taskCount": task_count,
        "actionCount": len(actions),
        "insightCount": len(insights) + int(context_counts.get("knowbe", {}).get("insights", 0)) + int(context_counts.get("saiteki", {}).get("insights", 0)),
        "familyCount": family_count,
        "scheduleCount": len(schedules),
        "blogSeedCount": len(blog_seeds),
        "blogIdeaCount": len(blog_ideas),
        "topicHits": topic_hits,
        "signalTermHits": signal_term_hits,
        "constraintTypeHits": constraint_type_hits,
        "contextCounts": context_counts,
        "emotionLabels": [item.get("emotion", "") for item in emotions if isinstance(item, dict)],
    }


def aggregate_metrics(metrics: list[dict[str, Any]]) -> dict[str, Any]:
    days = max(len(metrics), 1)
    totals: dict[str, Any] = {
        "days": len(metrics),
        "diaryCharacters": sum(item["diaryCharacters"] for item in metrics),
        "diaryEntries": sum(item["diaryEntries"] for item in metrics),
        "sentimentSum": sum(item["sentimentSum"] for item in metrics),
        "sentimentCount": sum(item["sentimentCount"] for item in metrics),
        "positiveSentiment": sum(item["positiveSentiment"] for item in metrics),
        "negativeSentiment": sum(item["negativeSentiment"] for item in metrics),
        "constraintWeight": sum(item["constraintWeight"] for item in metrics),
        "constraintCount": sum(item["constraintCount"] for item in metrics),
        "energyCount": sum(item["energyCount"] for item in metrics),
        "taskCount": sum(item["taskCount"] for item in metrics),
        "actionCount": sum(item["actionCount"] for item in metrics),
        "insightCount": sum(item["insightCount"] for item in metrics),
        "familyCount": sum(item["familyCount"] for item in metrics),
        "scheduleCount": sum(item["scheduleCount"] for item in metrics),
        "blogSeedCount": sum(item["blogSeedCount"] for item in metrics),
        "blogIdeaCount": sum(item["blogIdeaCount"] for item in metrics),
        "topicHits": {topic: 0 for topic in TOPIC_TERMS},
        "signalTermHits": {signal: 0 for signal in SIGNAL_TERMS},
        "constraintTypeHits": {key: 0.0 for key in [*CONSTRAINT_TYPES.keys(), "other"]},
        "contextCounts": {
            "knowbe": {"constraints": 0.0, "constraintWeight": 0.0, "tasks": 0.0, "insights": 0.0},
            "saiteki": {"constraints": 0.0, "constraintWeight": 0.0, "tasks": 0.0, "insights": 0.0},
        },
    }
    for item in metrics:
        for topic, count in item["topicHits"].items():
            totals["topicHits"][topic] += count
        for signal, count in item["signalTermHits"].items():
            totals["signalTermHits"][signal] += count
        for ctype, weight in item["constraintTypeHits"].items():
            totals["constraintTypeHits"][ctype] += weight
        for context in ("knowbe", "saiteki"):
            for key, value in item["contextCounts"].get(context, {}).items():
                totals["contextCounts"][context][key] += value

    totals["averageSentiment"] = (
        totals["sentimentSum"] / totals["sentimentCount"] if totals["sentimentCount"] else 0.0
    )
    totals["positivePerDay"] = totals["positiveSentiment"] / days
    totals["negativePerDay"] = totals["negativeSentiment"] / days
    totals["constraintWeightPerDay"] = totals["constraintWeight"] / days
    totals["taskCountPerDay"] = totals["taskCount"] / days
    return totals


def climate_from_totals(totals: dict[str, Any]) -> dict[str, float]:
    average = totals["averageSentiment"]
    writing = clamp(20.0 + saturating(totals["diaryCharacters"], 42000.0) * 0.8)
    topic_hits = totals["topicHits"]
    topic_presence = sum(1 for value in topic_hits.values() if value > 0)

    light = 46.0
    light += average * 34.0
    light += saturating(totals["insightCount"], 18.0) * 0.18
    light += saturating(totals["energyCount"], 18.0) * 0.14
    light -= saturating(totals["negativeSentiment"], 8.0) * 0.16

    moisture = 34.0
    moisture += saturating(totals["familyCount"] + topic_hits["family"], 24.0) * 0.38
    moisture += saturating(topic_hits["health"], 12.0) * 0.11
    moisture += max(average, 0.0) * 11.0
    moisture -= saturating(totals["constraintWeight"], 36.0) * 0.08

    warmth = 42.0
    warmth += saturating(totals["positiveSentiment"], 8.0) * 0.24
    warmth += saturating(topic_hits["creative"] + totals["blogSeedCount"] + totals["blogIdeaCount"], 18.0) * 0.18
    warmth -= totals["negativePerDay"] * 4.0

    pressure = 18.0
    pressure += saturating(totals["constraintWeight"], 32.0) * 0.56
    pressure += saturating(totals["taskCount"], 22.0) * 0.18
    pressure += totals["negativePerDay"] * 11.0
    pressure -= saturating(totals["actionCount"], 18.0) * 0.15

    disturbance = 24.0
    disturbance += saturating(totals["scheduleCount"] + totals["taskCount"], 24.0) * 0.46
    disturbance += saturating(totals["actionCount"], 18.0) * 0.17
    disturbance += saturating(topic_hits["work"] + topic_hits["finance"], 36.0) * 0.14

    fertility = 24.0
    fertility += writing * 0.34
    fertility += saturating(totals["insightCount"] + totals["actionCount"] + totals["energyCount"], 42.0) * 0.36
    fertility += max(average, 0.0) * 14.0
    fertility -= pressure * 0.07

    biodiversity = 24.0
    biodiversity += topic_presence * 8.5
    biodiversity += saturating(totals["sentimentCount"] + totals["taskCount"] + totals["insightCount"], 48.0) * 0.24
    biodiversity += min(totals["days"] * 2.2, 16.0)

    clarity = 44.0
    clarity += saturating(totals["actionCount"] + totals["insightCount"], 26.0) * 0.44
    clarity -= saturating(totals["constraintCount"], 30.0) * 0.16
    clarity += average * 10.0

    return {
        "writing": rounded(writing),
        "light": rounded(light),
        "moisture": rounded(moisture),
        "warmth": rounded(warmth),
        "pressure": rounded(pressure),
        "disturbance": rounded(disturbance),
        "fertility": rounded(fertility),
        "biodiversity": rounded(biodiversity),
        "clarity": rounded(clarity),
    }


def diary_signals_from_totals(totals: dict[str, Any], climate: dict[str, float]) -> dict[str, Any]:
    topic_hits = totals["topicHits"]
    term_hits = totals["signalTermHits"]
    constraint_types = totals["constraintTypeHits"]

    stress_load = (
        totals["constraintWeight"] * 1.25
        + totals["negativeSentiment"] * 7.0
        + term_hits["stress"] * 1.7
        + term_hits["uncertainty"] * 1.1
        + constraint_types["emotional"] * 1.2
    )
    recovery_load = (
        totals["positiveSentiment"] * 6.0
        + totals["familyCount"] * 1.8
        + term_hits["recovery"] * 1.45
        + totals["energyCount"] * 1.2
    )
    fatigue_load = (
        term_hits["fatigue"] * 2.1
        + topic_hits["health"] * 0.8
        + constraint_types["physical"] * 1.35
        + max(totals["negativePerDay"], 0.0) * 8.0
    )
    agency_load = totals["actionCount"] * 2.8 + totals["insightCount"] * 1.4 + totals["energyCount"] * 1.1
    uncertainty_load = term_hits["uncertainty"] * 1.9 + totals["constraintCount"] * 0.9 + constraint_types["technical"] * 0.8
    maintenance_load = (
        totals["taskCount"] * 1.2
        + totals["scheduleCount"] * 1.4
        + term_hits["maintenance"] * 1.15
        + topic_hits["finance"] * 1.1
        + topic_hits["work"] * 0.45
    )

    stress = clamp(10.0 + saturating(stress_load, 58.0) * 0.82 - saturating(agency_load, 48.0) * 0.16)
    recovery = clamp(12.0 + saturating(recovery_load, 52.0) * 0.74 - saturating(fatigue_load, 36.0) * 0.18)
    connection = clamp(18.0 + saturating(totals["familyCount"] + topic_hits["family"] + term_hits["recovery"], 34.0) * 0.72)
    agency = clamp(18.0 + saturating(agency_load, 48.0) * 0.74 - saturating(uncertainty_load, 52.0) * 0.12)
    creative_heat = clamp(16.0 + saturating(topic_hits["creative"] + totals["blogSeedCount"] + totals["blogIdeaCount"], 30.0) * 0.76 + climate["warmth"] * 0.08)
    fatigue = clamp(8.0 + saturating(fatigue_load, 34.0) * 0.8 + max(0.0, stress - recovery) * 0.12)
    uncertainty = clamp(12.0 + saturating(uncertainty_load, 44.0) * 0.78 - climate["clarity"] * 0.08)
    maintenance_debt = clamp(14.0 + saturating(maintenance_load, 76.0) * 0.78 - agency * 0.18)
    resource_anxiety = clamp(10.0 + saturating(topic_hits["finance"] + constraint_types["resource"] + term_hits["stress"] * 0.4, 28.0) * 0.78)

    settlement_health = clamp(70.0 + recovery * 0.24 + connection * 0.18 + agency * 0.14 - stress * 0.28 - fatigue * 0.16 - maintenance_debt * 0.12)
    water_stability = clamp(40.0 + climate["moisture"] * 0.38 + recovery * 0.28 - stress * 0.12 - maintenance_debt * 0.08)
    repair_capacity = clamp(agency * 0.42 + climate["clarity"] * 0.25 + recovery * 0.16 - fatigue * 0.12)

    return {
        "stress": rounded(stress),
        "recovery": rounded(recovery),
        "connection": rounded(connection),
        "agency": rounded(agency),
        "creativeHeat": rounded(creative_heat),
        "fatigue": rounded(fatigue),
        "uncertainty": rounded(uncertainty),
        "maintenanceDebt": rounded(maintenance_debt),
        "resourceAnxiety": rounded(resource_anxiety),
        "settlementHealth": rounded(settlement_health),
        "waterStability": rounded(water_stability),
        "repairCapacity": rounded(repair_capacity),
        "termHits": term_hits,
        "constraintTypeHits": constraint_types,
        "interpretation": [
            "stress raises mountains, fog, decay pressure, and resident fatigue",
            "recovery stabilizes springs, lakes, vegetation, and resident health",
            "agency builds bridges, pumps, roads, and repair capacity",
            "connection expands safe housing plains, fields, gardens, and shared hearths",
            "clarity turns pressure into crystal ridges instead of pure ruin",
        ],
    }


def condition_key(value: float) -> str:
    if value >= 74:
        return "flourishing"
    if value >= 58:
        return "maintained"
    if value >= 42:
        return "strained"
    return "decaying"


def nearest_water_point(x: float, y: float, rivers: list[dict[str, Any]], lakes: list[dict[str, Any]]) -> dict[str, float]:
    candidates: list[dict[str, float]] = []
    for river in rivers:
        candidates.extend(sample_polyline(river["points"], step=4.0))
    for lake in lakes:
        candidates.append({"x": lake["x"], "y": lake["y"]})
    return nearest_point(x, y, candidates)


def build_world_layers(climate: dict[str, float], totals: dict[str, Any], signals: dict[str, Any]) -> dict[str, Any]:
    map_size = MAP_DEFINITION["size"]
    stress = number(signals["stress"])
    recovery = number(signals["recovery"])
    agency = number(signals["agency"])
    connection = number(signals["connection"])
    maintenance_debt = number(signals["maintenanceDebt"])

    mountain_pressure = clamp(climate["pressure"] * 0.48 + stress * 0.38 + climate["clarity"] * 0.14)
    water_flow = clamp(climate["moisture"] * 0.42 + signals["waterStability"] * 0.38 + recovery * 0.18 - maintenance_debt * 0.08)
    lake_health = clamp(water_flow * 0.68 + recovery * 0.22 + agency * 0.1 - stress * 0.12)
    flood_risk = clamp(max(water_flow - signals["repairCapacity"], 0.0) * 0.72 + maintenance_debt * 0.18)
    decay_risk = clamp(stress * 0.42 + signals["fatigue"] * 0.32 + maintenance_debt * 0.22 - agency * 0.18 - recovery * 0.12)
    disease_risk = clamp(signals["fatigue"] * 0.38 + stress * 0.22 + flood_risk * 0.18 - recovery * 0.24)

    source_count = 1 + int(climate["clarity"] >= 62) + int(recovery >= 62)
    main_width = round(2.2 + water_flow / 42.0, 2)
    lake_radius_x = round(7.0 + water_flow / 8.5, 2)
    lake_radius_y = round(5.0 + recovery / 12.0, 2)
    lake_x = 88 + int((signals["connection"] - 50.0) / 12.0)
    lake_y = 91 + int((stress - 50.0) / 18.0)

    sources = [
        {"id": "spring:main", "x": 20, "y": 11, "strength": rounded(water_flow), "sourceSignal": "recovery"},
    ]
    if source_count >= 2:
        sources.append({"id": "spring:clarity", "x": 71, "y": 18, "strength": rounded(climate["clarity"]), "sourceSignal": "clarity"})
    if source_count >= 3:
        sources.append({"id": "spring:hearth", "x": 34, "y": 31, "strength": rounded(connection), "sourceSignal": "connection"})

    rivers = [
        {
            "id": "river:mountain-memory",
            "label": "山水の記憶川",
            "role": "mountain runoff becomes the main recovery river",
            "sourceId": "spring:main",
            "points": [
                {"x": 20, "y": 11},
                {"x": 27, "y": 22},
                {"x": 36, "y": 33},
                {"x": 48, "y": 47},
                {"x": 61, "y": 58},
                {"x": 74, "y": 72},
                {"x": lake_x, "y": lake_y},
            ],
            "width": main_width,
            "flow": rounded(water_flow),
        }
    ]
    if source_count >= 2:
        rivers.append(
            {
                "id": "river:clarity-tributary",
                "label": "結晶尾根の支流",
                "role": "clarity turns pressure into a clean tributary",
                "sourceId": "spring:clarity",
                "points": [{"x": 71, "y": 18}, {"x": 70, "y": 32}, {"x": 66, "y": 44}, {"x": 61, "y": 58}],
                "width": round(max(1.4, main_width * 0.58), 2),
                "flow": rounded(climate["clarity"] * 0.7),
            }
        )
    if source_count >= 3:
        rivers.append(
            {
                "id": "river:hearth-brook",
                "label": "炉辺の小川",
                "role": "connection creates a shallow brook through the home plain",
                "sourceId": "spring:hearth",
                "points": [{"x": 34, "y": 31}, {"x": 37, "y": 43}, {"x": 44, "y": 55}, {"x": 53, "y": 60}],
                "width": round(max(1.2, main_width * 0.46), 2),
                "flow": rounded(connection * 0.62),
            }
        )

    lakes = [
        {
            "id": "lake:lower-basin",
            "label": "下流の記憶湖",
            "x": lake_x,
            "y": lake_y,
            "rx": lake_radius_x,
            "ry": lake_radius_y,
            "health": rounded(lake_health),
            "condition": condition_key(lake_health),
        }
    ]
    wetlands = [
        {
            "id": "wetland:overflow",
            "label": "余白の湿地",
            "x": lake_x - 16,
            "y": lake_y + 8,
            "rx": round(7.0 + flood_risk / 20.0, 2),
            "ry": round(4.5 + water_flow / 28.0, 2),
            "condition": condition_key(100.0 - decay_risk),
        }
    ]

    districts = [
        {
            "id": "district:hearth-plain",
            "label": "生活の平地",
            "x": 42,
            "y": 63,
            "radius": 13,
            "role": "homes, fields, and daily care",
            "sourceSignal": "connection",
            "condition": condition_key(signals["settlementHealth"]),
        },
        {
            "id": "district:work-terrace",
            "label": "仕事の段丘",
            "x": 77,
            "y": 60,
            "radius": 12,
            "role": "workshops and knowledge maintenance",
            "sourceSignal": "maintenanceDebt",
            "condition": condition_key(100.0 - maintenance_debt + agency * 0.22),
        },
        {
            "id": "district:creative-steppe",
            "label": "創作の草原",
            "x": 92,
            "y": 82,
            "radius": 12,
            "role": "creative fire, experiments, and public output",
            "sourceSignal": "creativeHeat",
            "condition": condition_key(signals["creativeHeat"] * 0.58 + recovery * 0.22 + agency * 0.2),
        },
    ]

    pumps = []
    for district in districts:
        water = nearest_water_point(district["x"], district["y"], rivers, lakes)
        health = clamp(signals["repairCapacity"] * 0.52 + signals["waterStability"] * 0.34 - decay_risk * 0.18)
        pumps.append(
            {
                "id": f"pump:{district['id'].split(':')[-1]}",
                "label": f"{district['label']}の揚水設備",
                "x": round((district["x"] * 0.68 + water["x"] * 0.32), 2),
                "y": round((district["y"] * 0.68 + water["y"] * 0.32), 2),
                "serves": district["id"],
                "source": {"x": round(water["x"], 2), "y": round(water["y"], 2)},
                "condition": condition_key(health),
            }
        )

    layers = {
        "mapSize": map_size,
        "terrainModel": {
            "mountainPressure": rounded(mountain_pressure),
            "waterFlow": rounded(water_flow),
            "lakeHealth": rounded(lake_health),
            "floodRisk": rounded(flood_risk),
            "decayRisk": rounded(decay_risk),
            "diseaseRisk": rounded(disease_risk),
            "rule": "elevation creates mountains first; water flows from springs to lower basins; settlements prefer flat water-adjacent tiles",
        },
        "hydrology": {
            "sources": sources,
            "rivers": rivers,
            "lakes": lakes,
            "wetlands": wetlands,
            "pumps": pumps,
        },
        "settlements": {
            "districts": districts,
            "health": rounded(signals["settlementHealth"]),
            "repairCapacity": rounded(signals["repairCapacity"]),
        },
        "stressEcology": {
            "stress": rounded(stress),
            "recovery": rounded(recovery),
            "maintenanceDebt": rounded(maintenance_debt),
            "decayRisk": rounded(decay_risk),
            "diseaseRisk": rounded(disease_risk),
            "visibleEffects": [
                "high stress and low repair capacity mark settlement tiles as strained or decaying",
                "fatigue raises disease risk and reduces resident vitality",
                "agency converts rough crossings into maintained bridges, pumps, and repair paths",
            ],
        },
    }
    return scale_world_layers(layers)


def scale_world_layers(layers: dict[str, Any]) -> dict[str, Any]:
    hydrology = layers["hydrology"]
    for source in hydrology["sources"]:
        source["x"] = round(map_x(source["x"]), 2)
        source["y"] = round(map_y(source["y"]), 2)
    for river in hydrology["rivers"]:
        river["points"] = [map_point(point["x"], point["y"]) for point in river["points"]]
        river["width"] = round(max(0.9, map_len(number(river.get("width"), 1.0))), 2)
    for lake in hydrology["lakes"]:
        lake["x"] = round(map_x(lake["x"]), 2)
        lake["y"] = round(map_y(lake["y"]), 2)
        lake["rx"] = round(max(2.8, map_len(number(lake.get("rx"), 4.0))), 2)
        lake["ry"] = round(max(2.2, map_len(number(lake.get("ry"), 3.0))), 2)
    for wetland in hydrology["wetlands"]:
        wetland["x"] = round(map_x(wetland["x"]), 2)
        wetland["y"] = round(map_y(wetland["y"]), 2)
        wetland["rx"] = round(max(2.4, map_len(number(wetland.get("rx"), 4.0))), 2)
        wetland["ry"] = round(max(1.8, map_len(number(wetland.get("ry"), 3.0))), 2)
    for pump in hydrology["pumps"]:
        pump["x"] = round(map_x(pump["x"]), 2)
        pump["y"] = round(map_y(pump["y"]), 2)
        pump["source"] = map_point(pump["source"]["x"], pump["source"]["y"])
    for district in layers["settlements"]["districts"]:
        district["x"] = round(map_x(district["x"]), 2)
        district["y"] = round(map_y(district["y"]), 2)
        district["radius"] = round(max(5.0, map_len(number(district.get("radius"), 8.0))), 2)
    return layers


def select_biome(climate: dict[str, float], totals: dict[str, Any], zone_id: str = "global") -> str:
    topic_hits = totals["topicHits"]
    topic_presence = sum(1 for value in topic_hits.values() if value > 0)

    if zone_id == "private":
        if climate["moisture"] >= 58 and totals["familyCount"] + topic_hits["family"] >= 8:
            return "hearth_grove"
        if climate["moisture"] >= 64 and climate["light"] < 58:
            return "mist_wetland"

    if zone_id in ("knowbe", "saiteki"):
        if climate["pressure"] >= 70 and climate["clarity"] >= 62:
            return "crystal_ridge"
        if climate["pressure"] >= 68:
            return "gravity_highlands"

    if zone_id == "shared":
        if topic_hits["creative"] >= 12 and climate["warmth"] >= 64:
            return "ember_steppe"
        if climate["fertility"] >= 65 and climate["light"] >= 58:
            return "bloom_meadow"

    if zone_id == "global" and climate["biodiversity"] >= 80 and topic_presence >= 4:
        return "diary_mosaic"
    if climate["pressure"] >= 68 and climate["moisture"] < 48:
        return "gravity_highlands"
    if climate["moisture"] >= 63 and climate["light"] < 55:
        return "mist_wetland"
    if totals["familyCount"] + topic_hits["family"] >= 10 and climate["moisture"] >= 56:
        return "hearth_grove"
    if climate["fertility"] >= 66 and climate["light"] >= 58 and climate["moisture"] >= 54:
        return "bloom_meadow"
    if climate["clarity"] >= 67 and climate["pressure"] >= 48:
        return "crystal_ridge"
    if climate["warmth"] >= 64 and climate["disturbance"] >= 55:
        return "ember_steppe"
    return "diary_mosaic"


def adjusted_zone_climate(base: dict[str, float], zone_id: str, totals: dict[str, Any]) -> dict[str, float]:
    topic_hits = totals["topicHits"]
    climate = dict(base)

    if zone_id == "world":
        climate["biodiversity"] += 4.0
        climate["fertility"] += 3.0
        climate["disturbance"] += 2.0
        return {key: rounded(value) for key, value in climate.items()}

    if zone_id == "private":
        climate["moisture"] += saturating(totals["familyCount"] + topic_hits["family"], 18.0) * 0.18
        climate["warmth"] += saturating(totals["positiveSentiment"], 8.0) * 0.08
        climate["fertility"] += 6.0
        climate["pressure"] -= 4.0
    elif zone_id == "knowbe":
        context = totals["contextCounts"]["knowbe"]
        climate["pressure"] += saturating(context["constraintWeight"] + context["tasks"], 10.0) * 0.18
        climate["clarity"] += saturating(context["insights"], 8.0) * 0.16
        climate["disturbance"] += saturating(context["tasks"], 8.0) * 0.12
        climate["moisture"] -= 3.0
    elif zone_id == "saiteki":
        context = totals["contextCounts"]["saiteki"]
        climate["pressure"] += saturating(context["constraintWeight"] + context["tasks"], 10.0) * 0.2
        climate["clarity"] += saturating(context["insights"], 8.0) * 0.18
        climate["light"] -= 2.0
        climate["moisture"] -= 4.0
    elif zone_id == "shared":
        climate["warmth"] += saturating(topic_hits["creative"], 18.0) * 0.1
        climate["disturbance"] += saturating(topic_hits["work"] + topic_hits["finance"], 32.0) * 0.08
        climate["biodiversity"] += 5.0

    return {key: rounded(value) for key, value in climate.items()}


def spawn_weights(climate: dict[str, float], totals: dict[str, Any]) -> dict[str, float]:
    raw = {
        "tree": climate["moisture"] * 0.45 + climate["fertility"] * 0.55,
        "flower": climate["fertility"] * 0.55 + climate["light"] * 0.35 + totals["positiveSentiment"] * 3.0,
        "mist": climate["pressure"] * 0.45 + (100.0 - climate["light"]) * 0.3 + climate["moisture"] * 0.25,
        "crystal": climate["clarity"] * 0.62 + totals["insightCount"] * 2.2,
        "flame": climate["warmth"] * 0.62 + totals["positiveSentiment"] * 4.0,
        "stone": climate["pressure"] * 0.7 + totals["constraintCount"] * 1.6,
        "cave": climate["pressure"] * 0.56 + totals["constraintWeight"] * 1.1,
        "farm": climate["fertility"] * 0.45 + totals["familyCount"] * 3.4,
        "bridge": climate["clarity"] * 0.4 + totals["actionCount"] * 3.0,
        "person": climate["biodiversity"] * 0.32 + totals["familyCount"] * 2.0 + totals["taskCount"] * 0.6,
        "diary": climate["writing"],
        "board": climate["disturbance"] * 0.45 + totals["taskCount"] * 1.5,
        "ore": climate["pressure"] * 0.42 + climate["clarity"] * 0.3,
        "flag": climate["clarity"] * 0.3 + totals["actionCount"] * 1.8,
        "tent": climate["biodiversity"] * 0.35 + climate["moisture"] * 0.25,
    }
    maximum = max(raw.values()) if raw else 1.0
    return {key: round(clamp(value / maximum * 100.0), 3) for key, value in sorted(raw.items())}


def lake_influence(x: float, y: float, lake: dict[str, Any]) -> float:
    dx = (x - lake["x"]) / max(number(lake.get("rx")), 1.0)
    dy = (y - lake["y"]) / max(number(lake.get("ry")), 1.0)
    distance = math.sqrt(dx * dx + dy * dy)
    return max(0.0, 1.0 - distance)


def ellipse_influence(x: float, y: float, item: dict[str, Any]) -> float:
    dx = (x - item["x"]) / max(number(item.get("rx")), 1.0)
    dy = (y - item["y"]) / max(number(item.get("ry")), 1.0)
    distance = math.sqrt(dx * dx + dy * dy)
    return max(0.0, 1.0 - distance)


def nearest_hydrology(x: float, y: float, world_layers: dict[str, Any]) -> dict[str, Any]:
    hydrology = world_layers["hydrology"]
    nearest_river = {"distance": 999.0, "width": 0.0, "id": ""}
    for river in hydrology["rivers"]:
        distance = distance_to_polyline(x, y, river["points"])
        if distance < nearest_river["distance"]:
            nearest_river = {"distance": distance, "width": number(river.get("width"), 1.0), "id": river["id"]}

    nearest_lake = {"distance": 999.0, "influence": 0.0, "id": ""}
    for lake in hydrology["lakes"]:
        influence = lake_influence(x, y, lake)
        distance = max(0.0, (1.0 - influence) * max(number(lake.get("rx")), number(lake.get("ry")), 1.0))
        if distance < nearest_lake["distance"]:
            nearest_lake = {"distance": distance, "influence": influence, "id": lake["id"]}

    nearest_wetland = {"distance": 999.0, "influence": 0.0, "id": ""}
    for wetland in hydrology["wetlands"]:
        influence = ellipse_influence(x, y, wetland)
        distance = max(0.0, (1.0 - influence) * max(number(wetland.get("rx")), number(wetland.get("ry")), 1.0))
        if distance < nearest_wetland["distance"]:
            nearest_wetland = {"distance": distance, "influence": influence, "id": wetland["id"]}

    water_distance = min(
        nearest_river["distance"],
        nearest_lake["distance"],
        nearest_wetland["distance"] + 3.0,
    )
    return {
        "river": nearest_river,
        "lake": nearest_lake,
        "wetland": nearest_wetland,
        "distance": water_distance,
    }


def district_pressure(x: float, y: float, world_layers: dict[str, Any]) -> dict[str, Any]:
    districts = world_layers["settlements"]["districts"]
    strongest = {"id": "", "label": "", "influence": 0.0, "condition": "wild"}
    for district in districts:
        distance = math.hypot(x - district["x"], y - district["y"])
        influence = max(0.0, 1.0 - distance / max(number(district.get("radius")), 1.0))
        if influence > strongest["influence"]:
            strongest = {
                "id": district["id"],
                "label": district["label"],
                "influence": influence,
                "condition": district.get("condition", "wild"),
            }
    return strongest


def natural_local_state(
    zone_id: str,
    x: int,
    y: int,
    dx: int,
    dy: int,
    size: dict[str, int],
    climate: dict[str, float],
    signals: dict[str, Any],
    world_layers: dict[str, Any],
) -> dict[str, Any]:
    nx = dx / max(size["w"] - 1, 1)
    ny = dy / max(size["h"] - 1, 1)
    stress = number(signals["stress"])
    recovery = number(signals["recovery"])
    agency = number(signals["agency"])
    maintenance_debt = number(signals["maintenanceDebt"])

    n1 = hash_float(zone_id, x, y, "a")
    n2 = hash_float(zone_id, x, y, "b")
    n3 = hash_float(zone_id, x, y, "c")

    mountain = gaussian2d(nx, ny, 0.2, 0.14, 0.17, 0.13)
    crystal = gaussian2d(nx, ny, 0.62, 0.18, 0.15, 0.12)
    basin = gaussian2d(nx, ny, 0.7, 0.72, 0.2, 0.16)
    ember = gaussian2d(nx, ny, 0.76, 0.67, 0.2, 0.16)
    hearth = gaussian2d(nx, ny, 0.34, 0.5, 0.18, 0.16)
    ridge = max(0.0, 1.0 - abs((ny - (0.1 + nx * 0.42))) / 0.13) * max(0.0, 1.0 - nx * 0.42)
    hydrology = nearest_hydrology(x, y, world_layers)
    district = district_pressure(x, y, world_layers)

    river_margin = hydrology["river"]["width"] * 0.5
    water = "none"
    lake_depth = hydrology["lake"]["influence"]
    wetland_strength = hydrology["wetland"]["influence"]
    if lake_depth > 0.08:
        water = "lake"
    if hydrology["river"]["distance"] <= river_margin:
        water = "river"
    elif water == "none" and (wetland_strength > 0.28 or hydrology["river"]["distance"] <= river_margin + 1.3 and climate["moisture"] > 56):
        water = "wetland"

    water_access = clamp(100.0 - hydrology["distance"] * 8.5)
    flood_safety = clamp(abs(hydrology["distance"] - 6.0) * -10.0 + 82.0)
    elevation = clamp(
        18.0
        + climate["pressure"] * 0.18
        + world_layers["terrainModel"]["mountainPressure"] * 0.16
        + mountain * 58.0
        + ridge * 34.0
        + crystal * 24.0
        - basin * 30.0
        - lake_depth * 34.0
        - (1.0 if water == "river" else 0.0) * 12.0
        + (n1 - 0.5) * 12.0
    )
    slope = clamp(mountain * 44.0 + ridge * 38.0 + crystal * 20.0 + abs(n2 - 0.5) * 18.0 - basin * 10.0)
    moisture = clamp(
        climate["moisture"]
        + water_access * 0.28
        + lake_depth * 34.0
        + wetland_strength * 24.0
        + hearth * 10.0
        - ember * 20.0
        - slope * 0.18
        + (n2 - 0.5) * 18.0
    )
    fertility = clamp(
        climate["fertility"]
        + water_access * 0.18
        + hearth * 20.0
        + recovery * 0.08
        - slope * 0.28
        - stress * 0.08
        - lake_depth * 18.0
        + (n3 - 0.5) * 18.0
    )
    local_pressure = clamp(climate["pressure"] + mountain * 22.0 + ridge * 18.0 + crystal * 10.0 + stress * 0.12 - agency * 0.08)
    light = clamp(climate["light"] + crystal * 10.0 + ember * 8.0 - wetland_strength * 8.0 - stress * 0.08 + (n3 - 0.5) * 12.0)
    warmth = clamp(climate["warmth"] + ember * 22.0 + hearth * 8.0 - lake_depth * 9.0 + (n1 - 0.5) * 14.0)
    settlement_suitability = clamp(
        (100.0 - slope) * 0.32
        + water_access * 0.23
        + flood_safety * 0.16
        + fertility * 0.22
        + recovery * 0.1
        - max(elevation - 58.0, 0.0) * 0.55
        - (100.0 if water in ("river", "lake") else 0.0)
    )
    human_pressure = clamp(district["influence"] * 100.0)
    wild_health = clamp(46.0 + moisture * 0.22 + fertility * 0.22 + recovery * 0.14 - stress * 0.12 - slope * 0.08)
    settlement_health = clamp(
        34.0
        + signals["settlementHealth"] * 0.32
        + recovery * 0.16
        + agency * 0.14
        + fertility * 0.12
        - stress * 0.16
        - maintenance_debt * 0.12
        - max(human_pressure - 72.0, 0.0) * 0.18
    )
    human_blend = min(human_pressure / 100.0, 1.0)
    tile_health = wild_health * (1.0 - human_blend) + settlement_health * human_blend
    if human_pressure > 34 and district["condition"] == "decaying":
        tile_health = min(tile_health, 38.0 + agency * 0.08 + recovery * 0.06)
    elif human_pressure > 42 and district["condition"] == "strained":
        tile_health = min(tile_health, 54.0 + agency * 0.08)

    if water == "lake":
        landform = "lake"
    elif water == "river":
        landform = "river"
    elif water == "wetland":
        landform = "wetland"
    elif elevation >= 78:
        landform = "peak"
    elif elevation >= 64:
        landform = "mountain"
    elif slope >= 54:
        landform = "foothill"
    elif settlement_suitability >= 62 and human_pressure >= 18:
        landform = "settlement_plain"
    else:
        landform = "plain"

    return {
        "noise": n1,
        "hearth": hearth,
        "wetland": wetland_strength,
        "ember": ember,
        "crystal": crystal,
        "ridge": ridge,
        "mountain": mountain,
        "basin": basin,
        "elevation": elevation,
        "slope": slope,
        "moisture": moisture,
        "fertility": fertility,
        "warmth": warmth,
        "pressure": local_pressure,
        "light": light,
        "water": water,
        "waterAccess": water_access,
        "settlementSuitability": settlement_suitability,
        "humanPressure": human_pressure,
        "condition": condition_key(tile_health),
        "landform": landform,
        "districtId": district["id"],
    }


def terrain_for(climate: dict[str, float], local: dict[str, float], biome_id: str) -> str:
    moisture = local["moisture"]
    fertility = local["fertility"]
    elevation = local["elevation"]
    warmth = local["warmth"]
    pressure = local["pressure"]
    light = local["light"]
    noise = local["noise"]

    if local.get("water") == "river":
        return "clear_stream"
    if local.get("water") == "lake":
        return "deep_water" if local.get("basin", 0) > 0.62 or local.get("moisture", 0) > 86 else "still_pool"
    if local.get("water") == "wetland":
        return "wetland" if moisture > 68 else "shadow_moss"

    if local.get("landform") == "settlement_plain":
        if local.get("condition") == "decaying":
            return "open_path" if noise > 0.42 else "dry_grass"
        if local.get("condition") == "strained":
            return "garden_soil" if noise > 0.36 else "moss_path"
        return "garden_soil" if noise > 0.18 else "flower_meadow"

    if biome_id == "diary_mosaic":
        if local["crystal"] > 0.58:
            return "crystal_gravel" if noise > 0.22 else "basalt"
        if local["ember"] > 0.58:
            return "ember_grass" if noise > 0.28 else "dry_grass"
        if local["hearth"] > 0.5:
            if fertility > 72 and noise > 0.42:
                return "flower_meadow"
            return "forest_floor" if noise > 0.18 else "garden_soil"
        if local["wetland"] > 0.55:
            return "still_pool" if noise > 0.88 else "wetland"
        if local["ridge"] > 0.62 and pressure > 60:
            return "rocky_slope" if noise > 0.3 else "basalt"
        if fertility > 70 and light > 58 and noise > 0.56:
            return "flower_meadow"
        if moisture > 68 and noise > 0.56:
            return "moss_path"
        return "soft_grass" if noise > 0.2 else "thin_grass"

    if biome_id == "hearth_grove":
        if fertility > 72 and light > 58 and noise > 0.48:
            return "flower_meadow"
        if noise < 0.16:
            return "garden_soil"
        if moisture > 68:
            return "moss_path" if noise > 0.72 else "forest_floor"
        return "soft_grass"

    if biome_id == "ember_steppe":
        if pressure > 72 and elevation > 66 and noise > 0.82:
            return "rocky_slope"
        if warmth > 68:
            return "ember_grass" if noise > 0.36 else "dry_grass"
        return "open_path" if noise < 0.18 else "dry_grass"

    if biome_id == "crystal_ridge":
        if climate["clarity"] > 66 and elevation > 46 and noise > 0.28:
            return "crystal_gravel"
        if pressure > 70 and elevation > 58:
            return "rocky_slope"
        if pressure > 62:
            return "basalt"
        return "thin_grass"

    if biome_id == "mist_wetland":
        if moisture > 76:
            return "still_pool" if noise > 0.78 else "wetland"
        return "shadow_moss"

    if pressure > 72 and elevation > 58:
        return "cave_mouth" if noise > 0.86 else "rocky_slope"
    if pressure > 63 and elevation > 48:
        return "basalt"
    if moisture > 76:
        return "still_pool" if local["noise"] > 0.72 else "wetland"
    if moisture > 64 and light < 56:
        return "shadow_moss"
    if fertility > 74 and light > 60 and noise > 0.5:
        return "flower_meadow"
    if fertility > 62 and moisture > 54:
        return "forest_floor"
    if warmth > 68 and moisture < 50:
        return "ember_grass"
    if climate["clarity"] > 68 and elevation > 55:
        return "crystal_gravel"
    if fertility > 58:
        return "garden_soil"
    return "soft_grass"


def decoration_for(weights: dict[str, float], seed_parts: tuple[Any, ...]) -> str:
    choices = sorted(weights.items(), key=lambda item: item[0])
    total = sum(value for _, value in choices)
    if total <= 0:
        return "none"
    roll = hash_float(*seed_parts) * total
    cursor = 0.0
    for key, value in choices:
        cursor += value
        if roll <= cursor:
            return key
    return choices[-1][0]


def zone_patches(
    zone_id: str,
    biome_id: str,
    climate: dict[str, float],
    weights: dict[str, float],
    signals: dict[str, Any],
    world_layers: dict[str, Any],
) -> list[dict[str, Any]]:
    area = next(item for item in AREA_DEFINITIONS if item["id"] == zone_id)
    origin = area["origin"]
    size = area["size"]
    patches: list[dict[str, Any]] = []
    for dy in range(size["h"]):
        for dx in range(size["w"]):
            x = origin["x"] + dx
            y = origin["y"] + dy
            local = natural_local_state(zone_id, x, y, dx, dy, size, climate, signals, world_layers)
            decoration = decoration_for(weights, (zone_id, x, y, "decoration"))
            patches.append(
                {
                    "x": x,
                    "y": y,
                    "zone": zone_id,
                    "terrain": terrain_for(climate, local, biome_id),
                    "landform": local["landform"],
                    "water": local["water"],
                    "elevation": rounded(local["elevation"]),
                    "slope": rounded(local["slope"]),
                    "moisture": rounded(local["moisture"]),
                    "fertility": rounded(local["fertility"]),
                    "light": rounded(local["light"]),
                    "settlementSuitability": rounded(local["settlementSuitability"]),
                    "humanPressure": rounded(local["humanPressure"]),
                    "condition": local["condition"],
                    "districtId": local["districtId"],
                    "decorationHint": decoration,
                }
            )
    return patches


def add_feature(features: list[dict[str, Any]], date: str, category: str, label: str, sprite: str, intensity: float, role: str) -> None:
    if not label:
        return
    features.append(
        {
            "id": f"{category}:{hash_id(date, category, label)}",
            "date": date,
            "category": category,
            "label": label[:80],
            "sprite": sprite,
            "intensity": rounded(intensity),
            "ecologicalRole": role,
        }
    )


def feature_seeds(reports: list[dict[str, Any]], max_features: int) -> list[dict[str, Any]]:
    features: list[dict[str, Any]] = []
    for report in reports:
        payload = report["payload"]
        date = report["date"]
        for item in payload.get("gravity_map", []) if isinstance(payload.get("gravity_map"), list) else []:
            if not isinstance(item, dict):
                continue
            task = item.get("task") or item.get("task_id") or ""
            constraints = item.get("constraints") if isinstance(item.get("constraints"), list) else []
            weight = sum(severity_weight(c.get("severity")) for c in constraints if isinstance(c, dict))
            add_feature(features, date, "pressure_landform", task, "cave" if weight >= 4 else "stone", weight * 18.0, "課題が岩場や洞窟として地形に険しさを作る")
            energy_sources = item.get("energy_sources") if isinstance(item.get("energy_sources"), list) else []
            for energy in energy_sources:
                if not isinstance(energy, dict):
                    continue
                label = energy.get("name", "")
                etype = energy.get("type", "")
                sprite = "crystal" if etype == "知見" else "flame" if etype == "感情" else "flower"
                add_feature(features, date, "energy_growth", label, sprite, 42.0, "原動力が植生や光源として増える")

        for action in payload.get("antigravity_actions", []) if isinstance(payload.get("antigravity_actions"), list) else []:
            if isinstance(action, dict):
                add_feature(features, date, "pathway", action.get("target_task") or action.get("action", ""), "bridge", 56.0, "反重力アクションが渡れる道や橋になる")

        for insight in payload.get("insights", []) if isinstance(payload.get("insights"), list) else []:
            if isinstance(insight, dict):
                add_feature(features, date, "insight_crystal", insight.get("finding", ""), "crystal", 62.0, "気づきが結晶化し、見通しを強める")

        emotions = payload.get("emotion_flow") if isinstance(payload.get("emotion_flow"), list) else []
        for emotion in emotions:
            if not isinstance(emotion, dict):
                continue
            sentiment = number(emotion.get("sentiment"))
            sprite = "flower" if sentiment > 0.45 else "flame" if sentiment > 0 else "mist"
            add_feature(features, date, "emotional_weather", emotion.get("emotion", ""), sprite, abs(sentiment) * 70.0, "感情が天候や季節色になる")

        family = payload.get("family_digest") if isinstance(payload.get("family_digest"), dict) else {}
        for highlight in family.get("highlights", []) if isinstance(family.get("highlights"), list) else []:
            if isinstance(highlight, dict):
                add_feature(features, date, "hearth_life", highlight.get("event", ""), "farm", 58.0, "家族の出来事が生活圏の植生を濃くする")

    features.sort(key=lambda item: item["intensity"], reverse=True)
    return features[:max_features]


def structure_kind(feature: dict[str, Any]) -> dict[str, Any]:
    category = feature.get("category", "")
    sprite = feature.get("sprite", "stone")
    if category == "pressure_landform":
        return {"kind": "constraint_massif", "sprite": sprite, "w": 4, "h": 4, "density": "heavy"}
    if category == "insight_crystal":
        return {"kind": "open_chapel", "sprite": "crystal", "w": 4, "h": 3, "density": "medium"}
    if category == "pathway":
        return {"kind": "bridge_station", "sprite": "bridge", "w": 5, "h": 2, "density": "medium"}
    if category == "hearth_life":
        return {"kind": "hearth_cluster", "sprite": "farm", "w": 4, "h": 3, "density": "medium"}
    if category == "energy_growth":
        if sprite == "flame":
            return {"kind": "ember_square", "sprite": "flame", "w": 3, "h": 3, "density": "medium"}
        if sprite == "crystal":
            return {"kind": "open_chapel", "sprite": "crystal", "w": 4, "h": 3, "density": "medium"}
        return {"kind": "garden_block", "sprite": "flower", "w": 3, "h": 2, "density": "light"}
    if category == "emotional_weather":
        return {"kind": "weather_node", "sprite": sprite, "w": 2, "h": 2, "density": "light"}
    return {"kind": "memory_block", "sprite": sprite, "w": 2, "h": 2, "density": "light"}


def structure_position(
    feature: dict[str, Any],
    map_size: dict[str, int],
    width: int,
    height: int,
    world_layers: dict[str, Any],
) -> tuple[int, int]:
    category = feature.get("category", "")
    label = feature.get("label", "")
    districts = {item["id"]: item for item in world_layers["settlements"]["districts"]}
    hydrology = world_layers["hydrology"]

    if category == "pressure_landform":
        if feature.get("sprite") == "cave":
            cx, cy, spread = map_x(22), map_y(18), map_len(12)
        else:
            cx, cy, spread = map_x(34), map_y(28), map_len(14)
    elif category == "insight_crystal":
        cx, cy, spread = map_x(72), map_y(24), map_len(12)
    elif category == "pathway":
        river = hydrology["rivers"][0]
        point = nearest_point(64, 64, sample_polyline(river["points"], step=7.0))
        cx, cy, spread = point["x"], point["y"], 16
    elif category == "hearth_life" or any(term in label for term in ("家族", "妻", "沙也香", "蒼馬", "むぎ", "保育園", "散歩")):
        district = districts.get("district:hearth-plain", {"x": 42, "y": 63})
        cx, cy, spread = district["x"], district["y"], 16
    elif any(term in label for term in ("Saiteki", "傑", "小松田", "Knowbe", "業務", "MTG", "会議", "資料", "フロー", "チーム")):
        district = districts.get("district:work-terrace", {"x": 77, "y": 60})
        cx, cy, spread = district["x"], district["y"], 17
    elif any(term in label for term in ("YouTube", "絵", "描", "ブログ", "創作", "配信", "WBC", "読書")):
        district = districts.get("district:creative-steppe", {"x": 92, "y": 82})
        cx, cy, spread = district["x"], district["y"], 17
    else:
        cx, cy, spread = map_x(64), map_y(64), map_len(24)

    rx = hash_float(feature.get("id", ""), "structure-x") - 0.5
    ry = hash_float(feature.get("id", ""), "structure-y") - 0.5
    x = round(cx + rx * spread * 2)
    y = round(cy + ry * spread * 2)
    return (
        int(clamp(x, 2, map_size["w"] - width - 2)),
        int(clamp(y, 2, map_size["h"] - height - 2)),
    )


def structure_condition(feature: dict[str, Any], signals: dict[str, Any]) -> str:
    category = feature.get("category", "")
    if category in ("hearth_life", "energy_growth"):
        value = signals["settlementHealth"] * 0.46 + signals["recovery"] * 0.24 + signals["agency"] * 0.18 - signals["stress"] * 0.18
    elif category in ("pressure_landform", "emotional_weather"):
        value = 100.0 - signals["stress"] * 0.5 - signals["fatigue"] * 0.28 + signals["repairCapacity"] * 0.22
    else:
        value = signals["repairCapacity"] * 0.52 + signals["agency"] * 0.26 + signals["waterStability"] * 0.14 - signals["maintenanceDebt"] * 0.22
    return condition_key(value)


def structures_from_features(
    features: list[dict[str, Any]],
    signals: dict[str, Any],
    world_layers: dict[str, Any],
    max_structures: int = 34,
) -> list[dict[str, Any]]:
    map_size = MAP_DEFINITION["size"]
    structures: list[dict[str, Any]] = []
    occupied: set[tuple[int, int]] = set()
    kind_counts: dict[str, int] = {}
    max_by_kind = {
        "bridge_station": 5,
        "constraint_massif": 4,
        "open_chapel": 3,
        "crystal_campus": 2,
        "hearth_cluster": 5,
        "ember_square": 3,
        "garden_block": 4,
        "weather_node": 3,
        "memory_block": 2,
    }

    for feature in features:
        spec = structure_kind(feature)
        if kind_counts.get(spec["kind"], 0) >= max_by_kind.get(spec["kind"], 3):
            continue
        width = spec["w"] + int(hash_float(feature["id"], "w") > 0.82)
        height = spec["h"] + int(hash_float(feature["id"], "h") > 0.86)
        x, y = structure_position(feature, map_size, width, height, world_layers)
        placed = False
        for attempt in range(18):
            candidate_x = int(clamp(x + ((attempt * 7) % 11) - 5, 2, map_size["w"] - width - 2))
            candidate_y = int(clamp(y + ((attempt * 5) % 13) - 6, 2, map_size["h"] - height - 2))
            cells = {
                (candidate_x + dx, candidate_y + dy)
                for dx in range(width)
                for dy in range(height)
            }
            if occupied.intersection(cells):
                continue
            occupied.update(cells)
            x, y = candidate_x, candidate_y
            placed = True
            break
        if not placed:
            continue

        structures.append(
            {
                "id": f"structure:{hash_id(feature['id'])}",
                "featureId": feature["id"],
                "label": feature["label"],
                "kind": spec["kind"],
                "sprite": spec["sprite"],
                "density": spec["density"],
                "x": x,
                "y": y,
                "w": width,
                "h": height,
                "intensity": feature["intensity"],
                "condition": structure_condition(feature, signals),
                "supportingSignal": spec["kind"].split("_", 1)[0],
            }
        )
        kind_counts[spec["kind"]] = kind_counts.get(spec["kind"], 0) + 1
        if len(structures) >= max_structures:
            break

    return sorted(structures, key=lambda item: item["x"] + item["y"])


def occupied_cells_for(structures: list[dict[str, Any]]) -> set[tuple[int, int]]:
    cells: set[tuple[int, int]] = set()
    for item in structures:
        for dx in range(int(item["w"])):
            for dy in range(int(item["h"])):
                cells.add((int(item["x"]) + dx, int(item["y"]) + dy))
    return cells


def place_civic_lot(
    occupied: set[tuple[int, int]],
    district: dict[str, Any],
    spec: dict[str, Any],
    index: int,
    map_size: dict[str, int],
) -> tuple[int, int] | None:
    width = spec["w"]
    height = spec["h"]
    radius = max(number(district.get("radius"), 10), 4.0)
    base_angle = hash_float(district["id"], spec["kind"], index, "angle") * math.tau
    base_distance = radius * (0.22 + hash_float(district["id"], spec["kind"], index, "distance") * 0.68)
    base_x = district["x"] + math.cos(base_angle) * base_distance
    base_y = district["y"] + math.sin(base_angle) * base_distance * 0.78

    for attempt in range(24):
        angle = base_angle + attempt * 0.85
        distance = base_distance + (attempt % 5 - 2) * 2.2
        x = int(clamp(round(base_x + math.cos(angle) * (attempt // 5)), 2, map_size["w"] - width - 2))
        y = int(clamp(round(base_y + math.sin(angle) * (attempt // 5)), 2, map_size["h"] - height - 2))
        cells = {(x + dx, y + dy) for dx in range(width) for dy in range(height)}
        if not occupied.intersection(cells):
            occupied.update(cells)
            return x, y
    return None


def civic_structures(
    world_layers: dict[str, Any],
    signals: dict[str, Any],
    existing: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    map_size = MAP_DEFINITION["size"]
    occupied = occupied_cells_for(existing)
    result: list[dict[str, Any]] = []
    district_specs = {
        "district:hearth-plain": [
            {"kind": "residential_block", "label": "住居区画", "sprite": "farm", "w": 3, "h": 2, "count": 5, "density": "dense"},
            {"kind": "field_block", "label": "畑と庭", "sprite": "flower", "w": 4, "h": 2, "count": 3, "density": "open"},
            {"kind": "market_yard", "label": "共同広場", "sprite": "crates", "w": 3, "h": 3, "count": 1, "density": "medium"},
        ],
        "district:work-terrace": [
            {"kind": "workshop_block", "label": "工房区画", "sprite": "board", "w": 3, "h": 3, "count": 4, "density": "dense"},
            {"kind": "storage_yard", "label": "資材置き場", "sprite": "crates", "w": 3, "h": 2, "count": 2, "density": "medium"},
            {"kind": "clinic_tent", "label": "休息所", "sprite": "tent", "w": 2, "h": 2, "count": 1 + int(signals["fatigue"] > 64), "density": "light"},
        ],
        "district:creative-steppe": [
            {"kind": "studio_block", "label": "創作工房", "sprite": "flame", "w": 3, "h": 2, "count": 4, "density": "dense"},
            {"kind": "festival_square", "label": "火花の広場", "sprite": "flag", "w": 4, "h": 3, "count": 1, "density": "open"},
            {"kind": "watch_post", "label": "見張り台", "sprite": "watchtower", "w": 2, "h": 2, "count": 1, "density": "light"},
        ],
    }

    for district in world_layers["settlements"]["districts"]:
        specs = district_specs.get(district["id"], [])
        condition = district.get("condition", "maintained")
        for spec in specs:
            for index in range(spec["count"]):
                placed = place_civic_lot(occupied, district, spec, index, map_size)
                if placed is None:
                    continue
                x, y = placed
                intensity = clamp(signals["connection"] * 0.35 + signals["agency"] * 0.28 + signals["recovery"] * 0.18 + hash_float(district["id"], spec["kind"], index) * 22.0)
                result.append(
                    {
                        "id": f"civic:{hash_id(district['id'], spec['kind'], index)}",
                        "featureId": district["id"],
                        "label": f"{district['label']}・{spec['label']}",
                        "kind": spec["kind"],
                        "sprite": spec["sprite"],
                        "density": spec["density"],
                        "x": x,
                        "y": y,
                        "w": spec["w"],
                        "h": spec["h"],
                        "intensity": rounded(intensity),
                        "condition": condition,
                        "supportingSignal": district.get("sourceSignal", "settlement"),
                        "civic": True,
                    }
                )
    return sorted(result, key=lambda item: item["x"] + item["y"])


def transit_network(structures: list[dict[str, Any]], world_layers: dict[str, Any]) -> dict[str, Any]:
    hubs = sorted(structures, key=lambda item: item["intensity"], reverse=True)[:16]
    districts = world_layers["settlements"]["districts"]
    hearth = next((item for item in districts if item["id"] == "district:hearth-plain"), {"x": 42, "y": 63})
    work = next((item for item in districts if item["id"] == "district:work-terrace"), {"x": 77, "y": 60})
    creative = next((item for item in districts if item["id"] == "district:creative-steppe"), {"x": 92, "y": 82})
    rail_path = [
        map_point(8, 76),
        {"x": round(hearth["x"] - map_len(8), 2), "y": round(hearth["y"] + map_len(6), 2)},
        map_point(59, 66),
        {"x": work["x"], "y": round(work["y"] + map_len(6), 2)},
        {"x": creative["x"], "y": round(creative["y"] + map_len(4), 2)},
        map_point(117, 101),
    ]
    footpaths = []
    for index, hub in enumerate(hubs[:10]):
        cx = hub["x"] + hub["w"] // 2
        cy = hub["y"] + hub["h"] // 2
        nearest = min(rail_path, key=lambda p: abs(p["x"] - cx) + abs(p["y"] - cy))
        footpaths.append(
            {
                "id": f"path:{index}",
                "type": "path",
                "points": [{"x": cx, "y": cy}, {"x": nearest["x"], "y": nearest["y"]}],
            }
        )
    agents = [
        {
            "id": "firefly-loop",
            "type": "firefly",
            "points": [
                {"x": hearth["x"], "y": hearth["y"]},
                {"x": work["x"], "y": work["y"]},
                {"x": creative["x"], "y": creative["y"]},
                {"x": world_layers["hydrology"]["lakes"][0]["x"], "y": world_layers["hydrology"]["lakes"][0]["y"]},
            ],
            "speed": 0.018,
        }
    ]
    district_points = [hearth, work, creative]
    for index, district in enumerate(district_points):
        pump = next(
            (item for item in world_layers["hydrology"]["pumps"] if item["serves"] == district["id"]),
            None,
        )
        nearest_rail = min(rail_path, key=lambda p: abs(p["x"] - district["x"]) + abs(p["y"] - district["y"]))
        if pump:
            agents.append(
                {
                    "id": f"resident-water-{index}",
                    "type": "resident",
                    "points": [
                        {"x": round(district["x"] - map_len(3), 2), "y": round(district["y"] + map_len(1), 2)},
                        {"x": pump["x"], "y": pump["y"]},
                        {"x": round(district["x"] + map_len(4), 2), "y": round(district["y"] - map_len(2), 2)},
                    ],
                    "speed": 0.013 + index * 0.002,
                }
            )
        agents.append(
            {
                "id": f"resident-commute-{index}",
                "type": "resident",
                "points": [
                    {"x": district["x"], "y": district["y"]},
                    {"x": nearest_rail["x"], "y": nearest_rail["y"]},
                    {"x": round(district["x"] + map_len(2), 2), "y": round(district["y"] + map_len(3), 2)},
                ],
                "speed": 0.011 + index * 0.002,
            }
        )

    return {
        "rail": [
            {
                "id": "main-memory-rail",
                "type": "rail",
                "points": rail_path,
                "speed": 0.045,
                "vehicleLabel": "思考列車",
            }
        ],
        "paths": footpaths,
        "agents": agents,
    }


def zone_states(
    totals: dict[str, Any],
    base_climate: dict[str, float],
    signals: dict[str, Any],
    world_layers: dict[str, Any],
) -> list[dict[str, Any]]:
    zones: list[dict[str, Any]] = []
    for area in AREA_DEFINITIONS:
        zone_climate = adjusted_zone_climate(base_climate, area["id"], totals)
        selector_zone = "global" if area["id"] == "world" else area["id"]
        biome_id = select_biome(zone_climate, totals, selector_zone)
        biome = BIOME_CATALOG[biome_id]
        weights = spawn_weights(zone_climate, totals)
        zones.append(
            {
                "id": area["id"],
                "label": area["label"],
                "origin": area["origin"],
                "size": area["size"],
                "biome": {
                    "id": biome_id,
                    "label": biome["label"],
                    "summary": biome["summary"],
                    "terrain": biome["terrain"],
                    "flora": biome["flora"],
                    "fauna": biome["fauna"],
                    "landforms": biome["landforms"],
                    "palette": biome["palette"],
                    "ambient": biome["ambient"],
                },
                "climate": zone_climate,
                "spawnWeights": weights,
                "patches": zone_patches(area["id"], biome_id, zone_climate, weights, signals, world_layers),
            }
        )
    return zones


def build_biome_state(reports: list[dict[str, Any]], max_features: int) -> dict[str, Any]:
    metrics = [report_metrics(report) for report in reports]
    totals = aggregate_metrics(metrics)
    climate = climate_from_totals(totals)
    signals = diary_signals_from_totals(totals, climate)
    world_layers = build_world_layers(climate, totals, signals)
    primary_biome_id = select_biome(climate, totals, "global")
    primary_biome = BIOME_CATALOG[primary_biome_id]
    dates = [report["date"] for report in reports if report["date"]]
    topic_hits = totals["topicHits"]
    dominant_topics = [
        {"id": topic, "score": count}
        for topic, count in sorted(topic_hits.items(), key=lambda item: item[1], reverse=True)
        if count > 0
    ]

    features = feature_seeds(reports, max_features)
    feature_structures = structures_from_features(features, signals, world_layers)
    structures = sorted(
        feature_structures + civic_structures(world_layers, signals, feature_structures),
        key=lambda item: item["x"] + item["y"],
    )

    return {
        "source": "pomera_diary_reports",
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "period": {"start": min(dates) if dates else "", "end": max(dates) if dates else ""},
        "sourceReports": [{"date": report["date"], "path": report["path"], "diary": report["diary"]} for report in reports],
        "concept": {
            "title": "Pomera Biome",
            "description": "日記の量、感情、重力、気づき、家族・仕事・創作テーマから、気候・水循環・集落状態を生成する状態データ。",
            "rendererContract": "Phaser側では diarySignals と worldLayers を自然法則、zones[].patches をタイル地形、features/structures/transit を出来事・建造物・動きとして読む。",
        },
        "globalBiome": {
            "id": primary_biome_id,
            "label": primary_biome["label"],
            "summary": primary_biome["summary"],
            "dominantLook": {
                "terrain": primary_biome["terrain"],
                "flora": primary_biome["flora"],
                "fauna": primary_biome["fauna"],
                "landforms": primary_biome["landforms"],
                "palette": primary_biome["palette"],
                "ambient": primary_biome["ambient"],
            },
        },
        "climate": climate,
        "diarySignals": signals,
        "worldLayers": world_layers,
        "ecology": {
            "dominantTopics": dominant_topics,
            "totals": {
                key: value
                for key, value in totals.items()
                if key not in ("topicHits", "contextCounts", "signalTermHits", "constraintTypeHits")
            },
            "topicHits": topic_hits,
            "signalTermHits": totals["signalTermHits"],
            "constraintTypeHits": totals["constraintTypeHits"],
            "contextCounts": totals["contextCounts"],
        },
        "zones": zone_states(totals, climate, signals, world_layers),
        "features": features,
        "structures": structures,
        "transit": transit_network(structures, world_layers),
        "rendererHints": {
            "projection": "isometric",
            "tileWidth": 64,
            "tileHeight": 32,
            "mapSize": MAP_DEFINITION["size"],
            "layout": "single_contiguous_map",
            "spritesPath": "assets/thought_world",
            "preferredSpriteKeys": [
                "diary",
                "tree",
                "flower",
                "mist",
                "crystal",
                "flame",
                "stone",
                "cave",
                "farm",
                "bridge",
                "person",
                "board",
                "ore",
                "flag",
                "tent",
            ],
        },
    }


def write_outputs(data: dict[str, Any], json_path: Path, js_path: Path | None) -> None:
    payload = json.dumps(data, ensure_ascii=False, indent=2)
    json_path.parent.mkdir(parents=True, exist_ok=True)
    json_path.write_text(payload + "\n", encoding="utf-8")
    if js_path:
        js_path.parent.mkdir(parents=True, exist_ok=True)
        js_path.write_text(
            "// Generated by scripts/generate_biome_state.py\n"
            "// Source: Pomera diary analysis reports.\n"
            f"window.BIOME_STATE = {payload};\n",
            encoding="utf-8",
        )


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate biome_state.json from diary analysis reports")
    parser.add_argument("--reports-glob", default="reports/*_report.md", help="Report glob relative to project root")
    parser.add_argument("--report", action="append", default=[], help="Additional report path")
    parser.add_argument("--include-daily-report", action="store_true", help="Also include daily_report.md")
    parser.add_argument("--diary-dir", default=str(ROOT_DIR / "diary"), help="Diary directory")
    parser.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON), help="Output JSON path")
    parser.add_argument("--output-js", default=str(DEFAULT_OUTPUT_JS), help="Output browser JS path")
    parser.add_argument("--no-js", action="store_true", help="Do not write biome_state.js")
    parser.add_argument("--max-features", type=int, default=220, help="Maximum ecological feature seeds")
    args = parser.parse_args()

    report_paths = resolve_report_paths(args.reports_glob, args.report, args.include_daily_report)
    if not report_paths:
        raise SystemExit("No report files found")

    diary_dir = Path(args.diary_dir)
    if not diary_dir.is_absolute():
        diary_dir = ROOT_DIR / diary_dir

    reports = load_reports(report_paths, diary_dir)
    data = build_biome_state(reports, args.max_features)
    output_json = Path(args.output_json)
    if not output_json.is_absolute():
        output_json = ROOT_DIR / output_json
    output_js = None if args.no_js else Path(args.output_js)
    if output_js and not output_js.is_absolute():
        output_js = ROOT_DIR / output_js
    write_outputs(data, output_json, output_js)

    print(
        "wrote {json_path}: {days} reports, {features} features, primary biome={biome}".format(
            json_path=output_json,
            days=len(reports),
            features=len(data["features"]),
            biome=data["globalBiome"]["label"],
        )
    )
    if output_js:
        print(f"wrote {output_js}")


if __name__ == "__main__":
    main()
