from tests.conftest import register_and_login

# Strong enough for zxcvbn (register uses check_strength=True; score >= 3)
PASSWORD = "Str0ngPass!99x"


def test_health(client):
    data = client.get("/health").get_json()
    assert data["status"] == "ok"
    assert data["database"] == "ok"
    assert "sqlite_version" in data


def test_register_success(client):
    res = client.post("/auth/register", json={"email": "Asha@Example.com", "password": PASSWORD})
    assert res.status_code == 201
    # email-validator: domain lowercased; local-part case usually kept
    assert res.get_json()["email"] == "Asha@example.com"
    assert "password" not in res.get_json() and "password_hash" not in res.get_json()


def test_register_duplicate_email(client):
    client.post("/auth/register", json={"email": "asha@example.com", "password": PASSWORD})
    res = client.post(
        "/auth/register",
        json={"email": "asha@example.com", "password": "OtherPass!99x"},
    )
    assert res.status_code == 409


def test_register_validation(client):
    res = client.post("/auth/register", json={"email": "not-an-email", "password": "123"})
    assert res.status_code == 400
    assert set(res.get_json()["details"]) == {"email", "password"}


def test_login_wrong_password(client):
    client.post("/auth/register", json={"email": "asha@example.com", "password": PASSWORD})
    res = client.post(
        "/auth/login", json={"email": "asha@example.com", "password": "WrongPass!99x"}
    )
    assert res.status_code == 401


def test_login_returns_token(client):
    headers = register_and_login(client)
    assert headers["Authorization"].startswith("Bearer ")


def test_protected_route_needs_token(client):
    assert client.get("/expenses").status_code == 401
    assert (
        client.get("/expenses", headers={"Authorization": "Bearer not-a-token"}).status_code == 401
    )
