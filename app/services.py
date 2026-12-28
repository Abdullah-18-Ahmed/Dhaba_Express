"""Weather estimates and bounded payment attempts."""
import asyncio
import logging
import math
from typing import Annotated

import httpx2
from fastapi import Depends

from app import payment_company
from app.config import get_settings
from app.errors import PaymentFailed
from app.retry import retry

log = logging.getLogger(__name__)


async def weather_client():
    async with httpx2.AsyncClient(timeout=5) as client:
        yield client


WeatherClient = Annotated[httpx2.AsyncClient, Depends(weather_client, scope="lifespan")]


async def delivery_minutes(client: httpx2.AsyncClient) -> int:
    settings = get_settings()
    try:
        response = await client.get(settings.weather_url, params={
            "latitude": settings.city_lat, "longitude": settings.city_lon, "current": "rain",
        })
        response.raise_for_status()
        rain = float(response.json()["current"]["rain"])
        if not math.isfinite(rain):
            raise ValueError("Expected finite rainfall")
    except (httpx2.HTTPError, OSError, KeyError, TypeError, ValueError, OverflowError) as error:
        log.warning("Weather unavailable (%s). Using 30 minutes.", type(error).__name__)
        return 30
    return 50 if rain > 0 else 30


@retry(times=3, on=PaymentFailed)
async def take_payment(order_id: int, amount: int) -> str:
    try:
        async with asyncio.timeout(get_settings().payment_timeout):
            return await payment_company.charge(order_id, amount)
    except (TimeoutError, ConnectionError) as error:
        raise PaymentFailed() from error
