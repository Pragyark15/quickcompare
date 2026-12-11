import pytest

from app import create_admin

NEW = {"name": "New Person", "email": "new@example.com", "password": "longpassword1"}


def test_register_login_and_me(client):
    created = client.post("/api/auth/register", json=NEW)
    assert created.status_code == 201
    headers = {"Authorization": f"Bearer {created.json()['token']}"}
    assert client.get("/api/auth/me", headers=headers).json()["role"] == "customer"
    assert client.post("/api/auth/register", json=NEW).status_code == 409


def test_admin_cannot_self_register(client):
    assert client.post("/api/auth/register", json=NEW | {"role": "admin"}).status_code == 422


@pytest.mark.parametrize("bad", [{"password": "short"}, {"email": "nope"}, {"name": " "}, {"role": "vendor"}, {"extra": 1}])
def test_invalid_registration(client, bad):
    assert client.post("/api/auth/register", json=NEW | bad).status_code == 422


def test_wrong_password_and_bad_token(client):
    assert client.post("/api/auth/login", json={"email": "admin@example.com", "password": "x"}).status_code == 401
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers={"Authorization": "Bearer junk"}).status_code == 401


@pytest.mark.parametrize(
    "who, path",
    [("customer", "/api/admin/vendors"), ("vendor1", "/api/admin/orders"), ("customer", "/api/vendor/products"),
     ("admin", "/api/orders"), ("vendor1", "/api/orders")],
)
def test_role_based_access(client, auth, who, path):
    assert client.get(path, headers=auth(who)).status_code == 403
    assert client.get(path).status_code == 401


def test_create_admin_command(client, monkeypatch):
    monkeypatch.setenv("ADMIN_PASSWORD", "a-strong-password")
    create_admin.main(["boss@example.com", "Boss"])
    login = client.post("/api/auth/login", json={"email": "boss@example.com", "password": "a-strong-password"})
    assert login.json()["user"]["role"] == "admin"
    with pytest.raises(SystemExit):
        create_admin.main(["boss@example.com", "Boss"])
