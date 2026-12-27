"""Pay, cook and deliver many orders at the same time."""
import asyncio
import logging
from collections.abc import Awaitable, Callable
from pathlib import Path

import httpx2
from filelock import FileLock, Timeout

from dhaba import config
from dhaba.database import connect
from dhaba.decorators import async_timer
from dhaba.errors import KitchenBusy, PaymentFailed
from dhaba.models import Dish, Order
from dhaba.orders import get_menu, orders_with_status, set_status
from dhaba.services import delivery_minutes, take_payment

logger = logging.getLogger(__name__)
OrderTask = Callable[[Order, list[Dish], asyncio.Semaphore], Awaitable[None]]
SERVER_BATCH_SIZE = 8


async def process_order(
    order: Order, dishes: list[Dish], stoves: asyncio.Semaphore
) -> None:
    """Take one order from placed to delivered, or to failed."""
    try:
        await take_payment(order)
    except PaymentFailed:
        logger.warning("Payment attempts exhausted for order %d", order.id)
        set_status(order, "failed")
        return
    set_status(order, "paid")
    await finish_order(order, dishes, stoves)


async def cook_dish(dish: Dish, stoves: asyncio.Semaphore) -> None:
    async with stoves:
        await asyncio.sleep(dish.cook_seconds)


async def finish_order(order: Order, dishes: list[Dish], stoves: asyncio.Semaphore) -> None:
    if order.status == "paid":
        async with asyncio.TaskGroup() as group:
            for dish in dishes:
                group.create_task(cook_dish(dish, stoves))
        set_status(order, "cooked")
    await asyncio.sleep(0.2)
    set_status(order, "delivered")


@async_timer
async def process_all() -> tuple[list[Order], int]:
    """Process every waiting order. Return the orders and delivery time."""
    return await run_batch(("placed",), process_order)


@async_timer
async def recover_interrupted() -> tuple[list[Order], int]:
    """Finish orders whose payment was already recorded."""
    return await run_batch(("paid", "cooked"), finish_order)


async def run_batch(statuses: tuple[str, ...], work: OrderTask) -> tuple[list[Order], int]:
    if config.DATABASE_URL:
        # A transaction lock works through the pooler and releases on disconnect.
        with connect() as db:
            db.execute("SET LOCAL idle_in_transaction_session_timeout = '75s'")
            locked = db.execute("SELECT pg_try_advisory_xact_lock(72431948) AS locked").fetchone()
            if not locked["locked"]:
                raise KitchenBusy()
            return await process_batch(statuses, work, limit=SERVER_BATCH_SIZE)
    # Share the gate across the CLI and web workers using the same database.
    lock = FileLock(f"{Path(config.DB_PATH).resolve()}.kitchen.lock", timeout=0)
    try:
        with lock:
            return await process_batch(statuses, work)
    except Timeout as error:
        raise KitchenBusy() from error


async def process_batch(
    statuses: tuple[str, ...], work: OrderTask, limit: int | None = None
) -> tuple[list[Order], int]:
    orders = []
    for status in statuses:
        remaining = None if limit is None else limit - len(orders)
        orders.extend(orders_with_status(status, limit=remaining))
    menu = get_menu()
    stoves = asyncio.Semaphore(config.STOVES)
    async with httpx2.AsyncClient(timeout=5) as client, asyncio.TaskGroup() as group:
        weather = group.create_task(delivery_minutes(client))
        for order in orders:
            group.create_task(work(order, [menu[name] for name in order.lines], stoves))
    return orders, weather.result()
