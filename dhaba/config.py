"""All settings in one place. Values come from .env."""
import os

from dotenv import load_dotenv

load_dotenv()

DB_PATH: str = os.getenv("DB_PATH", "dhaba.db")
DATABASE_URL: str = os.getenv("DATABASE_URL", "")
VERCEL: bool = os.getenv("VERCEL") == "1"
LOG_FILE: str = os.getenv("LOG_FILE", "dhaba.log")
REPORT_PATH: str = os.getenv("REPORT_PATH", "report.json")
WEATHER_URL: str = os.getenv(
    "WEATHER_URL", "https://api.open-meteo.com/v1/forecast"
)
STOVES: int = int(os.getenv("STOVES", "2"))
PAYMENT_TIMEOUT: float = float(os.getenv("PAYMENT_TIMEOUT", "2"))
