"""The kitchen: many orders at once, but only STOVES dishes on the fire. (Milestone 6)

Three helpers are READY. You write process_order() and process_all().
Docs: https://docs.python.org/3/library/asyncio-task.html#task-groups
      https://docs.python.org/3/library/asyncio-sync.html#semaphore
"""

import asyncio
import logging
from contextlib import asynccontextmanager

import httpx2
from sqlalchemy import update
from sqlmodel import Session, col, select

from app.config import get_settings
from app.database import USING_POSTGRES, engine, url
from app.errors import PaymentFailed
from app.models import Order
from app.services import delivery_minutes, take_payment
from dhaba.postgres import connect_postgres

log = logging.getLogger(__name__)
HOSTED_BATCH_SIZE = 8


def claim_waiting_orders() -> list[tuple[int, int]]:
    """Atomically claim placed orders, with a bounded batch for hosted workers.

    Returns [(order_id, total), ...]. Because the database does the check and the
    change together, pressing "cook" twice never pays an order twice.
    """
    statement = update(Order).where(Order.status == "placed")
    if USING_POSTGRES:
        waiting = (select(Order.id).where(Order.status == "placed")
                   .order_by(col(Order.id)).limit(HOSTED_BATCH_SIZE).with_for_update(skip_locked=True))
        statement = statement.where(col(Order.id).in_(waiting))
    with Session(engine) as session:
        rows = session.execute(statement.values(status="paying").returning(Order.id, Order.total)).all()
        session.commit()
    return sorted((row.id, row.total) for row in rows)


def set_status(order_id: int, status: str, minutes: int | None = None) -> None:
    """READY. Save the new status of one order (and the delivery time, if given)."""
    with Session(engine) as session:
        order = session.get(Order, order_id)
        order.status = status
        if minutes is not None:
            order.delivery_minutes = minutes
        session.add(order)
        session.commit()
    log.info("Order %d: %s", order_id, status)


async def cook_dish(order_id: int) -> None:
    """READY. Cooking takes COOK_SECONDS. Call it only while you hold a stove."""
    await asyncio.sleep(get_settings().cook_seconds)


@asynccontextmanager
async def reserve_stove(stoves: asyncio.Semaphore):
    async with stoves:
        if not USING_POSTGRES:
            yield
            return
        # A transaction lock coordinates the same slots across Vercel instances.
        while True:
            check = asyncio.create_task(asyncio.to_thread(try_reserve_postgres_stove))
            try:
                connection = await asyncio.shield(check)
            except asyncio.CancelledError:
                check.add_done_callback(release_cancelled_reservation)
                raise
            if connection is not None:
                try:
                    yield
                finally:
                    connection.close()
                return
            await asyncio.sleep(0.25)


def try_reserve_postgres_stove():
    dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
    connection = connect_postgres(dsn)
    reserved = False
    try:
        for slot in range(get_settings().stoves):
            row = connection.execute("SELECT pg_try_advisory_xact_lock(734202, %s)", (slot,)).fetchone()
            if row and row[0]:
                reserved = True
                return connection
        return None
    finally:
        if not reserved:
            connection.close()


def release_cancelled_reservation(result):
    if not result.cancelled() and result.exception() is None:
        connection = result.result()
        if connection is not None:
            connection.close()


async def process_order(order_id: int, total: int, stoves: asyncio.Semaphore, minutes: int) -> None:
    try:
        await take_payment(order_id, total)
    except PaymentFailed:
        await asyncio.to_thread(set_status, order_id, "failed")
        return
    await asyncio.to_thread(set_status, order_id, "paid")
    async with reserve_stove(stoves):
        await asyncio.to_thread(set_status, order_id, "cooking")
        await cook_dish(order_id)
    await asyncio.to_thread(set_status, order_id, "delivered", minutes)


async def process_all(
    claimed: list[tuple[int, int]], client: httpx2.AsyncClient, stoves: asyncio.Semaphore | None = None
) -> None:
    minutes = await delivery_minutes(client)
    if stoves is None:
        stoves = asyncio.Semaphore(get_settings().stoves)
    async with asyncio.TaskGroup() as group:
        for order_id, total in claimed:
            group.create_task(process_order(order_id, total, stoves, minutes))
    log.info("Processed %d orders", len(claimed))
