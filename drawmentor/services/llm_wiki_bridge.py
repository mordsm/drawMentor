from __future__ import annotations

import os
from pathlib import Path
from typing import Any

DEFAULT_WIKI_ROOT = Path(os.environ.get("LLM_WIKI_PATH", r"C:\workspace\llm_wiki"))
SEARCH_SUBDIRS = ("wiki", "shared", "mocs", "20_Research", "10_Projects")


class LLMWikiBridge:
    """Optional, strictly read-only, decoupled bridge to a local llm_wiki vault.

    DrawMentor NEVER depends on llm_wiki databases or internal code; if the vault
    is absent or contains no matching notes, this bridge returns gracefully.
    """

    def __init__(self, wiki_root: Path | None = None) -> None:
        self.wiki_root = wiki_root or DEFAULT_WIKI_ROOT

    def status(self) -> dict[str, Any]:
        exists = self.wiki_root.exists() and self.wiki_root.is_dir()
        note_count = 0
        if exists:
            for sub in SEARCH_SUBDIRS:
                d = self.wiki_root / sub
                if d.exists() and d.is_dir():
                    note_count += sum(1 for _ in d.rglob("*.md"))
        return {
            "available": exists,
            "decoupled_mode": "read_only_markdown_scan",
            "wiki_root": str(self.wiki_root),
            "indexed_markdown_notes": note_count,
        }

    def search_notes(self, query: str, *, limit: int = 5) -> dict[str, Any]:
        info = self.status()
        if not info["available"]:
            return {**info, "query": query, "matches": []}

        terms = [t.strip().lower() for t in (query or "").split() if len(t.strip()) >= 2]
        if not terms:
            return {**info, "query": query, "matches": []}

        matches: list[dict[str, Any]] = []
        for sub in SEARCH_SUBDIRS:
            d = self.wiki_root / sub
            if not (d.exists() and d.is_dir()):
                continue
            for md_file in d.rglob("*.md"):
                try:
                    text = md_file.read_text(encoding="utf-8", errors="ignore")
                except OSError:
                    continue
                lowered = text.lower()
                hits = sum(1 for term in terms if term in lowered)
                if hits == 0:
                    continue
                first_heading = next(
                    (line.lstrip("# ").strip() for line in text.splitlines() if line.strip().startswith("#")),
                    md_file.stem,
                )
                snippet = " ".join(text.split())[:220]
                matches.append(
                    {
                        "title": first_heading,
                        "relative_path": str(md_file.relative_to(self.wiki_root)).replace("\\", "/"),
                        "score": hits,
                        "snippet": snippet,
                    }
                )

        matches.sort(key=lambda item: (-item["score"], item["title"]))
        return {**info, "query": query, "matches": matches[:limit]}
