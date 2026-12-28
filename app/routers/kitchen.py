"""Staff kitchen controls and dashboard data."""
import asyncio

from fastapi import APIRouter, BackgroundTasks, Request
from sqlalchemy.orm import selectinload
from sqlmodel import col, select

from app.database import SessionDep
from app.kitchen import claim_waiting_orders, process_all
from app.models import Order
from app.schemas import CookStarted
from app.security import StaffUser
from app.services import WeatherClient

router = APIRouter(prefix="/kitchen", tags=["kitchen"])


@router.post("/cook", status_code=202)
async def start_cooking(staff: StaffUser, client: WeatherClient,
                        background_tasks: BackgroundTasks, request: Request) -> CookStarted:
    claimed = await asyncio.to_thread(claim_waiting_orders)
    if claimed:
        background_tasks.add_task(process_all, claimed, client, request.app.state.stoves)
    return CookStarted(waiting=len(claimed))


@router.get("")
def board(staff: StaffUser, session: SessionDep):
    active = ("placed", "paying", "paid", "cooking")
    query = select(Order).options(selectinload(Order.items)).order_by(col(Order.id).desc())
    waiting = session.exec(query.where(col(Order.status).in_(active))).all()
    completed = session.exec(query.where(col(Order.status).not_in(active)).limit(30)).all()
    return [{"id": order.id, "status": order.status, "items": [
        {"dish": line.dish_name, "quantity": line.quantity} for line in order.items
    ]} for order in (*waiting, *completed)]
