"""Turn 'amul mlik under 40' into filters. Uses an LLM if configured, otherwise rules."""
import difflib
import json
import logging
import re
from dataclasses import dataclass

import httpx

from ..config import settings

log = logging.getLogger(__name__)


@dataclass
class Query:
    text: str = ""
    min_price: float | None = None
    max_price: float | None = None
    parsed_by: str = "rules"


def parse_rules(raw: str) -> Query:
    text = raw.lower()
    query = Query()
    if m := re.search(r"between\s*(?:rs\.?|₹)?\s*(\d+)\s*(?:and|to|-)\s*(?:rs\.?|₹)?\s*(\d+)", text):
        query.min_price, query.max_price = sorted((float(m.group(1)), float(m.group(2))))
        text = text.replace(m.group(0), " ")
    for pattern, field in (
        (r"\b(?:under|below|less than|upto|up to)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)", "max_price"),
        (r"\b(?:above|over|more than)\s*(?:rs\.?|₹)?\s*(\d+(?:\.\d+)?)", "min_price"),
    ):
        if m := re.search(pattern, text):
            setattr(query, field, float(m.group(1)))
            text = text.replace(m.group(0), " ")
    text = re.sub(r"\b(cheapest|cheap|price of|buy|show me|show)\b", " ", text)
    query.text = " ".join(text.split())
    return query


def parse_with_ai(raw: str, client: httpx.Client | None = None) -> Query:
    prompt = (
        "Convert a grocery search into JSON with keys text (product words in English, spelling fixed), "
        "min_price (number or null) and max_price (number or null). Reply with JSON only.\n"
        f"Search: {json.dumps(raw)}"
    )
    client = client or httpx.Client(timeout=6)
    response = client.post(
        "https://api.anthropic.com/v1/messages",
        headers={"x-api-key": settings.anthropic_api_key, "anthropic-version": "2023-06-01"},
        json={"model": settings.ai_model, "max_tokens": 200, "messages": [{"role": "user", "content": prompt}]},
    )
    response.raise_for_status()
    answer = "".join(block.get("text", "") for block in response.json()["content"])
    data = json.loads(answer[answer.index("{"): answer.rindex("}") + 1])
    number = lambda v: None if v is None else float(v)  # noqa: E731
    return Query(str(data["text"])[:100].lower(), number(data.get("min_price")), number(data.get("max_price")), "ai")


def understand(raw: str) -> Query:
    if raw.strip() and settings.anthropic_api_key:
        try:
            return parse_with_ai(raw)
        except Exception as error:  # search must keep working if the AI call fails
            log.warning("AI search failed, using rules: %s", type(error).__name__)
    return parse_rules(raw)


def matches(text: str, title: str) -> bool:
    """Every search word must appear in the title, allowing small typos."""
    words = re.findall(r"[a-z0-9]+", title.lower())
    for term in re.findall(r"[a-z0-9]+", text.lower()):
        if any(term in word for word in words):
            continue
        # fuzzy only for longer words, and never for numbers
        if len(term) >= 4 and term.isalpha() and difflib.get_close_matches(term, words, n=1, cutoff=0.74):
            continue
        return False
    return True
