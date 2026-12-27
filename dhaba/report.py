"""Turn all orders into one summary."""
import json
from collections import Counter
from collections.abc import Iterable
from pathlib import Path
from tempfile import NamedTemporaryFile

from dhaba import config
from dhaba.models import Order
from dhaba.orders import all_orders


def build_report(orders: Iterable[Order]) -> dict:
    return summarize(orders)[0]


def summarize(orders: Iterable[Order]) -> tuple[dict, Counter[str]]:
    by_status: Counter[str] = Counter()
    dishes_sold: Counter[str] = Counter()
    revenue = 0
    for order in orders:
        by_status[order.status] += 1
        if order.status == "delivered":
            revenue += order.total
            dishes_sold.update(order.lines)
    return {
        "orders": by_status.total(),
        "by_status": dict(by_status),
        "revenue": revenue,
        "best_seller": dishes_sold.most_common(1)[0][0] if dishes_sold else None,
    }, dishes_sold


def save_report(report: dict, path: str = "report.json") -> None:
    destination = Path(path).resolve()
    temporary = None
    try:
        with NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=destination.parent, delete=False,
        ) as output:
            temporary = Path(output.name)
            json.dump(report, output, indent=2)
            output.write("\n")
        temporary.replace(destination)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def generate_report() -> dict:
    summary = build_report(all_orders())
    if not config.VERCEL:
        save_report(summary, config.REPORT_PATH)
    return summary
