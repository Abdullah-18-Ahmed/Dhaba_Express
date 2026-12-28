"""Render the existing Dhaba Express UI for the Online assignment."""
from html import escape
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from pydantic import ValidationError

from app.config import get_settings
from app.database import SessionDep
from app.errors import UsernameTaken
from app.routers.auth import register
from app.schemas import UserCreate
from app.security import COOKIE, authenticate, create_access_token, user_for_token

router = APIRouter(include_in_schema=False)
WEB = Path(__file__).resolve().parents[1] / "dhaba" / "web"


def render(name: str, **fields: str) -> HTMLResponse:
    html = (WEB / name).read_text(encoding="utf-8")
    for marker, file in (("styles", "styles.css"), ("brand", "brand.html"), ("icons", "icons.svg")):
        html = html.replace(f"<!--{marker}-->", (WEB / file).read_text(encoding="utf-8"))
    if name == "index.html":
        html = html.replace("<!--script-->", (WEB / "app.js").read_text(encoding="utf-8"))
    html = html.replace("{{demo-hidden}}", "")
    for key, value in fields.items():
        html = html.replace("{{" + key + "}}", escape(value))
    return HTMLResponse(html)


def auth_page(signup: bool = False, username: str = "", error: str = "") -> HTMLResponse:
    return render("auth.html", online="1", mode="signup" if signup else "login",
                  title="Create account" if signup else "Welcome back",
                  submit="Create account" if signup else "Sign in",
                  autocomplete="new-password" if signup else "current-password",
                  role="customer", error=error, username=username)


@router.get("/")
def index(request: Request, session: SessionDep):
    user = user_for_token(request.cookies.get(COOKIE), session)
    if user is None:
        return auth_page()
    return render("index.html", online="1", role=user.role, username=user.username, hosted="0")


@router.get("/signup")
def signup(request: Request, session: SessionDep):
    if user_for_token(request.cookies.get(COOKIE), session):
        return RedirectResponse("/", status_code=303)
    return auth_page(True)


@router.post("/auth/{mode}")
def sign_in(mode: Literal["login", "signup"], request: Request, session: SessionDep,
            username: Annotated[str, Form()], password: Annotated[str, Form()]):
    if mode == "signup":
        try:
            user = register(UserCreate(username=username, password=password), session)
        except ValidationError:
            return auth_page(True, username, "Use a 3–20 character username with letters, digits, or underscores, and an 8–64 character password.")
        except UsernameTaken as error:
            return auth_page(True, username, str(error))
    else:
        user = authenticate(session, username, password)
        if user is None:
            return auth_page(False, username, "Incorrect username or password")
    response = RedirectResponse("/", status_code=303)
    response.set_cookie(COOKIE, create_access_token(user.username), httponly=True, samesite="strict",
                        secure=get_settings().hosted or request.url.scheme == "https",
                        max_age=get_settings().token_minutes * 60)
    return response


@router.post("/logout", status_code=204)
def sign_out():
    response = Response(status_code=204)
    response.delete_cookie(COOKIE)
    return response
