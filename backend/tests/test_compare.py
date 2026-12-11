import json

import httpx
import pytest

from app.config import settings
from app.services import search
from app.services.matching import similarity

# The sample table from the assignment: (Blinkit, Zepto)
ASSIGNMENT = {
    "Amul Milk 500ml": (34, 32),
    "Tata Salt 1kg": (28, 26),
    "Aashirvaad Atta 5kg": (265, 259),
    "Fortune Oil 1L": (145, 149),
    "Maggi 70g": (14, 15),
}


def results(client, query=""):
    return client.get(f"/api/compare?{query}").json()["results"]


def test_sample_prices_match_the_assignment(client):
    rows = {r["name"]: {o["platform"]: o for o in r["offers"]} for r in results(client)}
    assert set(rows) == set(ASSIGNMENT)  # three platforms merged into five products, no duplicates
    for name, (blinkit, zepto) in ASSIGNMENT.items():
        assert (rows[name]["blinkit"]["price"], rows[name]["zepto"]["price"]) == (blinkit, zepto)
        assert rows[name]["zepto"]["updated_at"]


def test_lowest_ignores_out_of_stock(client):
    oil = results(client, "q=fortune")[0]  # Instamart is cheapest (142) but sold out
    assert oil["best_price"] == 145
    assert [o["platform"] for o in oil["offers"] if o["lowest"]] == ["blinkit"]


def test_ties_highlight_both(client):
    maggi = results(client, "q=maggi")[0]
    assert {o["platform"] for o in maggi["offers"] if o["lowest"]} == {"blinkit", "instamart"}


def test_search_filter_sort(client):
    assert [r["name"] for r in results(client, "q=amul+mlik")] == ["Amul Milk 500ml"]
    assert results(client, "q=chocolate") == []
    assert {r["name"] for r in results(client, "q=under+30")} == {"Maggi 70g", "Tata Salt 1kg"}
    assert {r["name"] for r in results(client, "min_price=100&max_price=200")} == {"Fortune Oil 1L"}
    assert [r["best_price"] for r in results(client, "sort=price_asc")] == [14, 26, 32, 145, 259]
    assert [r["best_price"] for r in results(client, "sort=price_desc")] == [259, 145, 32, 26, 14]
    only = results(client, "platform=zepto")
    assert {o["platform"] for r in only for o in r["offers"]} == {"zepto"}
    assert "Fortune Oil 1L" not in [r["name"] for r in results(client, "platform=instamart&in_stock=true")]
    assert client.get("/api/compare?min_price=50&max_price=10").status_code == 422
    assert client.get("/api/compare?sort=nonsense").status_code == 422


def test_basket_includes_delivery_fee(client):
    ids = {r["name"]: r["id"] for r in results(client)}
    body = {"items": [{"catalog_product_id": ids["Amul Milk 500ml"], "quantity": 2},
                      {"catalog_product_id": ids["Fortune Oil 1L"], "quantity": 1}]}
    data = client.post("/api/compare/basket", json=body).json()
    totals = {p["platform"]: p for p in data["platforms"]}
    assert totals["blinkit"]["total"] == 213 + 0  # 213 >= 199, delivery is free
    assert totals["zepto"]["total"] == 213 + 30
    assert totals["instamart"]["complete"] is False
    assert data["best_platform"] == "blinkit"
    assert client.post("/api/compare/basket", json={"items": [{"catalog_product_id": 999}]}).status_code == 404


@pytest.mark.parametrize("a, b", [
    ("Amul Milk 500ml", "Amul Milk 500 ml Pouch"),
    ("Tata Salt 1kg", "Tata Salt, 1000 g"),
    ("Aashirvaad Atta 5kg", "Aashirwad Whole Wheat Atta 5 Kg"),
    ("Fortune Oil 1L", "Fortune Refined Oil 1 Litre"),
])
def test_same_product_matches(a, b):
    assert similarity(a, b) >= 0.6


@pytest.mark.parametrize("a, b", [
    ("Amul Milk 500ml", "Amul Milk 1L"),
    ("Amul Milk 500ml", "Mother Dairy Milk 500ml"),
    ("Amul Toned Milk 500ml", "Amul Full Cream Milk 500ml"),
    ("Maggi Noodles 70g", "Maggi Atta Noodles 70g"),
    ("Maggi 70g", "Maggi 70g Pack of 4"),
    ("Tata Salt", "Tata Salt"),  # no size: not safe to match
])
def test_different_products_do_not_match(a, b):
    assert similarity(a, b) < 0.6


def fake_ai(handler):
    return httpx.Client(transport=httpx.MockTransport(handler))


def test_ai_search_parses_the_model_reply(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    def handler(request):
        assert request.headers["x-api-key"] == "test-key"
        assert "doodh" in json.loads(request.content)["messages"][0]["content"]
        reply = '```json\n{"text": "milk", "min_price": null, "max_price": 40}\n```'
        return httpx.Response(200, json={"content": [{"type": "text", "text": reply}]})

    query = search.parse_with_ai("doodh 40 se kam", fake_ai(handler))
    assert (query.text, query.max_price, query.parsed_by) == ("milk", 40, "ai")


def test_ai_failure_falls_back_to_rules(monkeypatch):
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")

    def broken(raw):
        raise httpx.ConnectError("offline")

    monkeypatch.setattr(search, "parse_with_ai", broken)
    assert search.understand("milk under 40").parsed_by == "rules"
