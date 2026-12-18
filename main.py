import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv

from change_detector import DEFAULT_STATE_PATH, detect_changes, load_state, save_state
from scraper import DEFAULT_LIMIT, DEFAULT_OUTPUT_DIR, scrape_to_markdown
from vector_store import (
    delete_document,
    estimate_chunks,
    get_client,
    get_or_create_store,
    upload_markdown_file,
)

load_dotenv()

logger = logging.getLogger(__name__)


def run_pipeline() -> dict[str, int]:
    """Scrape articles, detect content changes, and upload only the delta."""
    limit = int(os.getenv("SCRAPE_LIMIT", str(DEFAULT_LIMIT)))
    articles = scrape_to_markdown(output_dir=DEFAULT_OUTPUT_DIR, limit=limit)
    state = load_state(DEFAULT_STATE_PATH)

    added, updated, skipped = detect_changes(articles, state)
    logger.info(
        "Change detection: added=%d, updated=%d, skipped=%d",
        len(added),
        len(updated),
        len(skipped),
    )

    chunks_processed = 0
    if added or updated:
        client = get_client()
        store_name = get_or_create_store(
            client, os.getenv("FILE_SEARCH_STORE_NAME") or None
        )

        for item in updated:
            if item.get("old_document_name"):
                delete_document(client, item["old_document_name"])
            doc_name = upload_markdown_file(
                client, store_name, Path(item["path"]), display_name=item["slug"]
            )
            chunks_processed += estimate_chunks(item["content"])
            state[item["id"]] = {
                "hash": item["hash"],
                "slug": item["slug"],
                "url": item["url"],
                "updated_at": item["updated_at"],
                "document_name": doc_name,
            }
            time.sleep(0.5)

        for item in added:
            doc_name = upload_markdown_file(
                client, store_name, Path(item["path"]), display_name=item["slug"]
            )
            chunks_processed += estimate_chunks(item["content"])
            state[item["id"]] = {
                "hash": item["hash"],
                "slug": item["slug"],
                "url": item["url"],
                "updated_at": item["updated_at"],
                "document_name": doc_name,
            }
            time.sleep(0.5)

        save_state(state, DEFAULT_STATE_PATH)

    logger.info(
        "Daily sync finished: added=%d, updated=%d, skipped=%d, chunks_processed=%d",
        len(added),
        len(updated),
        len(skipped),
        chunks_processed,
    )
    return {
        "added": len(added),
        "updated": len(updated),
        "skipped": len(skipped),
        "chunks_processed": chunks_processed,
    }


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    summary = run_pipeline()
    print(
        f"Sync complete: added={summary['added']}, "
        f"updated={summary['updated']}, skipped={summary['skipped']}, "
        f"chunks={summary['chunks_processed']}"
    )
