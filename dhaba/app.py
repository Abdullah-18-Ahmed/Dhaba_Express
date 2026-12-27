"""The screen: read a command, run it, show the answer."""
import asyncio
import logging
from getpass import getpass

from dhaba import accounts, orders
from dhaba.database import create_tables
from dhaba.decorators import COMMANDS, command
from dhaba.errors import BadOrder, DhabaError, LoginRequired, RoleDenied
from dhaba.kitchen import process_all, recover_interrupted
from dhaba.logs import setup_logging
from dhaba.models import Order, User
from dhaba.report import generate_report

logger = logging.getLogger(__name__)


class Session:
    """Remembers who is logged in."""

    def __init__(self):
        self.user: User | None = None

    def require_user(self, role: str) -> User:
        if self.user is None:
            raise LoginRequired()
        if self.user.role != role:
            raise RoleDenied()
        return self.user


@command("register")
async def register(session: Session, username: str, role: str = "customer") -> str:
    password = await asyncio.to_thread(getpass, "Password: ")
    # Hashing is slow on purpose, so run it in a thread
    session.user = await asyncio.to_thread(accounts.register, username, password, role)
    return f"Welcome, {username}!"


@command("login")
async def login(session: Session, username: str) -> str:
    password = await asyncio.to_thread(getpass, "Password: ")
    session.user = await asyncio.to_thread(accounts.login, username, password)
    return f"Welcome back, {username}!"


@command("menu")
async def menu(session: Session) -> str:
    dishes = orders.get_menu().values()
    return "\n".join(f"{d.name:<10} Rs {d.price}" for d in dishes)


@command("order")
async def order(session: Session, dish: str, quantity: str = "1", *extra: str) -> str:
    user = session.require_user("customer")
    tokens = [dish, quantity, *extra]
    if len(tokens) % 2:
        raise BadOrder("Use dish and quantity pairs, for example order karahi 1 chai 2")
    selections = []
    for name, count in zip(tokens[::2], tokens[1::2]):
        if not count.isdecimal() or len(count) > 4:
            raise BadOrder("Choose a whole-number quantity from 1 to 20")
        selections.append((name, int(count)))
    placed = orders.place_cart(user, selections)
    return f"Order #{placed.id} placed: {placed.description} - Rs {placed.total:,}"


@command("my-orders")
async def my_orders(session: Session) -> str:
    customer_orders = orders.orders_of(session.require_user("customer"))
    return "\n".join(
        f"#{order.id} {order.description} - Rs {order.total:,} - {order.status}"
        for order in customer_orders
    ) or "You have no orders yet."


@command("cook")
async def cook(session: Session) -> str:
    session.require_user("chef")
    batch, minutes = await process_all()
    return format_batch(batch, minutes, "No waiting orders.")


@command("recover")
async def recover(session: Session) -> str:
    session.require_user("chef")
    batch, minutes = await recover_interrupted()
    return format_batch(batch, minutes, "No interrupted orders.")


def format_batch(batch: list[Order], minutes: int, empty_message: str) -> str:
    outcomes = "\n".join(f"Order #{order.id} ({order.description}): {order.status}" for order in batch)
    return f"{outcomes or empty_message}\nDelivery estimate: {minutes} minutes"


@command("report")
async def report(session: Session) -> str:
    session.require_user("owner")
    summary = await asyncio.to_thread(generate_report)
    status = ", ".join(f"{name}: {count}" for name, count in summary["by_status"].items())
    return (
        f"Orders: {summary['orders']}\n"
        f"By status: {status or 'No orders'}\n"
        f"Revenue: Rs {summary['revenue']:,}\n"
        f"Best seller: {summary['best_seller'] or 'None'}"
    )


async def handle(session: Session, line: str) -> str:
    """Find the command, run it and turn errors into friendly messages."""
    words = line.split()
    if not words or words[0] not in COMMANDS:
        return "Commands: " + ", ".join(COMMANDS) + ", quit"
    name, *args = words
    try:
        return await COMMANDS[name](session, *args)
    except DhabaError as error:
        return f"Sorry: {error}"
    except TypeError:
        logger.exception("Bad arguments for %s", name)
        return f"Please check what you typed after {name}"
    except Exception:
        logger.exception("Unexpected error in %s", name)
        return "Something went wrong. The details are in the log file."


async def run() -> None:
    setup_logging()
    create_tables()
    session = Session()
    print("Dhaba Express. Type help to see the commands.")
    while True:
        line = (await asyncio.to_thread(input, "> ")).strip()
        if line == "quit":
            break
        if line:
            print(await handle(session, line))
