import logging
import os
import time
from pathlib import Path

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

logger = logging.getLogger(__name__)

DEFAULT_STORE_DISPLAY_NAME = "support-kb-store"
MAX_TOKENS_PER_CHUNK = 500
MAX_OVERLAP_TOKENS = 50


def get_client() -> genai.Client:
    """Create a Gemini client from API_KEY or GEMINI_API_KEY."""
    api_key = os.getenv("API_KEY") or os.getenv("GEMINI_API_KEY")
    if not api_key:
        raise ValueError("Missing API_KEY (or GEMINI_API_KEY) environment variable.")
    return genai.Client(api_key=api_key)


def get_or_create_store(
    client: genai.Client,
    store_name: str | None = None,
    display_name: str = DEFAULT_STORE_DISPLAY_NAME,
) -> str:
    """Return an existing File Search Store or create a new one."""
    if store_name:
        return store_name

    for store in client.file_search_stores.list():
        if store.display_name == display_name and store.name:
            logger.info("Reusing existing File Search Store: %s", store.name)
            return store.name

    created = client.file_search_stores.create(config={"display_name": display_name})
    if not created.name:
        raise RuntimeError("Gemini API did not return a File Search Store name.")
    logger.info("Created new File Search Store: %s", created.name)
    return created.name


def estimate_chunks(
    text: str,
    max_tokens: int = MAX_TOKENS_PER_CHUNK,
    overlap: int = MAX_OVERLAP_TOKENS,
) -> int:
    """Estimate chunk count using ~4 chars/token for logging visibility."""
    approx_tokens = max(1, len(text) // 4)
    step = max(1, max_tokens - overlap)
    return max(1, (approx_tokens + step - 1) // step)


def upload_markdown_file(
    client: genai.Client,
    store_name: str,
    file_path: Path,
    display_name: str,
    max_retries: int = 4,
) -> str | None:
    """Upload a Markdown file into the Gemini File Search Store with chunking."""
    config = types.UploadToFileSearchStoreConfig(
        display_name=display_name,
        mime_type="text/markdown",
        chunking_config=types.ChunkingConfig(
            white_space_config=types.WhiteSpaceConfig(
                max_tokens_per_chunk=MAX_TOKENS_PER_CHUNK,
                max_overlap_tokens=MAX_OVERLAP_TOKENS,
            )
        ),
    )

    for attempt in range(max_retries):
        try:
            operation = client.file_search_stores.upload_to_file_search_store(
                file_search_store_name=store_name,
                file=str(file_path),
                config=config,
            )
            while not operation.done:
                time.sleep(2)
                operation = client.operations.get(operation)

            if operation.error:
                raise RuntimeError(f"Indexing failed: {operation.error}")

            doc_name = getattr(operation.response, "document_name", None)
            return doc_name
        except errors.APIError as exc:
            if exc.code == 429 and attempt < max_retries - 1:
                wait_s = 10 * (attempt + 1)
                logger.warning(
                    "Rate limited uploading %s; retrying in %ds...", display_name, wait_s
                )
                time.sleep(wait_s)
                continue
            raise

    return None


def delete_document(client: genai.Client, document_name: str) -> None:
    """Delete an outdated document and its chunks from the File Search Store."""
    if not document_name:
        return
    try:
        client.file_search_stores.documents.delete(
            name=document_name,
            config={"force": True},
        )
        logger.info("Deleted old document: %s", document_name)
    except errors.APIError as exc:
        if exc.code == 404:
            logger.debug("Document already absent: %s", document_name)
        else:
            logger.warning("Could not delete document %s: %s", document_name, exc)


def upload_directory(
    articles_dir: Path | str = Path("data/articles"),
    store_name: str | None = None,
) -> tuple[str, int, int]:
    """Upload all Markdown files in a directory and log file/chunk totals."""
    client = get_client()
    target_store = get_or_create_store(
        client, store_name or os.getenv("FILE_SEARCH_STORE_NAME") or None
    )

    files = sorted(Path(articles_dir).glob("*.md"))
    total_chunks = 0
    uploaded = 0

    for md_file in files:
        text = md_file.read_text(encoding="utf-8")
        chunks = estimate_chunks(text)
        upload_markdown_file(client, target_store, md_file, display_name=md_file.stem)
        uploaded += 1
        total_chunks += chunks
        logger.info("Uploaded %s (~%d chunks)", md_file.name, chunks)
        # Pace requests for Gemini Free Tier RPM limits.
        time.sleep(0.5)

    logger.info(
        "Upload complete: %d files, ~%d chunks into %s",
        uploaded,
        total_chunks,
        target_store,
    )
    return target_store, uploaded, total_chunks


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    store, file_count, chunk_count = upload_directory()
    print(f"Store: {store} | Files: {file_count} | Estimated chunks: {chunk_count}")
