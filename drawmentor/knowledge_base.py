from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path
from typing import Any
from uuid import uuid4

from drawmentor.skill_graph import normalize_skill_id

KB_PATH = Path(__file__).parent / "data" / "knowledge_base.json"
CUSTOM_KB_PATH = Path(__file__).parent / "data" / "knowledge_base_custom.json"
VALID_SECTIONS = ("techniques", "exercises", "common_mistakes", "teaching_rules")


@lru_cache(maxsize=1)
def _load_base_kb() -> dict[str, Any]:
    return json.loads(KB_PATH.read_text(encoding="utf-8"))


def _load_custom_kb() -> dict[str, list[dict[str, Any]]]:
    if not CUSTOM_KB_PATH.exists():
        return {s: [] for s in VALID_SECTIONS}
    try:
        raw = json.loads(CUSTOM_KB_PATH.read_text(encoding="utf-8"))
        return {s: list(raw.get(s, [])) for s in VALID_SECTIONS}
    except Exception:
        return {s: [] for s in VALID_SECTIONS}


def _save_custom_kb(data: dict[str, list[dict[str, Any]]]) -> None:
    CUSTOM_KB_PATH.parent.mkdir(parents=True, exist_ok=True)
    CUSTOM_KB_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_raw_kb() -> dict[str, Any]:
    base = _load_base_kb()
    custom = _load_custom_kb()
    merged: dict[str, Any] = {"version": base.get("version", "1.0")}
    for sec in VALID_SECTIONS:
        merged[sec] = [*base.get(sec, []), *custom.get(sec, [])]
    return merged


def get_knowledge_base() -> dict[str, Any]:
    return _load_raw_kb()


def add_custom_entry(section: str, entry: dict[str, Any]) -> dict[str, Any]:
    if section not in VALID_SECTIONS:
        raise ValueError(f"Unsupported knowledge base section: {section}")
    custom = _load_custom_kb()
    id_key = {
        "techniques": "id",
        "exercises": "exercise_id",
        "common_mistakes": "mistake_id",
        "teaching_rules": "rule_id",
    }[section]
    item = dict(entry)
    if not item.get(id_key):
        item[id_key] = f"custom_{section[:4]}_{uuid4().hex[:8]}"
    if item.get("skill_id"):
        item["skill_id"] = normalize_skill_id(str(item["skill_id"]))
    item["is_custom"] = True
    custom[section].append(item)
    _save_custom_kb(custom)
    return item


def delete_custom_entry(section: str, entry_id: str) -> bool:
    if section not in VALID_SECTIONS:
        raise ValueError(f"Unsupported knowledge base section: {section}")
    id_key = {
        "techniques": "id",
        "exercises": "exercise_id",
        "common_mistakes": "mistake_id",
        "teaching_rules": "rule_id",
    }[section]
    custom = _load_custom_kb()
    before = len(custom[section])
    custom[section] = [item for item in custom[section] if item.get(id_key) != entry_id]
    if len(custom[section]) == before:
        return False
    _save_custom_kb(custom)
    return True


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
