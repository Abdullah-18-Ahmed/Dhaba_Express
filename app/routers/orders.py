"""Order placement, ownership, cancellation and live status."""
import asyncio
import time
from collections.abc import AsyncIterable
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query
from fastapi.sse import EventSourceResponse, ServerSentEvent
from sqlalchemy import update
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.config import get_settings
from app.database import SessionDep, engine
from app.errors import BadOrder, CannotCancel, OrderNotFound
from app.models import Dish, Order, OrderItem
from app.schemas import FINAL_STATUSES, OrderCreate, OrderPublic, OrderStatus, StatusEvent
from app.security import CurrentUser

router = APIRouter(prefix="/orders", tags=["orders"])


def get_owned_order(order_id: Annotated[int, Path(ge=1)], user: CurrentUser, session: SessionDep) -> Order:
    order = session.get(Order, order_id)
    if order is None or (order.user_id != user.id and user.role != "staff"):
        raise OrderNotFound()
    return order


OwnedOrder = Annotated[Order, Depends(get_owned_order)]


def require_customer(user) -> None:
    if user.role != "customer":
        raise HTTPException(403, "Customers only")


@router.post("", status_code=201)
def place_order(body: OrderCreate, user: CurrentUser, session: SessionDep) -> OrderPublic:
    require_customer(user)
    ids = [line.dish_id for line in body.items]
    dishes = {dish.id: dish for dish in session.exec(select(Dish).where(col(Dish.id).in_(ids)))}
    order = Order(user_id=user.id, address=body.address, note=body.note)
    for line in body.items:
        dish = dishes.get(line.dish_id)
        if dish is None:
            raise BadOrder(f"We do not sell dish {line.dish_id}")
        if not dish.available:
            raise BadOrder(f"{dish.name} is sold out today")
        subtotal = dish.price * line.quantity
        order.items.append(OrderItem(dish_id=dish.id, dish_name=dish.name, quantity=line.quantity,
                                     unit_price=dish.price, line_total=subtotal))
        order.total += subtotal
    session.add(order)
    session.commit()
    session.refresh(order)
    return OrderPublic.model_validate(order)


@router.get("")
def list_orders(user: CurrentUser, session: SessionDep, status: OrderStatus | None = None,
                limit: Annotated[int, Query(ge=1, le=50)] = 20,
                offset: Annotated[int, Query(ge=0)] = 0) -> list[OrderPublic]:
    require_customer(user)
    query = select(Order).where(Order.user_id == user.id).options(selectinload(Order.items))
    if status is not None:
        query = query.where(Order.status == status)
    return [OrderPublic.model_validate(row) for row in
            session.exec(query.order_by(col(Order.id).desc()).offset(offset).limit(limit))]


@router.get("/{order_id}")
def read_order(order: OwnedOrder) -> OrderPublic:
    return OrderPublic.model_validate(order)


@router.post("/{order_id}/cancel")
def cancel_order(order: OwnedOrder, session: SessionDep) -> OrderPublic:
    result = session.execute(update(Order).where(Order.id == order.id, Order.status == "placed")
                             .values(status="cancelled"))
    if result.rowcount != 1:
        session.rollback()
        raise CannotCancel()
    session.commit()
    session.refresh(order)
    return OrderPublic.model_validate(order)


def current_status(order_id: int) -> StatusEvent | None:
    with Session(engine) as session:
        order = session.get(Order, order_id)
        if order is None:
            return None
        return StatusEvent(order_id=order.id, status=order.status, delivery_minutes=order.delivery_minutes)


def stream_order_id(order: OwnedOrder) -> int:
    return order.id


@router.get("/{order_id}/events", response_class=EventSourceResponse)
async def order_events(order_id: Annotated[int, Depends(stream_order_id)]) -> AsyncIterable[ServerSentEvent]:
    settings = get_settings()
    duration = min(settings.events_max_seconds, 25) if settings.hosted else settings.events_max_seconds
    deadline = time.monotonic() + duration
    previous = None
    while time.monotonic() < deadline:
        event = await asyncio.to_thread(current_status, order_id)
        if event is None:
            return
        if event != previous:
            yield ServerSentEvent(data=event, event="status")
            previous = event
        if event.status in FINAL_STATUSES:
            return
        await asyncio.sleep(settings.poll_seconds)
