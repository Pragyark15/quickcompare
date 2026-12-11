"""A well-behaved HTTP client: rate limit, retries with backoff, robots.txt, stop when blocked."""
import time
from urllib.parse import urljoin, urlsplit
from urllib.robotparser import RobotFileParser

import httpx

from .base import BlockedError, SourceError

USER_AGENT = "QuickCompareBot/1.0"
BLOCK_MARKERS = ("cf-challenge", "g-recaptcha", "h-captcha", "verify you are human", "attention required! | cloudflare")


def looks_blocked(body: str) -> bool:
    lowered = body[:5000].lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)


class PoliteClient:
    def __init__(self, min_interval=2.0, retries=3, client: httpx.Client | None = None, sleep=time.sleep):
        self.min_interval = min_interval
        self.retries = retries
        self.client = client or httpx.Client(timeout=15, headers={"User-Agent": USER_AGENT}, follow_redirects=True)
        self.sleep = sleep
        self._last = 0.0

    def get(self, url: str, **kwargs) -> httpx.Response:
        for attempt in range(self.retries + 1):
            wait = self._last + self.min_interval - time.monotonic()
            if wait > 0:
                self.sleep(wait)
            self._last = time.monotonic()
            try:
                response = self.client.get(url, **kwargs)
            except httpx.TransportError as error:
                response, failure = None, f"network error: {type(error).__name__}"
            else:
                if response.status_code in (401, 403) or looks_blocked(response.text):
                    raise BlockedError(f"Access refused by {urlsplit(url).netloc} (HTTP {response.status_code})")
                if response.status_code < 400:
                    return response
                failure = f"HTTP {response.status_code}"
                if response.status_code != 429 and response.status_code < 500:
                    raise SourceError(failure)  # retrying a 404 is pointless
            if attempt < self.retries:
                retry_after = response.headers.get("Retry-After", "") if response is not None else ""
                self.sleep(min(float(retry_after), 60) if retry_after.isdigit() else 2**attempt)
        raise SourceError(f"Gave up after {self.retries + 1} attempts ({failure})")


def allowed_by_robots(url: str, client: PoliteClient) -> bool:
    try:
        text = client.get(urljoin(url, "/robots.txt")).text
    except BlockedError:
        return False
    except SourceError as error:
        return str(error) == "HTTP 404"  # no robots.txt = no rules; any other failure = don't fetch
    parser = RobotFileParser()
    parser.parse(text.splitlines())
    return parser.can_fetch(USER_AGENT, url)
