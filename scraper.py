import logging
import os
import re
from pathlib import Path
from typing import Any

import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

ZENDESK_ARTICLES_URL = (
    "https://support.optisigns.com/api/v2/help_center/en-us/articles.json"
)
ZENDESK_ARTICLE_DETAIL_URL = (
    "https://support.optisigns.com/api/v2/help_center/en-us/articles/{article_id}.json"
)
# Ensure core YouTube guide is included even when scraping a 40-article subset.
PINNED_ARTICLE_IDS = [360051014713]
DEFAULT_OUTPUT_DIR = Path("data/articles")
DEFAULT_LIMIT = 40

logger = logging.getLogger(__name__)


def slugify_url(html_url: str, article_id: int) -> str:
    """Create a filesystem-safe slug from the Zendesk article URL."""
    tail = html_url.rstrip("/").split("/")[-1]
    slug = re.sub(r"[^a-z0-9-]+", "-", tail.lower()).strip("-")
    return slug or f"article-{article_id}"


def html_to_clean_markdown(html: str) -> str:
    """Strip non-content tags and convert article HTML to clean Markdown."""
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "nav", "aside", "footer", "noscript"]):
        tag.decompose()

    markdown_text = md(
        str(soup),
        heading_style="ATX",
        bullets="-",
        code_language="",
    )
    # Collapse 3+ consecutive newlines into 2 for readable Markdown.
    cleaned = re.sub(r"\n{3,}", "\n\n", markdown_text).strip()
    return cleaned


def fetch_articles(
    limit: int = DEFAULT_LIMIT,
    per_page: int = 50,
    timeout: int = 20,
) -> list[dict[str, Any]]:
    """Fetch published non-empty articles from OptiSigns Zendesk Help Center API."""
    articles: list[dict[str, Any]] = []
    seen_urls: set[str] = set()
    next_url: str | None = f"{ZENDESK_ARTICLES_URL}?per_page={per_page}"

    while next_url and len(articles) < limit:
        resp = requests.get(next_url, timeout=timeout)
        resp.raise_for_status()
        payload = resp.json()

        for item in payload.get("articles", []):
            if item.get("draft") or not item.get("body"):
                continue
            html_url = item.get("html_url", "").strip()
            if not html_url or html_url in seen_urls:
                continue

            seen_urls.add(html_url)
            articles.append(item)
            if len(articles) >= limit:
                break

        next_url = payload.get("next_page")

    for pinned_id in PINNED_ARTICLE_IDS:
        if any(a.get("id") == pinned_id for a in articles):
            continue
        resp = requests.get(
            ZENDESK_ARTICLE_DETAIL_URL.format(article_id=pinned_id),
            timeout=timeout,
        )
        if resp.ok:
            item = resp.json().get("article", {})
            html_url = item.get("html_url", "").strip()
            if item.get("body") and html_url and html_url not in seen_urls:
                seen_urls.add(html_url)
                articles.append(item)

    return articles


def scrape_to_markdown(
    output_dir: Path | str = DEFAULT_OUTPUT_DIR,
    limit: int = DEFAULT_LIMIT,
) -> list[dict[str, Any]]:
    """Scrape articles and write each as <slug>.md with its Article URL header."""
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    logger.info("Fetching up to %d articles from %s", limit, ZENDESK_ARTICLES_URL)
    raw_articles = fetch_articles(limit=limit)

    saved: list[dict[str, Any]] = []
    errors = 0

    for item in raw_articles:
        article_id = item["id"]
        title = (item.get("title") or f"Article {article_id}").strip()
        html_url = item["html_url"].strip()
        slug = slugify_url(html_url, article_id)

        try:
            body_md = html_to_clean_markdown(item["body"])
            if not body_md:
                logger.warning("Skipping empty converted body for %s", html_url)
                continue

            content = f"# {title}\n\nArticle URL: {html_url}\n\n{body_md}\n"
            file_path = out_path / f"{slug}.md"
            file_path.write_text(content, encoding="utf-8")

            saved.append(
                {
                    "id": str(article_id),
                    "slug": slug,
                    "title": title,
                    "url": html_url,
                    "updated_at": item.get("updated_at") or "",
                    "path": str(file_path),
                    "content": content,
                }
            )
        except Exception as exc:
            errors += 1
            logger.exception("Failed processing article %s: %s", html_url, exc)

    logger.info(
        "Scraping complete: %d saved, %d errors (output: %s)",
        len(saved),
        errors,
        out_path,
    )
    return saved


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )
    target_limit = int(os.getenv("SCRAPE_LIMIT", str(DEFAULT_LIMIT)))
    results = scrape_to_markdown(limit=target_limit)
    print(f"Scraped {len(results)} articles into {DEFAULT_OUTPUT_DIR}")
