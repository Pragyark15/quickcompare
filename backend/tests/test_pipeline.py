from decimal import Decimal

import httpx
import pytest
from sqlalchemy import select

from app.models import CatalogProduct, ProductPrice, RefreshRun
from app.pipeline.base import BlockedError, RawListing, Source, SourceError, to_money
from app.pipeline.demo import practice_store
from app.pipeline.polite import PoliteClient, allowed_by_robots
from app.pipeline.runner import refresh_source
from app.pipeline.sources import FIXTURES, JsonFeedSource, parse_html


def client_for(handler, sleeps=None):
    return PoliteClient(min_interval=0, client=httpx.Client(transport=httpx.MockTransport(handler)),
                        sleep=(sleeps.append if sleeps is not None else lambda s: None))


def test_money_parsing():
    assert to_money("₹1,265.50") == Decimal("1265.50")
    assert [to_money(v) for v in (None, "free", -4, 0, "NaN", True)] == [None] * 6


def test_beautifulsoup_parser():
    items = parse_html((FIXTURES / "practice_store" / "static.html").read_text(encoding="utf-8"))
    assert [(i.external_id, i.price, i.available) for i in items] == [("p1", 34, True), ("p2", 28, True), ("p3", 1265, False)]


def test_pagination_follows_cursor():
    def handler(request):
        page = request.url.params.get("cursor")
        item = {"id": page or "1", "title": "Tata Salt 1kg", "price": 26}
        return httpx.Response(200, json={"items": [item, {"id": "bad"}], "next": None if page else "2"})

    found = list(JsonFeedSource("zepto", "https://feed.test/p", client=client_for(handler)).fetch())
    assert [i.external_id for i in found] == ["1", "2"]  # invalid rows are skipped


def test_pagination_loop_is_detected():
    handler = lambda r: httpx.Response(200, json={"items": [], "next": "same"})  # noqa: E731
    with pytest.raises(SourceError, match="loop"):
        list(JsonFeedSource("zepto", "https://feed.test/p", client=client_for(handler)).fetch())


def test_rate_limit_is_respected_then_succeeds():
    replies = [httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(503), httpx.Response(200, text="ok")]
    sleeps = []
    assert client_for(lambda r: replies.pop(0), sleeps).get("https://x.test/").text == "ok"
    assert sleeps == [7.0, 2]


@pytest.mark.parametrize("reply", [httpx.Response(403), httpx.Response(200, text='<div class="g-recaptcha"></div>'),
                                   httpx.Response(503, text="<title>Attention Required! | Cloudflare</title>")])
def test_block_or_captcha_stops_immediately(reply):
    calls = []

    def handler(request):
        calls.append(1)
        return reply

    with pytest.raises(BlockedError):
        client_for(handler).get("https://x.test/")
    assert len(calls) == 1  # no retries, no workaround


def test_gives_up_after_retries():
    with pytest.raises(SourceError, match="4 attempts"):
        client_for(lambda r: httpx.Response(500)).get("https://x.test/")


def test_robots_rules():
    robots = lambda r: httpx.Response(200, text="User-agent: *\nDisallow: /private/")  # noqa: E731
    assert allowed_by_robots("https://x.test/shop", client_for(robots))
    assert not allowed_by_robots("https://x.test/private/a", client_for(robots))
    assert allowed_by_robots("https://x.test/a", client_for(lambda r: httpx.Response(404)))
    assert not allowed_by_robots("https://x.test/a", client_for(lambda r: httpx.Response(500)))


def test_practice_store_over_real_http():
    with practice_store() as base:
        http = PoliteClient(min_interval=0, client=httpx.Client(trust_env=False))
        assert len(list(JsonFeedSource("zepto", f"{base}/api/products.json", client=http).fetch())) == 3


class Fake(Source):
    name = "fake"
    platform = "zepto"

    def __init__(self, listings=None, error=None):
        self.listings, self.error = listings or [], error

    def fetch(self):
        if self.error:
            raise self.error
        return self.listings


def zepto_rows(db):
    db.expire_all()
    return {r.external_id: r for r in db.scalars(select(ProductPrice)) if r.platform.code == "zepto"}


def test_price_change_is_saved_with_history(db, client):
    milk = zepto_rows(db)["z-milk"]
    refresh_source(db, Fake([RawListing("z-milk", milk.title, Decimal("31"))]))
    rows = zepto_rows(db)
    assert rows["z-milk"].price == 31
    assert rows["z-salt"].available is False  # no longer listed by the platform
    history = client.get(f"/api/compare/{milk.catalog_product_id}/history").json()
    assert [h["price"] for h in history if h["platform"] == "zepto"] == [31, 32]


@pytest.mark.parametrize("source", [Fake(error=BlockedError("HTTP 403")), Fake(error=SourceError("timeout")), Fake([])])
def test_failed_refresh_keeps_old_prices(db, source):
    before = {k: (r.price, r.available, r.updated_at) for k, r in zepto_rows(db).items()}
    assert refresh_source(db, source)["status"] == "failed"
    assert {k: (r.price, r.available, r.updated_at) for k, r in zepto_rows(db).items()} == before
    assert db.scalars(select(RefreshRun).order_by(RefreshRun.id.desc())).first().status == "failed"


def test_new_product_gets_its_own_catalog_entry(db):
    listings = [RawListing(r.external_id, r.title, r.price) for r in zepto_rows(db).values()]
    refresh_source(db, Fake(listings + [RawListing("z-new", "Amul Butter 100g", Decimal("62"))]))
    assert db.scalar(select(CatalogProduct).where(CatalogProduct.name == "Amul Butter 100g"))


def test_admin_can_trigger_refresh(client, auth):
    runs = client.post("/api/admin/refresh-prices", headers=auth("admin")).json()
    assert [r["status"] for r in runs] == ["ok"] * 3
