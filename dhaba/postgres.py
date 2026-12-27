"""Verified TLS connections to the Supabase pooler."""
from pathlib import Path

import psycopg

# Published by Supabase at https://supabase-downloads.s3-ap-southeast-1.amazonaws.com/prod/ssl/prod-ca-2021.crt
ROOT_CA = Path(__file__).with_name("prod-ca-2021.crt")


def connect_postgres(url: str) -> psycopg.Connection:
    return psycopg.connect(
        url,
        sslmode="verify-full",
        sslrootcert=str(ROOT_CA.resolve()),
        connect_timeout=10,
        prepare_threshold=None,
    )
