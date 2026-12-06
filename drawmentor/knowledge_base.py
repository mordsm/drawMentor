from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from drawmentor.skill_graph import normalize_skill_id

KB_PATH = Path(__file__).parent / "data" / "knowledge_base.json"


@lru_cache(maxsize=1)
def _load_raw_kb() -> dict[str, Any]:
    return json.loads(KB_PATH.read_text(encoding="utf-8"))


def get_knowledge_base() -> dict[str, Any]:
    return _load_raw_kb()


def list_exercises(
    *,
    skill_id: str | None = None,
    difficulty_level: int | None = None,
) -> list[dict[str, Any]]:
    items = list(_load_raw_kb().get("exercises", []))
    if skill_id:
        canon = normalize_skill_id(skill_id)
        items = [
            ex for ex in items
            if normalize_skill_id(ex.get("skill_id", "")) == canon
            or ex.get("skill_id", "").startswith(canon)
        ]
    if difficulty_level is not None:
        items = [ex for ex in items if int(ex.get("difficulty_level", 1)) == int(difficulty_level)]
    return items


def list_techniques(*, skill_id: str | None = None) -> list[dict[str, Any]]:
    items = list(_load_raw_kb().get("techniques", []))
    if skill_id:
        canon = normalize_skill_id(skill_id)
        items = [
            t for t in items
            if normalize_skill_id(t.get("skill_id", "")) == canon
            or t.get("skill_id", "").startswith(canon)
        ]
    return items


def list_common_mistakes(*, skill_id: str | None = None) -> list[dict[str, Any]]:
    items = list(_load_raw_kb().get("common_mistakes", []))
    if skill_id:
        canon = normalize_skill_id(skill_id)
        items = [
            m for m in items
            if normalize_skill_id(m.get("skill_id", "")) == canon
            or m.get("skill_id", "").startswith(canon)
        ]
    return items


def list_teaching_rules() -> list[dict[str, Any]]:
    return list(_load_raw_kb().get("teaching_rules", []))


def search_knowledge_base(query: str) -> dict[str, Any]:
    q = (query or "").strip().lower()
    kb = _load_raw_kb()
    if not q:
        return {
            "query": query,
            "techniques": kb.get("techniques", []),
            "exercises": kb.get("exercises", []),
            "common_mistakes": kb.get("common_mistakes", []),
            "teaching_rules": kb.get("teaching_rules", []),
        }

    def _matches(entry: dict[str, Any]) -> bool:
        blob = json.dumps(entry, ensure_ascii=False).lower()
        return q in blob

    return {
        "query": query,
        "techniques": [item for item in kb.get("techniques", []) if _matches(item)],
        "exercises": [item for item in kb.get("exercises", []) if _matches(item)],
        "common_mistakes": [item for item in kb.get("common_mistakes", []) if _matches(item)],
        "teaching_rules": [item for item in kb.get("teaching_rules", []) if _matches(item)],
    }
