"""Register and log in. Passwords are stored only as Argon2 hashes."""
import logging
import sqlite3

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from psycopg.errors import UniqueViolation

from dhaba.database import connect
from dhaba.errors import DhabaError, LoginFailed, UsernameTaken
from dhaba.models import User

logger = logging.getLogger(__name__)
hasher = PasswordHasher()


def register(username: str, password: str, role: str = "customer") -> User:
    if role not in {"customer", "chef", "owner"}:
        raise DhabaError("Choose customer, chef or owner")
    if len(password) < 8:
        raise DhabaError("Use a password with at least eight characters")
    password_hash = hasher.hash(password)
    try:
        with connect() as db:
            result = db.execute(
                "INSERT INTO users (username, password_hash, role) VALUES (?, ?, ?) RETURNING id",
                (username, password_hash, role),
            )
            user = User(result.fetchone()["id"], username, role)
    except UniqueViolation as error:
        raise UsernameTaken(username) from error
    except sqlite3.IntegrityError as error:
        if error.sqlite_errorcode == sqlite3.SQLITE_CONSTRAINT_UNIQUE:
            raise UsernameTaken(username) from error
        raise
    logger.info("Registered user %d", user.id)
    return user


def login(username: str, password: str) -> User:
    with connect() as db:
        row = db.execute(
            "SELECT id, username, password_hash, role FROM users WHERE username = ?",
            (username,),
        ).fetchone()
    if row is None:
        raise LoginFailed()
    try:
        hasher.verify(row["password_hash"], password)
    except (VerificationError, InvalidHashError) as error:
        raise LoginFailed() from error
    return User(row["id"], row["username"], row["role"])
