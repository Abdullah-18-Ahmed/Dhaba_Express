"""Delivered-only sales reporting."""
from collections import Counter

from fastapi import APIRouter
from sqlalchemy.orm import selectinload
from sqlmodel import Session, col, select

from app.database import SessionDep
from app.models import Order
from app.schemas import SalesReport
from app.security import StaffUser

router = APIRouter(prefix="/reports", tags=["reports"])


def summarize(session: Session) -> tuple[SalesReport, dict[str, int]]:
    counts: Counter[str] = Counter()
    units: Counter[str] = Counter()
    revenue = 0
    query = select(Order).options(selectinload(Order.items)).order_by(col(Order.id))
    for order in session.exec(query):
        counts[order.status] += 1
        if order.status == "delivered":
            revenue += order.total
            for line in order.items:
                units[line.dish_name] += line.quantity
    best = units.most_common(1)
    report = SalesReport(orders=counts.total(), by_status=dict(sorted(counts.items())),
                         revenue=revenue, best_seller=best[0][0] if best else None)
    return report, dict(units)


@router.get("/sales")
def sales(staff: StaffUser, session: SessionDep) -> SalesReport:
    return summarize(session)[0]


@router.get("/overview", include_in_schema=False)
def overview(staff: StaffUser, session: SessionDep):
    report, units = summarize(session)
    return {"report": report, "units": units}
