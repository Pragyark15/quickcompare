"""One class per way of getting data. All of them return RawListing objects."""
import json
from pathlib import Path
from urllib.parse import urlsplit

from bs4 import BeautifulSoup

from .base import BlockedError, RawListing, Source, SourceError, to_listing
from .polite import USER_AGENT, PoliteClient, allowed_by_robots, looks_blocked

FIXTURES = Path(__file__).parent / "fixtures"
MAX_PAGES = 50


class MockSource(Source):
    """Sample data shipped with the project, split into pages like a real API."""

    name = "sample"

    def __init__(self, platform: str, path: Path | None = None):
        self.platform = platform
        self.path = path or FIXTURES / f"{platform}.json"

    def fetch(self):
        try:
            pages = json.loads(self.path.read_text(encoding="utf-8"))["pages"]
        except (OSError, ValueError, KeyError) as error:
            raise SourceError(f"Bad sample file: {error}") from error
        for page in pages:
            for item in page["items"]:
                if listing := to_listing(item):
                    yield listing


class JsonFeedSource(Source):
    """A JSON API you are allowed to use (official, partner or paid data provider).

    Expected shape: {"items": [...], "next": "<cursor or null>"}; rename keys with `fields`.
    """

    name = "json_feed"

    def __init__(self, platform, url, token="", fields=None, client: PoliteClient | None = None):
        self.platform, self.url, self.token, self.fields = platform, url, token, fields
        self.client = client or PoliteClient()

    def fetch(self):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        cursor, seen = None, set()
        for _ in range(MAX_PAGES):
            params = {"cursor": cursor} if cursor else None
            response = self.client.get(self.url, headers=headers, params=params)
            try:
                data = response.json()
                items = data["items"]
            except (ValueError, KeyError, TypeError) as error:
                raise SourceError("Response is not the expected JSON") from error
            for item in items:
                if listing := to_listing(item, self.fields):
                    yield listing
            cursor = data.get("next")
            if not cursor:
                return
            if cursor in seen:
                raise SourceError("Pagination loop")
            seen.add(cursor)
        raise SourceError("Too many pages")  # never treat a partial read as complete


def parse_html(html: str) -> list[RawListing]:
    """BeautifulSoup example. Selectors match fixtures/demo_store.html."""
    soup = BeautifulSoup(html, "html.parser")
    listings = []
    for card in soup.select("[data-product-id]"):
        text = lambda selector: (el.get_text(strip=True) if (el := card.select_one(selector)) else None)  # noqa: E731
        image = card.select_one("img")
        listing = to_listing(
            {
                "id": card["data-product-id"],
                "title": text(".name"),
                "price": text(".price"),
                "mrp": text(".mrp"),
                "available": card.select_one(".sold-out") is None,
                "image_url": image.get("src") if image else "",
            }
        )
        if listing:
            listings.append(listing)
    return listings


class BrowserSource(Source):
    """Playwright: open a page that renders with JavaScript and capture its JSON responses.

    Use only on sites where you have permission. It identifies itself honestly, obeys
    robots.txt and stops at any block or CAPTCHA.
    """

    name = "browser"

    def __init__(self, platform, page_url, api_path, fields=None, executable_path=None):
        self.platform, self.page_url, self.api_path = platform, page_url, api_path
        self.fields, self.executable_path = fields, executable_path

    def fetch(self):
        try:
            from playwright.sync_api import Error as PlaywrightError
            from playwright.sync_api import sync_playwright
        except ImportError as error:
            raise SourceError("Install Playwright: pip install -r requirements-dev.txt") from error

        if not allowed_by_robots(self.page_url, PoliteClient(min_interval=0, retries=1)):
            raise BlockedError(f"robots.txt does not allow {urlsplit(self.page_url).path}")

        captured = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(executable_path=self.executable_path)
                page = browser.new_page(user_agent=USER_AGENT)
                page.on("response", lambda r: captured.append(r) if urlsplit(r.url).path.endswith(self.api_path) else None)
                response = page.goto(self.page_url, wait_until="networkidle", timeout=30_000)
                if response is None or response.status >= 400 or looks_blocked(page.content()):
                    raise BlockedError("Page was refused or shows a challenge")
                listings = []
                for api_response in captured:
                    if api_response.status != 200:
                        raise SourceError(f"API returned HTTP {api_response.status}")
                    for item in api_response.json()["items"]:
                        if listing := to_listing(item, self.fields):
                            listings.append(listing)
                browser.close()
        except (PlaywrightError, ValueError, KeyError) as error:
            raise SourceError(f"Browser fetch failed: {str(error)[:200]}") from error
        if not captured:
            raise SourceError("No product API response was seen")
        return listings
