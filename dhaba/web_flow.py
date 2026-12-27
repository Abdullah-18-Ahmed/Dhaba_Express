"""Map web actions to the same application logic used by the CLI."""
from collections import deque
from typing import Annotated, Literal, NotRequired, TypedDict

from langchain_core.runnables import RunnableLambda
from langgraph.graph import END, START, StateGraph
from langsmith import tracing_context
from pydantic import BaseModel, ConfigDict, Field

from dhaba import config, kitchen, orders
from dhaba.errors import LoginRequired, RoleDenied
from dhaba.models import User
from dhaba.report import generate_report, save_report, summarize


class DishView(BaseModel):
    name: str
    price: int


class Line(BaseModel):
    model_config = ConfigDict(extra="forbid")
    dish: str
    quantity: Annotated[int, Field(strict=True, ge=1, le=20)] = 1


class Cart(BaseModel):
    model_config = ConfigDict(extra="forbid")
    items: list[Line] = Field(min_length=1)


OrderBody = Line | Cart


class Ticket(BaseModel):
    id: int
    items: list[Line]
    status: str


class OrderView(Ticket):
    total: int


def ticket(order) -> Ticket:
    items = [Line(dish=name, quantity=count) for name, count in order.lines.items()]
    return Ticket(id=order.id, items=items, status=order.status)


def customer_view(order) -> OrderView:
    return OrderView(**ticket(order).model_dump(), total=order.total)


class BatchView(BaseModel):
    orders: list[Ticket]
    delivery_minutes: int


class ReportView(BaseModel):
    orders: int
    by_status: dict[str, int]
    revenue: int
    best_seller: str | None


class Overview(BaseModel):
    report: ReportView
    units: dict[str, int]


Action = Literal["export", "overview", "board", "menu", "place", "history", "queue", "cook", "recover", "report"]
Result = Overview | list[DishView] | OrderView | list[OrderView] | list[Ticket] | BatchView | ReportView


class WorkflowState(TypedDict):
    action: Action
    user: User | None
    order: NotRequired[OrderBody]
    result: NotRequired[Result]


def normalize(state: WorkflowState) -> dict[str, OrderBody]:
    if state["action"] == "place":
        body = state["order"]
        lines = body.items if isinstance(body, Cart) else [body]
        return {"order": Cart(items=[
            Line(dish=line.dish.strip().lower(), quantity=line.quantity) for line in lines
        ])}
    return {}


def require_user(state: WorkflowState) -> User:
    user = state["user"]
    if user is None:
        raise LoginRequired()
    return user


def authorized_action(state: WorkflowState) -> Action:
    roles = {
        "place": "customer", "history": "customer", "queue": "chef",
        "cook": "chef", "recover": "chef", "report": "owner", "overview": "owner", "export": "owner", "board": "chef",
    }
    role = roles.get(state["action"])
    if role and require_user(state).role != role:
        raise RoleDenied()
    return state["action"]


def read_menu(state: WorkflowState):
    menu = orders.get_menu()
    return {"result": [DishView(name=dish.name, price=dish.price) for dish in menu.values()]}


def place(state: WorkflowState):
    body = state["order"]
    order = orders.place_cart(require_user(state), [(line.dish, line.quantity) for line in body.items])
    return {"result": customer_view(order)}


def history(state: WorkflowState):
    customer_orders = orders.orders_of(require_user(state))
    return {"result": [customer_view(order) for order in customer_orders]}


def read_queue(state: WorkflowState):
    active = {"placed", "paid", "cooked"}
    pending = []
    completed = deque(maxlen=30)
    for order in orders.all_orders():
        if order.status in active:
            pending.append(ticket(order))
        elif state["action"] == "board":
            completed.appendleft(ticket(order))
    return {"result": [*pending, *completed]}


async def run_kitchen(state: WorkflowState):
    work = kitchen.recover_interrupted if state["action"] == "recover" else kitchen.process_all
    batch, minutes = await work()
    return {"result": BatchView(
        orders=[ticket(order) for order in batch], delivery_minutes=minutes,
    )}


def sales_report(state: WorkflowState):
    if state["action"] in {"overview", "export"}:
        report, units = summarize(orders.all_orders())
        if state["action"] == "export" and not config.VERCEL:
            save_report(report, config.REPORT_PATH)
        return {"result": Overview(report=ReportView.model_validate(report), units=units)}
    return {"result": ReportView.model_validate(generate_report())}


def compile_workflow():
    graph = StateGraph(WorkflowState)
    graph.add_node("normalize", RunnableLambda(normalize))
    nodes = {
        "read_menu": read_menu,
        "place_order": place,
        "read_history": history,
        "read_queue": read_queue,
        "run_kitchen": run_kitchen,
        "sales_report": sales_report,
    }
    for name, handler in nodes.items():
        graph.add_node(name, handler)
        graph.add_edge(name, END)
    graph.add_edge(START, "normalize")
    graph.add_conditional_edges("normalize", authorized_action, {
        "menu": "read_menu",
        "place": "place_order",
        "history": "read_history",
        "board": "read_queue",
        "overview": "sales_report",
        "export": "sales_report",
        "queue": "read_queue",
        "cook": "run_kitchen",
        "recover": "run_kitchen",
        "report": "sales_report",
    })
    return graph.compile()


workflow = compile_workflow()


async def run_action(action: Action, user: User | None = None, order: OrderBody | None = None) -> Result:
    state: WorkflowState = {"action": action, "user": user}
    if order is not None:
        state["order"] = order
    with tracing_context(enabled=False):
        result = await workflow.ainvoke(state)
    return result["result"]
