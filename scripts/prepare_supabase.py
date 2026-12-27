"""Provision the session table after the initial SQLite import."""
from dotenv import dotenv_values
from psycopg import Error

from dhaba.database import SESSIONS_SQL
from dhaba.postgres import connect_postgres
from scripts.migrate_supabase import ROOT


def main() -> None:
    url = dotenv_values(ROOT / ".env").get("MIGRATION_DATABASE_URL")
    if not url:
        raise SystemExit("Set MIGRATION_DATABASE_URL in .env.")
    with connect_postgres(url) as db:
        db.execute("SET LOCAL search_path TO dhaba")
        db.execute(SESSIONS_SQL)
        db.execute("REVOKE ALL ON dhaba.sessions FROM PUBLIC, anon, authenticated, service_role")
    print("Supabase session storage is ready.")


if __name__ == "__main__":
    try:
        main()
    except Error as error:
        code = error.sqlstate or type(error).__name__
        raise SystemExit(f"Could not prepare Supabase session storage ({code}).") from None
