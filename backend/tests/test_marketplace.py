from decimal import Decimal

from app.services.orders import commission_for

DELIVERY = {"address": "12 MCC B Block, Davangere", "phone": "9876543210"}


def buy(client, headers, *lines, method="cod"):
    items = [{"product_id": p["id"], "quantity": q} for p, q in lines]
    return client.post("/api/orders", json={"items": items, "payment_method": method, **DELIVERY}, headers=headers)


def stock(client, product):
    return client.get(f"/api/products/{product['id']}").json()["quantity"]


def advance(client, headers, vendor_order_id, *statuses):
    for status in statuses:
        response = client.patch(f"/api/vendor/orders/{vendor_order_id}", json={"status": status}, headers=headers)
        assert response.status_code == 200, response.text
    return response.json()


def by_vendor(order, name):
    return next(v for v in order["vendor_orders"] if v["vendor"] == name)


def test_listing_search_filter_sort(client):
    assert len(client.get("/api/products").json()) == 10
    assert [p["name"] for p in client.get("/api/products?q=salt").json()] == ["Tata Salt 1kg"]
    assert client.get("/api/products?q=%25").json() == []  # wildcard is treated as text
    dairy = next(c for c in client.get("/api/categories").json() if c["name"] == "Dairy")
    assert {p["category"] for p in client.get(f"/api/products?category_id={dairy['id']}").json()} == {"Dairy"}
    prices = [p["price"] for p in client.get("/api/products?sort=price_desc").json()]
    assert prices == sorted(prices, reverse=True)
    assert client.get("/api/products/99999").status_code == 404


def test_order_is_split_by_vendor_with_commission(client, auth, products):
    customer = auth("customer")
    milk, atta = products["Amul Milk 500ml"], products["Aashirvaad Atta 5kg"]
    response = buy(client, customer, (milk, 2), (atta, 1))
    assert response.status_code == 201, response.text
    order = response.json()
    assert order["total"] == 328 and order["payment"]["status"] == "pending"
    assert len(order["vendor_orders"]) == 2
    assert stock(client, milk) == 38 and stock(client, atta) == 19

    admin_view = client.get("/api/admin/orders", headers=auth("admin")).json()[0]
    first = by_vendor(admin_view, "Davangere Fresh Mart")["commission"]  # 10% of 66
    second = by_vendor(admin_view, "Karnataka Grocers")["commission"]  # 8% of 262
    assert (first["amount"], first["vendor_payout"]) == (6.6, 59.4)
    assert (second["amount"], second["vendor_payout"]) == (20.96, 241.04)
    assert client.get("/api/orders", headers=customer).json()[0]["id"] == order["id"]
    assert "commission" not in order["vendor_orders"][0]  # not shown to customers


def test_commission_rounds_to_paise():
    assert commission_for(Decimal("33.33"), Decimal("7.5")) == (Decimal("2.50"), Decimal("30.83"))


def test_failed_checkout_changes_nothing(client, auth, products):
    customer = auth("customer")
    milk, atta = products["Amul Milk 500ml"], products["Aashirvaad Atta 5kg"]
    assert buy(client, customer, (milk, 1), (atta, 21)).status_code == 409
    assert buy(client, customer, (milk, 30), (milk, 30)).status_code == 409  # repeated lines are added up
    assert buy(client, customer, (milk, 1), ({"id": 9999}, 1)).status_code == 400
    assert stock(client, milk) == 40
    assert client.get("/api/orders", headers=customer).json() == []


def test_checkout_validation(client, auth, products):
    milk = products["Amul Milk 500ml"]
    base = {"items": [{"product_id": milk["id"], "quantity": 1}], **DELIVERY}
    for bad in ({"items": []}, {"phone": "123"}, {"address": "x"}, {"items": [{"product_id": milk["id"], "quantity": 0}]},
                {"total": 1}):
        assert client.post("/api/orders", json=base | bad, headers=auth("customer")).status_code == 422, bad


def test_status_flow_settlement_and_cod_payment(client, auth, products):
    customer, v1, v2, admin = auth("customer"), auth("vendor1"), auth("vendor2"), auth("admin")
    order = buy(client, customer, (products["Amul Milk 500ml"], 1), (products["Onion 1kg"], 1)).json()
    mine = by_vendor(order, "Davangere Fresh Mart")["id"]
    theirs = by_vendor(order, "Karnataka Grocers")["id"]

    def commission_id(vendor):
        return by_vendor(client.get("/api/admin/orders", headers=admin).json()[0], vendor)["commission"]["id"]

    assert client.patch(f"/api/vendor/orders/{theirs}", json={"status": "accepted"}, headers=v1).status_code == 404
    assert client.patch(f"/api/vendor/orders/{mine}", json={"status": "delivered"}, headers=v1).status_code == 409
    settlement = f"/api/admin/settlements/{commission_id('Davangere Fresh Mart')}"
    assert client.post(settlement, headers=admin).status_code == 409  # not delivered yet

    advance(client, v1, mine, "accepted", "packed", "shipped", "delivered")
    assert client.get(f"/api/orders/{order['id']}", headers=customer).json()["status"] == "in progress"
    advance(client, v2, theirs, "accepted", "packed", "shipped", "delivered")
    done = client.get(f"/api/orders/{order['id']}", headers=customer).json()
    assert done["status"] == "delivered" and done["payment"]["status"] == "paid"
    assert client.post(settlement, headers=admin).json()["status"] == "settled"
    assert client.post(settlement, headers=admin).status_code == 409  # cannot pay twice
    assert client.post("/api/admin/settlements/999", headers=admin).status_code == 404


def test_cancel_restocks_once_and_refunds_only_that_vendor(client, auth, products):
    customer, v1 = auth("customer"), auth("vendor1")
    milk, onion = products["Amul Milk 500ml"], products["Onion 1kg"]
    order = buy(client, customer, (milk, 3), (onion, 1), method="mock_online").json()
    mine = by_vendor(order, "Davangere Fresh Mart")["id"]
    cancelled = advance(client, v1, mine, "cancelled")
    assert cancelled["commission"]["status"] == "void"
    assert client.patch(f"/api/vendor/orders/{mine}", json={"status": "cancelled"}, headers=v1).status_code == 409
    assert stock(client, milk) == 40 and stock(client, onion) == 49
    payment = client.get(f"/api/orders/{order['id']}", headers=customer).json()["payment"]
    assert payment["refunded"] == 99 and payment["status"] == "paid"


def test_customer_cannot_see_another_customers_order(client, auth, products):
    order = buy(client, auth("customer"), (products["Onion 1kg"], 1)).json()
    other = client.post("/api/auth/register", json={"name": "Other", "email": "other@example.com", "password": "longpassword1"})
    headers = {"Authorization": f"Bearer {other.json()['token']}"}
    assert client.get(f"/api/orders/{order['id']}", headers=headers).status_code == 404


def test_vendor_approval_then_product_crud(client, auth):
    vendor, admin = auth("vendor3"), auth("admin")
    category = client.get("/api/categories").json()[0]["id"]
    body = {"name": "Jaggery 1kg", "category_id": category, "price": 80, "quantity": 5}
    assert client.post("/api/vendor/products", json=body, headers=vendor).status_code == 403

    pending = next(v for v in client.get("/api/admin/vendors", headers=admin).json() if v["status"] == "pending")
    client.patch(f"/api/admin/vendors/{pending['id']}", json={"status": "approved"}, headers=admin)
    created = client.post("/api/vendor/products", json=body, headers=vendor)
    assert created.status_code == 201
    url = f"/api/vendor/products/{created.json()['id']}"
    updated = client.put(url, json=body | {"price": 85.5, "quantity": 9}, headers=vendor).json()
    assert (updated["price"], updated["quantity"]) == (85.5, 9)
    assert client.put(url, json=body, headers=auth("vendor1")).status_code == 404  # not the owner
    assert client.delete(url, headers=auth("vendor1")).status_code == 404
    assert client.delete(url, headers=vendor).status_code == 204
    assert client.get(f"/api/products/{created.json()['id']}").status_code == 404


def test_rejected_vendor_products_disappear(client, auth, products):
    admin = auth("admin")
    onion = products["Onion 1kg"]
    client.patch(f"/api/admin/vendors/{onion['vendor_id']}", json={"status": "rejected"}, headers=admin)
    assert len(client.get("/api/products").json()) == 5
    assert buy(client, auth("customer"), (onion, 1)).status_code == 400


def test_product_validation(client, auth):
    category = client.get("/api/categories").json()[0]["id"]
    good = {"name": "Item", "category_id": category, "price": 10, "quantity": 1}
    for bad in ({"price": 0}, {"price": 1.234}, {"quantity": -1}, {"image_url": "javascript:alert(1)"}):
        assert client.post("/api/vendor/products", json=good | bad, headers=auth("vendor1")).status_code == 422, bad
    assert client.post("/api/vendor/products", json=good | {"category_id": 999}, headers=auth("vendor1")).status_code == 400


def test_admin_categories_and_products(client, auth, products):
    admin = auth("admin")
    new = client.post("/api/admin/categories", json={"name": "Beverages"}, headers=admin).json()
    assert client.post("/api/admin/categories", json={"name": "beverages"}, headers=admin).status_code == 409
    assert client.put(f"/api/admin/categories/{new['id']}", json={"name": "Drinks"}, headers=admin).json()["name"] == "Drinks"
    assert client.delete(f"/api/admin/categories/{new['id']}", headers=admin).status_code == 204
    used = products["Onion 1kg"]["category_id"]
    assert client.delete(f"/api/admin/categories/{used}", headers=admin).status_code == 409
    client.patch(f"/api/admin/products/{products['Onion 1kg']['id']}?active=false", headers=admin)
    assert client.get(f"/api/products/{products['Onion 1kg']['id']}").status_code == 404


def test_rejected_vendor_can_still_finish_existing_orders(client, auth, products):
    onion = products["Onion 1kg"]
    order = buy(client, auth("customer"), (onion, 1)).json()
    client.patch(f"/api/admin/vendors/{onion['vendor_id']}", json={"status": "rejected"}, headers=auth("admin"))
    vendor = auth("vendor2")
    advance(client, vendor, order["vendor_orders"][0]["id"], "accepted")
    assert client.get("/api/vendor/products", headers=vendor).status_code == 403
