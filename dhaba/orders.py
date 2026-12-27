"""Read the menu, place orders and change their status."""
import json
import logging
import sqlite3
from collections.abc import Iterator

from dhaba import config
from dhaba.database import connect
from dhaba.errors import BadOrder
from dhaba.models import Dish, Order, User

logger = logging.getLogger(__name__)


def get_menu() -> dict[str, Dish]:
    sort_column = "display_order" if config.DATABASE_URL else "rowid"
    with connect() as db:
        return {
            row["name"]: Dish(**dict(row))
            for row in db.execute(f"SELECT name, price, cook_seconds FROM menu ORDER BY {sort_column}")
        }


def place_order(user: User, dish_name: str, quantity: int = 1) -> Order:
    return place_cart(user, [(dish_name, quantity)])


def place_cart(user: User, selections: list[tuple[str, int]]) -> Order:
    items = {}
    for name, units in selections:
        if type(units) is not int or not 1 <= units <= 20:
            raise BadOrder("Choose a whole-number quantity from 1 to 20")
        if name in items:
            raise BadOrder("Choose one quantity per dish")
        items[name] = units
    if not items:
        raise BadOrder("Add a dish to your order")
    with connect() as db:
        if not config.DATABASE_URL:
            db.execute("BEGIN IMMEDIATE")
        prices = {row["name"]: row["price"] for row in db.execute("SELECT name, price FROM menu")}
        for name in items:
            if name not in prices:
                raise BadOrder(f"{name} is not on the menu")
        total = sum(prices[name] * units for name, units in items.items())
        # Keep the first line in the original columns for legacy single-dish readers.
        first = next(iter(items))
        result = db.execute(
            "INSERT INTO orders (user_id, dish, quantity, total, items) VALUES (?, ?, ?, ?, ?) RETURNING id",
            (user.id, first, items[first], total, json.dumps(items)),
        )
        order = Order(result.fetchone()["id"], user.id, first, items[first], total, items=items)
    logger.info("Placed order %d", order.id)
    return order


def read_order(row: sqlite3.Row) -> Order:
    fields = dict(row)
    if fields["items"]:
        fields["items"] = json.loads(fields["items"])
    return Order(**fields)


def orders_of(user: User) -> list[Order]:
    """Only this user's orders. Never show someone else's."""
    with connect() as db:
        rows = db.execute("SELECT * FROM orders WHERE user_id = ? ORDER BY id", (user.id,))
        return [read_order(row) for row in rows]


def orders_with_status(status: str, limit: int | None = None) -> list[Order]:
    query = "SELECT * FROM orders WHERE status = ? ORDER BY id"
    with connect() as db:
        rows = db.execute(query, (status,)) if limit is None else db.execute(
            query + " LIMIT ?", (status, limit)
        )
        return [read_order(row) for row in rows]


def set_status(order: Order, status: str) -> None:
    with connect() as db:
        db.execute("UPDATE orders SET status = ? WHERE id = ?", (status, order.id))
    order.status = status
    logger.info("Order %d is %s", order.id, status)


def all_orders() -> Iterator[Order]:
    """Give one order at a time, so a big table does not fill the memory."""
    with connect() as db:
        for row in db.execute("SELECT * FROM orders ORDER BY id"):
            yield read_order(row)
