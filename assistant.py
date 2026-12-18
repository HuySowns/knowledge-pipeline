import os
import sys

from dotenv import load_dotenv
from google.genai import types

from vector_store import get_client, get_or_create_store

load_dotenv()

SYSTEM_PROMPT = """You are OptiBot, the customer-support bot for OptiSigns.com.
• Tone: helpful, factual, concise.
• Only answer using the uploaded docs.
• Max 5 bullet points; else link to the doc.
• Cite up to 3 "Article URL:" lines per reply."""


def ask_assistant(
    question: str,
    store_name: str | None = None,
    model: str | None = None,
) -> str:
    """Query Gemini with File Search grounded strictly on the uploaded store."""
    client = get_client()
    target_store = get_or_create_store(
        client, store_name or os.getenv("FILE_SEARCH_STORE_NAME") or None
    )
    target_model = model or os.getenv("ASSISTANT_MODEL", "gemini-3.5-flash-lite")

    response = client.models.generate_content(
        model=target_model,
        contents=question,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            temperature=0.2,
            tools=[
                types.Tool(
                    file_search=types.FileSearch(
                        file_search_store_names=[target_store]
                    )
                )
            ],
        ),
    )
    return response.text or ""


if __name__ == "__main__":
    query = (
        " ".join(sys.argv[1:]).strip()
        if len(sys.argv) > 1
        else "How do I add a YouTube video?"
    )
    print(ask_assistant(query))
