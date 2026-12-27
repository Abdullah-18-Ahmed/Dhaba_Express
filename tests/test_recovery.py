import asyncio

from dhaba import accounts, kitchen, orders


def test_recovery_resumes_paid_and_cooked_orders_without_payment(monkeypatch):
    user = accounts.register("sara", "chai-lover-99")
    for status in ("placed", "paid", "cooked", "failed", "delivered"):
        orders.set_status(orders.place_order(user, "chai"), status)

    async def no_payment(order):
        raise AssertionError("Recovery must use the recorded payment")

    async def dry(client):
        return 30

    monkeypatch.setattr(kitchen, "take_payment", no_payment)
    monkeypatch.setattr(kitchen, "delivery_minutes", dry)
    recovered, minutes = asyncio.run(kitchen.recover_interrupted())
    assert [(order.id, order.status) for order in recovered] == [(2, "delivered"), (3, "delivered")]
    assert minutes == 30
    assert [order.status for order in orders.orders_of(user)] == [
        "placed", "delivered", "delivered", "failed", "delivered",
    ]
    assert asyncio.run(kitchen.recover_interrupted())[0] == []
