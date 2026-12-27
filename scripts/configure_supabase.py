"""Save Supabase's session pooler URI locally for the SQLite migration."""

import re
import sys
from getpass import getpass
from pathlib import Path
from urllib.parse import quote, urlsplit

from dotenv import dotenv_values, set_key

ENV_FILE = Path(__file__).resolve().parents[1] / ".env"
KEY = "MIGRATION_DATABASE_URL"


def main() -> None:
    if not sys.stdin.isatty():
        sys.exit("Run this command in an interactive terminal.")
    if dotenv_values(ENV_FILE).get(KEY):
        sys.exit(f"{KEY} already exists in .env. No changes made.")
    raw = getpass("Paste the Session pooler URI from Connect (hidden): ").strip()
    try:
        # The dashboard's bracketed placeholder confuses URL parsers.
        # Always discard the password field and prompt for it separately.
        uri = urlsplit(re.sub(r"^(postgres(?:ql)?://postgres\.[a-z0-9]+):[^@]*@", r"\1@", raw))
        valid = (
            uri.scheme in ("postgres", "postgresql")
            and re.fullmatch(r"postgres\.[a-z0-9]+", uri.username or "")
            and re.fullmatch(r"[a-z0-9.-]+\.pooler\.supabase\.com", uri.hostname or "")
            and uri.port == 5432
            and uri.path == "/postgres"
        )
    except ValueError:
        valid = False
    if not valid:
        sys.exit("Copy the original Supabase Session pooler URI on port 5432, including its password placeholder.")
    password = getpass("Enter the project's database password (hidden): ")
    if not password or password.startswith("[YOUR-"):
        sys.exit("No database password provided. No changes made.")
    url = (
        f"postgresql://{uri.username}:{quote(password, safe='')}@"
        f"{uri.hostname}:5432/postgres?sslmode=require"
    )
    set_key(ENV_FILE, KEY, url)
    print(f"Saved {KEY} in .env. No database changes made.")


if __name__ == "__main__":
    main()
