"""The Online API and the shared Dhaba Express browser interface."""
import asyncio
import logging
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from app.config import SettingsDep, get_settings
from app.database import init_db
from app.errors import DhabaError
from app.logs import setup_logging
from app.routers import auth, kitchen, menu, orders, reports
from app.security import ensure_staff_account
from app.web import router as web_router

WEB = Path(__file__).resolve().parents[1] / "dhaba" / "web"
log = logging.getLogger(__name__)

@asynccontextmanager
async def application_lifespan(_app: FastAPI):
    setup_logging()
    _app.state.stoves = asyncio.Semaphore(get_settings().stoves)
    yield


app = FastAPI(
    title="Dhaba Express Online",
    dependencies=[Depends(init_db, scope="lifespan"), Depends(ensure_staff_account, scope="lifespan")],
    lifespan=application_lifespan,
)


@app.middleware("http")
async def add_process_time(request: Request, call_next):
    started = time.perf_counter()
    origin = request.headers.get("origin")
    mutating = request.method not in {"GET", "HEAD", "OPTIONS"}
    scheme = "https" if get_settings().hosted else request.url.scheme
    same_origin = f"{scheme}://{request.url.netloc}"
    if mutating and ((origin and origin != same_origin) or request.headers.get("sec-fetch-site") == "cross-site"):
        response = JSONResponse({"detail": "This action must start from Dhaba Express"}, status_code=403)
    else:
        response = await call_next(request)
    elapsed = (time.perf_counter() - started) * 1000
    response.headers["X-Process-Time"] = f"{elapsed:.3f}"
    response.headers["Cache-Control"] = "public, max-age=3600" if request.url.path.startswith("/assets/") else "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    log.info("%s %s %d %.1f ms", request.method, request.url.path, response.status_code, elapsed)
    return response


@app.exception_handler(DhabaError)
async def dhaba_error_handler(request: Request, exc: DhabaError):
    return JSONResponse({"detail": exc.message}, status_code=exc.status_code)


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, exc: RequestValidationError):
    details = [{"loc": error["loc"], "msg": error["msg"], "type": error["type"]} for error in exc.errors()]
    return JSONResponse({"detail": details}, status_code=422)


@app.get("/health", tags=["health"])
def health(settings: SettingsDep):
    return {"status": "ok", "app": settings.app_name}


@app.get("/app.js", include_in_schema=False)
def javascript():
    return FileResponse(WEB / "app.js", media_type="text/javascript")


for router in (menu.router, auth.router, orders.router, kitchen.router, reports.router, web_router):
    app.include_router(router)
app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")
