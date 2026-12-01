import pytest

import auth
import db
import main

NEW = {"username": "alice", "name": "Alice Rao", "password": "alice-pass-1"}
PAY = dict(amount=900, transaction_hour=3, merchant_category="Electronics", foreign_transaction=True,
           location_mismatch=True, device_trust_score=10, velocity_last_24h=8, cardholder_age=35)


def register(client, body=NEW):
    return client.post("/auth/register", json=body)


def bearer(token):
    return {"Authorization": f"Bearer {token}"}


def test_register_creates_a_customer_and_signs_them_in(client):
    r = register(client)
    assert r.status_code == 201 and r.json()["role"] == "customer" and r.json()["name"] == "Alice Rao"
    assert client.get("/auth/me", headers=bearer(r.json()["token"])).json()["username"] == "alice"


def test_new_customer_can_sign_in_later(client):
    register(client)
    r = client.post("/auth/login", json={"username": "alice", "password": "alice-pass-1"})
    assert r.status_code == 200 and r.json()["role"] == "customer"


def test_the_role_cannot_be_chosen(client):
    r = register(client, {**NEW, "role": "admin"})
    assert r.json()["role"] == "customer"
    assert client.get("/cases", headers=bearer(r.json()["token"])).status_code == 403


def test_duplicate_username_is_rejected_ignoring_case(client):
    register(client)
    assert register(client, {**NEW, "username": "ALICE"}).status_code == 409


def test_a_staff_username_cannot_be_taken(client):
    assert register(client, {**NEW, "username": "admin"}).status_code == 409


@pytest.mark.parametrize("patch", [{"username": "a b"}, {"username": "ab"}, {"username": "Al!ce"},
                                   {"name": "x"}, {"password": "short"}])
def test_invalid_details_are_rejected(client, patch):
    assert register(client, {**NEW, **patch}).status_code == 422


def test_password_is_stored_hashed():
    from fastapi.testclient import TestClient
    TestClient(main.app).post("/auth/register", json=NEW)
    u = db.get_user("alice")
    assert u["pw_hash"] != NEW["password"] and len(u["pw_hash"]) == 64 and u["role"] == "customer"


def test_sign_ups_are_rate_limited(client):
    for i in range(auth.REG_MAX):
        assert register(client, {**NEW, "username": f"user{i:02d}"}).status_code == 201
    assert register(client, {**NEW, "username": "one.too.many"}).status_code == 429


def test_customers_with_the_same_name_do_not_share_cases(client, monkeypatch):
    monkeypatch.setattr(main, "aggregate", lambda req: {"score": 90, "probability": 95, "tier": "Critical", "action": "x",
                                                        "parts": [{"label": "Rules", "points": 20.0}], "drivers": []})
    alice = register(client, {"username": "alice", "name": "Sam Lee", "password": "alice-pass-1"}).json()["token"]
    bob = register(client, {"username": "bob", "name": "Sam Lee", "password": "bob-pass-123"}).json()["token"]
    assert client.post("/transactions", json=PAY, headers=bearer(alice)).status_code == 200
    assert len(client.get("/my-cases", headers=bearer(alice)).json()) == 1
    assert client.get("/my-cases", headers=bearer(bob)).json() == []
