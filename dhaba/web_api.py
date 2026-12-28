"""HTTP entry point and browser sessions for Dhaba Express."""
import asyncio
import mimetypes
import secrets
import time
from contextlib import asynccontextmanager
from hashlib import sha256
from html import escape
from pathlib import Path
from urllib.parse import parse_qs
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, SecretStr, StringConstraints

from dhaba import accounts, config
from dhaba.database import connect, create_tables
from dhaba.errors import DhabaError, KitchenBusy, LoginFailed, LoginRequired, RoleDenied, UsernameTaken
from dhaba.logs import setup_logging
from dhaba.models import User
from dhaba.web_flow import Overview, BatchView, Ticket, DishView, OrderBody, OrderView, ReportView, run_action

WEB = Path(__file__).with_name("web")
COOKIE = "dhaba_session"
SESSION_SECONDS = 8 * 60 * 60


class Credentials(BaseModel):
    model_config = ConfigDict(extra="forbid")
    username: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
    password: SecretStr


class Registration(Credentials):
    role: Literal["customer", "chef", "owner"] = "customer"


class UserView(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    username: str
    role: str


@asynccontextmanager
async def lifespan(app: FastAPI):
    for extension, media_type in {".webp": "image/webp", ".svg": "image/svg+xml", ".woff2": "font/woff2"}.items():
        mimetypes.add_type(media_type, extension)
    setup_logging()
    await asyncio.to_thread(create_tables)
    yield


def same_origin(request: Request) -> None:
    if request.method not in {"GET", "HEAD", "OPTIONS"}:
        origin = request.headers.get("origin")
        scheme = "https" if config.VERCEL else request.url.scheme
        expected = f"{scheme}://{request.url.netloc}"
        if (origin and origin != expected) or request.headers.get("sec-fetch-site") == "cross-site":
            raise HTTPException(status_code=403, detail="This action must start from Dhaba Express")


app = FastAPI(title="Dhaba Express", lifespan=lifespan, dependencies=[Depends(same_origin)])


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/assets/karahi.png", include_in_schema=False)
@app.get("/assets/menu.png", include_in_schema=False)
async def legacy_photo(request: Request):
    return FileResponse(WEB / Path(request.url.path).name)


app.mount("/assets", StaticFiles(directory=WEB / "assets"), name="assets")


@app.middleware("http")
async def cache_policy(request: Request, call_next):
    response = await call_next(request)
    if request.url.path.startswith("/assets/"):
        response.headers["Cache-Control"] = "public, max-age=3600"
    else:
        response.headers["Cache-Control"] = "no-store"
    response.headers["X-Content-Type-Options"] = "nosniff"
    return response


@app.exception_handler(DhabaError)
async def domain_error(request: Request, error: DhabaError) -> JSONResponse:
    if isinstance(error, (LoginFailed, LoginRequired)):
        status = 401
    elif isinstance(error, RoleDenied):
        status = 403
    elif isinstance(error, (UsernameTaken, KitchenBusy)):
        status = 409
    else:
        status = 400
    return JSONResponse(status_code=status, content={"detail": str(error)})


@app.exception_handler(RequestValidationError)
async def invalid_request(request: Request, error: RequestValidationError) -> JSONResponse:
    field = error.errors()[0]["loc"][-1]
    messages = {
        "quantity": "Choose a whole-number quantity from 1 to 20",
        "dish": "Choose a dish from the menu",
        "username": "Enter a username",
        "password": "Enter a password",
    }
    return JSONResponse(status_code=422, content={"detail": messages.get(field, "Check the submitted fields")})


def session_token_hash(request: Request) -> str:
    return sha256(request.cookies.get(COOKIE, "").encode()).hexdigest()


def session_user(request: Request) -> User | None:
    if COOKIE not in request.cookies:
        return None
    with connect() as db:
        row = db.execute(
            "SELECT u.id, u.username, u.role FROM sessions s "
            "JOIN users u ON u.id = s.user_id WHERE s.token_hash = ? AND s.expires > ?",
            (session_token_hash(request), int(time.time())),
        ).fetchone()
    return User(**dict(row)) if row else None


def establish_session(request: Request, response: Response, user: User) -> None:
    now = int(time.time())
    token = secrets.token_urlsafe(32)
    with connect() as db:
        db.execute("DELETE FROM sessions WHERE expires <= ?", (now,))
        if COOKIE in request.cookies:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (session_token_hash(request),))
        db.execute(
            "INSERT INTO sessions (token_hash, user_id, expires) VALUES (?, ?, ?)",
            (sha256(token.encode()).hexdigest(), user.id, now + SESSION_SECONDS),
        )
    response.set_cookie(
        COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
        samesite="strict", secure=config.VERCEL or request.url.scheme == "https",
    )


def revoke_session(request: Request) -> None:
    if COOKIE in request.cookies:
        with connect() as db:
            db.execute("DELETE FROM sessions WHERE token_hash = ?", (session_token_hash(request),))


def render_page(name: str, **fields: str) -> HTMLResponse:
    html = (WEB / name).read_text(encoding="utf-8")
    # Deliver the matching styles and script in the same response as the markup.
    html = html.replace("<!--styles-->", (WEB / "styles.css").read_text(encoding="utf-8"))
    html = html.replace("<!--brand-->", (WEB / "brand.html").read_text(encoding="utf-8"))
    html = html.replace("<!--icons-->", (WEB / "icons.svg").read_text(encoding="utf-8"))
    html = html.replace("{{online}}", "0")
    html = html.replace("{{demo-hidden}}", "" if config.VERCEL else "hidden")
    if name == "index.html":
        html = html.replace("<!--script-->", (WEB / "app.js").read_text(encoding="utf-8"))
    for key, value in fields.items():
        html = html.replace("{{" + key + "}}", escape(value))
    return HTMLResponse(html)


def auth_page(signup: bool, error: str = "", username: str = "", role: str = "customer") -> HTMLResponse:
    return render_page(
        "auth.html",
        mode="signup" if signup else "login",
        title="Create account" if signup else "Welcome back",
        submit="Create account" if signup else "Sign in",
        autocomplete="new-password" if signup else "current-password",
        role=role,
        error=error,
        username=username,
    )


@app.get("/", include_in_schema=False)
def index(request: Request):
    user = session_user(request)
    if user is None:
        return auth_page(False)
    return render_page(
        "index.html", role=user.role, username=user.username,
        hosted="1" if config.VERCEL else "0",
    )


@app.get("/signup", include_in_schema=False)
def signup_page(request: Request):
    if session_user(request):
        return RedirectResponse("/", status_code=303)
    return auth_page(True)


@app.post("/auth/{mode}", include_in_schema=False)
async def authenticate(mode: Literal["login", "signup"], request: Request):
    form = parse_qs((await request.body()).decode("utf-8", errors="replace"))
    name = form.get("username", [""])[0].strip()
    password = form.get("password", [""])[0]
    signup = mode == "signup"
    role = form.get("role", ["customer"])[0]
    if not name or not password:
        return auth_page(signup, "Enter your username and password.", name, role)
    try:
        if signup:
            user = await asyncio.to_thread(accounts.register, name, password, role)
        else:
            user = await asyncio.to_thread(accounts.login, name, password)
    except DhabaError as error:
        return auth_page(signup, str(error), name, role)
    response = RedirectResponse("/", status_code=303)
    await asyncio.to_thread(establish_session, request, response, user)
    return response


@app.get("/session", response_model=UserView | None)
def current_session(request: Request):
    return session_user(request)


@app.post("/register", status_code=201, response_model=UserView)
async def register(body: Registration, request: Request, response: Response):
    user = await asyncio.to_thread(accounts.register, body.username, body.password.get_secret_value(), body.role)
    await asyncio.to_thread(establish_session, request, response, user)
    return user


@app.post("/login", response_model=UserView)
async def login(body: Credentials, request: Request, response: Response):
    user = await asyncio.to_thread(accounts.login, body.username, body.password.get_secret_value())
    await asyncio.to_thread(establish_session, request, response, user)
    return user


@app.post("/logout", status_code=204)
async def logout(request: Request, response: Response) -> Response:
    await asyncio.to_thread(revoke_session, request)
    response.delete_cookie(COOKIE, secure=config.VERCEL or request.url.scheme == "https")
    response.status_code = 204
    return response


@app.get("/menu", response_model=list[DishView])
async def menu():
    return await run_action("menu")


@app.post("/orders", status_code=201, response_model=OrderView)
async def place_order(body: OrderBody, request: Request):
    return await run_action("place", await asyncio.to_thread(session_user, request), body)


@app.get("/orders/me", response_model=list[OrderView])
async def my_orders(request: Request):
    return await run_action("history", await asyncio.to_thread(session_user, request))


@app.get("/kitchen", response_model=list[Ticket])
async def queue(request: Request, include_completed: bool = False):
    return await run_action("board" if include_completed else "queue", await asyncio.to_thread(session_user, request))


@app.get("/reports/overview", response_model=Overview)
async def overview(request: Request):
    return await run_action("overview", await asyncio.to_thread(session_user, request))


@app.post("/reports/overview", response_model=Overview)
async def export_overview(request: Request):
    return await run_action("export", await asyncio.to_thread(session_user, request))


@app.post("/kitchen/cook", response_model=BatchView)
async def cook(request: Request):
    return await run_action("cook", await asyncio.to_thread(session_user, request))


@app.post("/kitchen/recover", response_model=BatchView)
async def recover(request: Request):
    return await run_action("recover", await asyncio.to_thread(session_user, request))


@app.post("/reports", response_model=ReportView)
async def report(request: Request):
    return await run_action("report", await asyncio.to_thread(session_user, request))
