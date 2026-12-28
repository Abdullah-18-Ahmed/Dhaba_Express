"""Password verification, signed tokens and access dependencies."""
from datetime import UTC, datetime, timedelta
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import OAuth2PasswordBearer
from jwt.exceptions import InvalidTokenError
from pwdlib import PasswordHash
from pwdlib.exceptions import UnknownHashError
from sqlalchemy import text
from sqlmodel import Session, select

from app.config import get_settings
from app.database import USING_POSTGRES, SessionDep, engine, init_db
from app.models import User

password_hash = PasswordHash.recommended()
DUMMY_HASH = password_hash.hash("dummy-password-for-timing")
COOKIE = "dhaba_online"
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/token", auto_error=False)


def hash_password(password: str) -> str:
    return password_hash.hash(password)


def verify_password(password: str, hashed: str) -> bool:
    try:
        return password_hash.verify(password, hashed)
    except (ValueError, UnknownHashError):
        return False


def authenticate(session: Session, username: str, password: str) -> User | None:
    user = session.exec(select(User).where(User.username == username.strip().lower())).first()
    valid = verify_password(password, user.password_hash if user else DUMMY_HASH)
    return user if valid else None


def create_access_token(username: str, minutes: int | None = None) -> str:
    settings = get_settings()
    expiry = datetime.now(UTC) + timedelta(minutes=settings.token_minutes if minutes is None else minutes)
    return jwt.encode({"sub": username, "exp": expiry}, settings.secret_key, algorithm=settings.algorithm)


def user_for_token(token: str | None, session: Session) -> User | None:
    if not token:
        return None
    settings = get_settings()
    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm],
                             options={"require": ["sub", "exp"]})
    except InvalidTokenError:
        return None
    return session.exec(select(User).where(User.username == payload["sub"])).first()


def get_current_user(request: Request, token: Annotated[str | None, Depends(oauth2_scheme)],
                     session: SessionDep) -> User:
    user = user_for_token(token if token is not None else request.cookies.get(COOKIE), session)
    if user is None:
        raise HTTPException(401, "Could not validate credentials", headers={"WWW-Authenticate": "Bearer"})
    return user


CurrentUser = Annotated[User, Depends(get_current_user)]


def require_staff(user: CurrentUser) -> User:
    if user.role != "staff":
        raise HTTPException(403, "Staff only")
    return user


StaffUser = Annotated[User, Depends(require_staff)]


def ensure_staff_account(_: Annotated[None, Depends(init_db, scope="lifespan")]) -> None:
    settings = get_settings()
    username = settings.staff_username.strip().lower()
    with Session(engine) as session:
        if USING_POSTGRES:
            session.execute(text("SELECT pg_advisory_xact_lock(734201, 1)"))
        user = session.exec(select(User).where(User.username == username)).first()
        if user is None:
            session.add(User(username=username, role="staff", password_hash=hash_password(settings.staff_password)))
            session.commit()
        elif user.role != "staff":
            raise RuntimeError("The staff username is already assigned to a customer.")
