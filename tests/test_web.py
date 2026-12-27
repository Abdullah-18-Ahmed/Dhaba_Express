import asyncio
import json
from concurrent.futures import ThreadPoolExecutor
from threading import Event

from fastapi.testclient import TestClient

from dhaba import config, kitchen, services
from dhaba.web_api import app


def staff(client, role):
    result = client.post("/register", json={"username": role, "password": "sample-123", "role": role})
    assert result.status_code == 201


def test_web_order_lifecycle_and_report(tmp_path, monkeypatch):
    report_path = tmp_path / "sales.json"
    monkeypatch.setattr(config, "REPORT_PATH", str(report_path))

    async def good_payment(order):
        pass

    async def rain(client):
        return 50

    monkeypatch.setattr(services, "call_payment_company", good_payment)
    monkeypatch.setattr(kitchen, "delivery_minutes", rain)
    sara = {"username": "sara", "password": "chai-lover-99"}

    with TestClient(app) as client:
        assert client.get("/").status_code == 200
        assert client.get("/menu").json() == [
            {"name": "chai", "price": 80}, {"name": "naan", "price": 40},
            {"name": "karahi", "price": 1200}, {"name": "biryani", "price": 350},
        ]
        assert client.get("/orders/me").status_code == 401
        assert client.post("/orders", json={"dish": "chai"}).status_code == 401
        assert client.post("/kitchen/cook").status_code == 401
        assert client.post("/reports").status_code == 401
        register = client.post("/register", json=sara)
        assert register.status_code == 201
        assert "HttpOnly" in register.headers["set-cookie"]
        assert client.get("/session").json() == {"username": "sara", "role": "customer"}
        assert client.post("/reports").status_code == 403
        assert client.get("/kitchen").status_code == 403
        assert client.post("/kitchen/cook").status_code == 403
        staff(client, "owner")
        assert client.post("/reports").json() == {
            "orders": 0, "by_status": {}, "revenue": 0, "best_seller": None,
        }
        assert client.post("/login", json=sara).status_code == 200
        for value in (0, 21, "many", True):
            assert client.post("/orders", json={"dish": "chai", "quantity": value}).status_code == 422
        assert client.post("/orders", json={"dish": "pizza"}).status_code == 400
        assert client.post("/orders", json={"dish": "chai"}, headers={"Origin": "https://example.org"}).status_code == 403
        first = client.post("/orders", json={"dish": " Karahi "})
        assert first.json() == {"id": 1, "items": [{"dish": "karahi", "quantity": 1}], "total": 1200, "status": "placed"}
        assert client.post("/orders", json={"dish": "chai", "quantity": 2}).json()["total"] == 160
        assert client.post("/logout").status_code == 204
        assert client.get("/orders/me").status_code == 401
        assert client.post("/register", json={"username": "ali", "password": "naan-lover-99"}).status_code == 201
        assert client.get("/orders/me").json() == []
        assert client.post("/login", json=sara).status_code == 200
        assert [order["status"] for order in client.get("/orders/me").json()] == ["placed", "placed"]
        staff(client, "chef")
        assert client.get("/orders/me").status_code == 403
        assert client.post("/reports").status_code == 403
        batch = client.post("/kitchen/cook").json()
        assert batch["delivery_minutes"] == 50
        assert [order["status"] for order in batch["orders"]] == ["delivered", "delivered"]
        assert client.post("/kitchen/cook").json()["orders"] == []
        client.post("/login", json={"username": "owner", "password": "sample-123"})
        report = client.post("/reports").json()
        assert report == {"orders": 2, "by_status": {"delivered": 2}, "revenue": 1360, "best_seller": "chai"}
        assert json.loads(report_path.read_text(encoding="utf-8")) == report

    with TestClient(app) as restarted:
        assert restarted.post("/login", json=sara).status_code == 200
        assert [order["status"] for order in restarted.get("/orders/me").json()] == ["delivered", "delivered"]


def test_web_overlapping_batch_and_failed_payment(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORT_PATH", str(tmp_path / "sales.json"))
    payment_started, release_payment = Event(), Event()
    attempts = []

    async def selective_payment(order):
        attempts.append(order.id)
        if order.dish == "chai":
            payment_started.set()
            await asyncio.to_thread(release_payment.wait, 5)
            raise ConnectionError

    async def dry(client):
        return 30

    monkeypatch.setattr(services, "call_payment_company", selective_payment)
    monkeypatch.setattr(kitchen, "delivery_minutes", dry)

    with TestClient(app) as client, ThreadPoolExecutor() as workers:
        client.post("/register", json={"username": "sara", "password": "chai-lover-99"})
        client.post("/orders", json={"dish": "chai"})
        client.post("/orders", json={"dish": "naan"})
        staff(client, "chef")
        running = workers.submit(client.post, "/kitchen/cook")
        try:
            assert payment_started.wait(4)
            assert client.post("/kitchen/cook").status_code == 409
            assert client.post("/kitchen/recover").status_code == 409
        finally:
            release_payment.set()
        batch = running.result(timeout=8).json()
        assert batch["delivery_minutes"] == 30
        assert [order["status"] for order in batch["orders"]] == ["failed", "delivered"]
        staff(client, "owner")
        assert sorted(attempts) == [1, 1, 1, 2]
        assert client.post("/reports").json() == {
            "orders": 2, "by_status": {"failed": 1, "delivered": 1}, "revenue": 40, "best_seller": "naan",
        }


def test_cart_is_atomic_and_private(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "REPORT_PATH", str(tmp_path / "cart.json"))
    payments = []

    async def pay(order):
        payments.append(order.total)

    async def dry(client):
        return 30

    monkeypatch.setattr(services, "call_payment_company", pay)
    monkeypatch.setattr(kitchen, "delivery_minutes", dry)
    with TestClient(app) as client:
        staff(client, "customer")
        for bad in ({"dish": "pizza"}, {"dish": "chai", "quantity": 21}, {"dish": "naan"}):
            assert client.post("/orders", json={"items": [{"dish": "naan"}, bad]}).is_error
        assert client.get("/orders/me").json() == []
        items = [{"dish": "karahi", "quantity": 1}, {"dish": "chai", "quantity": 2}]
        order = client.post("/orders", json={"items": items}).json()
        assert order["total"] == 1360 and order["items"] == items
        assert client.get("/orders/me").json() == [order]
        staff(client, "chef")
        assert client.get("/kitchen").json() == [{"id": 1, "items": items, "status": "placed"}]
        assert client.post("/kitchen/cook").json()["orders"][0]["status"] == "delivered"
        assert payments == [1360]
        staff(client, "owner")
        assert client.post("/orders", json={"items": items}).status_code == 403
        assert client.post("/kitchen/recover").status_code == 403
        assert client.post("/reports").json() == {
            "orders": 1, "by_status": {"delivered": 1}, "revenue": 1360, "best_seller": "chai",
        }


def test_browser_entry_and_role_redirects():
    with TestClient(app) as client:
        landing = client.get("/")
        assert landing.headers["cache-control"] == "no-store"
        assert 'action="/auth/login"' in landing.text
        assert 'id="menu-view"' not in landing.text
        assert 'action="/auth/signup"' in client.get("/signup").text
        for role in ("customer", "chef", "owner"):
            credentials = {"username": role, "password": "sample-123"}
            signup = client.post("/auth/signup", data={**credentials, "role": role})
            assert signup.history[0].status_code == 303
            assert f'data-role="{role}"' in signup.text
            client.post("/logout")
            assert 'id="menu-view"' not in client.get("/").text
            login = client.post("/auth/login", data=credentials)
            assert f'data-role="{role}"' in login.text
            client.post("/logout")


def test_menu_photographs_and_brand_assets():
    with TestClient(app) as client:
        for dish in client.get("/menu").json():
            photo = client.get(f"/assets/{dish['name']}.webp")
            assert photo.status_code == 200
            assert photo.headers["content-type"] == "image/webp"
            assert photo.content[8:12] == b"WEBP"
        for asset in ("karahi.svg", "trim.svg", "feast.webp", "dm-sans.woff2", "bricolage-grotesque.woff2"):
            assert client.get(f"/assets/{asset}").status_code == 200


def test_role_dashboards_and_saved_summary(tmp_path, monkeypatch):
    from dhaba import orders, accounts

    path = tmp_path / "summary.json"
    monkeypatch.setattr(config, "REPORT_PATH", str(path))
    user = accounts.register("ali", "sample-123")
    delivered = orders.place_cart(user, [("karahi", 1), ("chai", 2)])
    orders.set_status(delivered, "delivered")
    orders.set_status(orders.place_order(user, "naan", 4), "failed")
    orders.place_order(user, "chai")
    with TestClient(app) as client:
        staff(client, "customer")
        assert client.get("/reports/overview").status_code == 403
        assert client.get("/kitchen?include_completed=true").status_code == 403
        staff(client, "chef")
        tickets = client.get("/kitchen?include_completed=true").json()
        assert [ticket["status"] for ticket in tickets] == ["placed", "failed", "delivered"]
        assert all("total" not in ticket for ticket in tickets)
        assert client.post("/reports/overview").status_code == 403
        staff(client, "owner")
        overview = client.get("/reports/overview").json()
        assert overview["units"] == {"chai": 2, "karahi": 1}
        assert overview["report"]["revenue"] == 1360
        assert not path.exists()
        assert client.post("/reports/overview").json() == overview
        assert json.loads(path.read_text()) == overview["report"]
