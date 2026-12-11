"""Many buyers, few units: stock must never go below zero."""
from concurrent.futures import ThreadPoolExecutor


def test_no_overselling(client, auth, products):
    rice = products["Sona Masuri Rice 5kg"]  # 15 in stock
    headers = auth("customer")
    body = {"items": [{"product_id": rice["id"], "quantity": 2}], "address": "12 MCC B Block, Davangere", "phone": "9876543210"}
    with ThreadPoolExecutor(max_workers=8) as pool:
        codes = list(pool.map(lambda _: client.post("/api/orders", json=body, headers=headers).status_code, range(12)))
    assert codes.count(201) == 7 and codes.count(409) == 5, codes
    assert client.get(f"/api/products/{rice['id']}").json()["quantity"] == 1
