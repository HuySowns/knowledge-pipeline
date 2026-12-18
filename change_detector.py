import hashlib
import json
from pathlib import Path
from typing import Any

DEFAULT_STATE_PATH = Path("data/state.json")


def compute_hash(content: str) -> str:
    """Return SHA-256 hex digest for article Markdown content."""
    return hashlib.sha256(content.encode("utf-8")).hexdigest()


def load_state(state_path: Path | str = DEFAULT_STATE_PATH) -> dict[str, dict[str, Any]]:
    """Load persisted article state (hash and remote document_name)."""
    path = Path(state_path)
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_state(
    state: dict[str, dict[str, Any]],
    state_path: Path | str = DEFAULT_STATE_PATH,
) -> None:
    """Persist article state atomically enough for single-job runs."""
    path = Path(state_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2, sort_keys=True), encoding="utf-8")


def detect_changes(
    articles: list[dict[str, Any]],
    state: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Classify scraped articles into added, updated, and skipped."""
    added: list[dict[str, Any]] = []
    updated: list[dict[str, Any]] = []
    skipped: list[dict[str, Any]] = []

    for article in articles:
        article_id = str(article["id"])
        content_hash = compute_hash(article["content"])
        enriched = {**article, "hash": content_hash}

        prev = state.get(article_id)
        if prev is None:
            added.append(enriched)
        elif prev.get("hash") != content_hash:
            enriched["old_document_name"] = prev.get("document_name")
            updated.append(enriched)
        else:
            skipped.append(enriched)

    return added, updated, skipped
