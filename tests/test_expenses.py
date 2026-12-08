from tests.conftest import register_and_login

LUNCH = {
    "date": "2026-11-06",
    "category": "food",
    "amount": 250,
    "note": "Lunch with team",
}
CAB = {
    "date": "2026-11-06",
    "category": "travel",
    "amount": 1200,
    "note": "Cab to client office",
}


def test_create_and_get_expense(client, auth_headers):
    res = client.post("/expenses", json=LUNCH, headers=auth_headers)
    assert res.status_code == 201
    body = res.get_json()
    assert body["category"] == "food" and body["amount"] == 250.0
    assert res.headers["Location"] == f"/expenses/{body['id']}"
    assert client.get(f"/expenses/{body['id']}", headers=auth_headers).get_json() == body


def test_create_validation_errors(client, auth_headers):
    res = client.post(
        "/expenses",
        json={"date": "06-11-2026", "category": "", "amount": "abc"},
        headers=auth_headers,
    )
    assert res.status_code == 400
    assert set(res.get_json()["details"]) == {"date", "category", "amount", "note"}


def test_negative_amount_rejected(client, auth_headers):
    res = client.post("/expenses", json={**LUNCH, "amount": -5}, headers=auth_headers)
    assert res.status_code == 400 and "amount" in res.get_json()["details"]


def test_list_and_filter(client, auth_headers):
    client.post("/expenses", json=LUNCH, headers=auth_headers)
    client.post("/expenses", json=CAB, headers=auth_headers)
    assert client.get("/expenses", headers=auth_headers).get_json()["count"] == 2
    food = client.get("/expenses?category=FOOD", headers=auth_headers).get_json()
    assert food["count"] == 1 and food["expenses"][0]["note"] == "Lunch with team"


def test_update_expense(client, auth_headers):
    expense_id = client.post("/expenses", json=LUNCH, headers=auth_headers).get_json()["id"]
    res = client.put(f"/expenses/{expense_id}", json={**LUNCH, "amount": 300}, headers=auth_headers)
    assert res.status_code == 200 and res.get_json()["amount"] == 300.0


def test_delete_expense(client, auth_headers):
    expense_id = client.post("/expenses", json=LUNCH, headers=auth_headers).get_json()["id"]
    assert client.delete(f"/expenses/{expense_id}", headers=auth_headers).status_code == 204
    assert client.get(f"/expenses/{expense_id}", headers=auth_headers).status_code == 404


def test_summary(client, auth_headers):
    client.post("/expenses", json=LUNCH, headers=auth_headers)
    client.post("/expenses", json=CAB, headers=auth_headers)
    client.post(
        "/expenses",
        json={**LUNCH, "amount": 99.5, "note": "Coffee"},
        headers=auth_headers,
    )
    assert client.get("/expenses/summary", headers=auth_headers).get_json() == {
        "total": 1549.5,
        "by_category": {"food": 349.5, "travel": 1200.0},
    }


def test_categories(client, auth_headers):
    assert client.get("/expenses/categories", headers=auth_headers).get_json() == {
        "count": 0,
        "categories": [],
    }
    client.post("/expenses", json=LUNCH, headers=auth_headers)
    client.post("/expenses", json=CAB, headers=auth_headers)
    client.post(
        "/expenses",
        json={**LUNCH, "amount": 99.5, "note": "Coffee"},
        headers=auth_headers,
    )
    # distinct + sorted A→Z (stored lowercase)
    assert client.get("/expenses/categories", headers=auth_headers).get_json() == {
        "count": 2,
        "categories": ["food", "travel"],
    }


def test_users_cannot_see_each_others_expenses(client):
    asha = register_and_login(client, email="asha@example.com")
    ravi = register_and_login(client, email="ravi@example.com")
    expense_id = client.post("/expenses", json=LUNCH, headers=asha).get_json()["id"]

    assert client.get(f"/expenses/{expense_id}", headers=ravi).status_code == 404
    assert client.put(f"/expenses/{expense_id}", json=CAB, headers=ravi).status_code == 404
    assert client.delete(f"/expenses/{expense_id}", headers=ravi).status_code == 404
    assert client.get("/expenses", headers=ravi).get_json()["count"] == 0
    assert client.get("/expenses/categories", headers=ravi).get_json() == {
        "count": 0,
        "categories": [],
    }
    assert (
        client.get(f"/expenses/{expense_id}", headers=asha).status_code == 200
    )  # still there for Asha


def test_unknown_route_and_wrong_method_return_json(client):
    res = client.get("/nope")
    assert res.status_code == 404 and res.get_json()["error"] == "Not Found"
    res = client.patch("/health")
    assert res.status_code == 405 and res.get_json()["error"] == "Method Not Allowed"


def test_request_id_header(client):
    res = client.get("/health", headers={"X-Request-ID": "abc123"})
    assert res.headers["X-Request-ID"] == "abc123"
