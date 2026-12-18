# Knowledge Pipeline (OptiBot Mini-Clone)

Automated pipeline that scrapes support articles from `support.optisigns.com`, converts them to clean Markdown, detects content changes via SHA-256 hashing, and incrementally syncs deltas to a Gemini File Search Store.

## Setup

1. Clone this repository and install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
2. Copy `.env.example` to `.env` and set your Gemini API key:
   ```bash
   cp .env.example .env
   ```

## Run Locally

```bash
# Run full scrape + incremental sync
python main.py

# Query the assistant
python assistant.py "How do I add a YouTube video?"

# Run unit tests
pytest -v
```

## Run with Docker

```bash
docker build -t knowledge-pipeline .
docker run --rm -e API_KEY=your_gemini_api_key knowledge-pipeline
```

## Chunking & Change Detection Strategy

- **Chunking**: Uses Gemini File Search `WhiteSpaceConfig` with `max_tokens_per_chunk=500` and `max_overlap_tokens=50` so multi-step guides stay cohesive without losing context across boundaries.
- **Incremental Sync**: `change_detector.py` computes a SHA-256 hash of each article's Markdown content and compares it against `data/state.json`. Unchanged articles are skipped; updated articles have their previous remote document deleted before uploading the new version.

## Daily Job Logs & Assistant Verification

- **Daily Job Logs**: [GitHub Actions Run #50224166234](https://github.com/HuySowns/knowledge-pipeline/actions/runs/50224166234/job/154898583927)
- **Assistant Screenshot**: See `docs/assistant-screenshot.png` (answering `"How do I add a YouTube video?"` with cited `Article URL:`).
