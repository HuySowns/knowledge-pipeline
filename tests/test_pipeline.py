from change_detector import compute_hash, detect_changes
from scraper import html_to_clean_markdown, slugify_url


def test_slugify_url():
    url = "https://support.optisigns.com/hc/en-us/articles/360051014713-How-to-Use-YouTube-with-OptiSigns"
    assert slugify_url(url, 123) == "360051014713-how-to-use-youtube-with-optisigns"


def test_html_to_clean_markdown_strips_nav_and_keeps_headings_and_code():
    html = """
    <nav>Skip me</nav>
    <h2>Setup Steps</h2>
    <p>Visit <a href="/hc/en-us/articles/123">Guide</a>.</p>
    <pre><code>echo "hello"</code></pre>
    <script>alert(1)</script>
    """
    md = html_to_clean_markdown(html)
    assert "Skip me" not in md
    assert "alert(1)" not in md
    assert "## Setup Steps" in md
    assert "[Guide](/hc/en-us/articles/123)" in md
    assert 'echo "hello"' in md


def test_detect_changes_added_updated_skipped():
    articles = [
        {"id": "1", "slug": "a", "url": "u1", "updated_at": "t1", "content": "same"},
        {"id": "2", "slug": "b", "url": "u2", "updated_at": "t2", "content": "new-v2"},
        {"id": "3", "slug": "c", "url": "u3", "updated_at": "t3", "content": "brand-new"},
    ]
    state = {
        "1": {"hash": compute_hash("same"), "document_name": "doc-1"},
        "2": {"hash": compute_hash("old-v1"), "document_name": "doc-2"},
    }
    added, updated, skipped = detect_changes(articles, state)
    assert [a["id"] for a in added] == ["3"]
    assert [u["id"] for u in updated] == ["2"]
    assert updated[0]["old_document_name"] == "doc-2"
    assert [s["id"] for s in skipped] == ["1"]
