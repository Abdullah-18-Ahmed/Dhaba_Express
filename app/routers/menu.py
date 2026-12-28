"""Public menu and dish lookup."""
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query
from sqlmodel import col, select

from app.database import SessionDep
from app.models import Dish
from app.schemas import DishPublic, MenuFilter

router = APIRouter(prefix="/menu", tags=["menu"])


@router.get("", response_model=list[DishPublic])
def read_menu(filters: Annotated[MenuFilter, Query()], session: SessionDep):
    query = select(Dish).where(col(Dish.available).is_(True))
    if filters.max_price is not None:
        query = query.where(Dish.price <= filters.max_price)
    if filters.spicy is not None:
        query = query.where(col(Dish.spicy).is_(filters.spicy))
    if filters.search:
        query = query.where(col(Dish.name).icontains(filters.search, autoescape=True))
    return session.exec(query.order_by(col(Dish.name))).all()


@router.get("/{dish_id}", response_model=DishPublic)
def read_dish(dish_id: Annotated[int, Path(ge=1)], session: SessionDep):
    dish = session.get(Dish, dish_id)
    if not dish or not dish.available:
        raise HTTPException(404, "Dish not found")
    return dish
