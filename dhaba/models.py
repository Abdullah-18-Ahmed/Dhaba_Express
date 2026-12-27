"""The shapes of our data."""
from dataclasses import dataclass


@dataclass
class User:
    id: int
    username: str
    role: str = "customer"


@dataclass
class Dish:
    name: str
    price: int
    cook_seconds: float


@dataclass
class Order:
    id: int
    user_id: int
    dish: str
    quantity: int
    total: int
    status: str = "placed"
    items: dict[str, int] | None = None

    @property
    def lines(self) -> dict[str, int]:
        return self.items or {self.dish: self.quantity}

    @property
    def description(self) -> str:
        return ", ".join(f"{units} x {name}" for name, units in self.lines.items())
