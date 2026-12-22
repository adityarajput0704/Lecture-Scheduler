import hashlib
import hmac
import os
import secrets
from contextlib import closing
from pathlib import Path

import psycopg
from psycopg.rows import dict_row


BASE_DIR = Path(__file__).resolve().parent
SCHEMA_PATH = BASE_DIR / "schema.sql"
PASSWORD_ITERATIONS = 600_000


def hash_pw(password: str) -> str:
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        "sha256", password.encode("utf-8"), salt, PASSWORD_ITERATIONS
    )
    return f"pbkdf2_sha256${PASSWORD_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_pw(password: str, stored_hash: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored_hash.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        expected = bytes.fromhex(digest_hex)
        actual = hashlib.pbkdf2_hmac(
            "sha256",
            password.encode("utf-8"),
            bytes.fromhex(salt_hex),
            int(iterations),
        )
    except (ValueError, TypeError):
        return False
    return hmac.compare_digest(actual, expected)


def get_db_connection() -> psycopg.Connection:
    database_url = os.environ.get("DATABASE_URL", "").strip()
    if not database_url:
        raise RuntimeError("Set DATABASE_URL to connect to PostgreSQL.")
    return psycopg.connect(database_url, row_factory=dict_row)


def init_schema() -> None:
    with closing(get_db_connection()) as connection:
        for statement in SCHEMA_PATH.read_text(encoding="utf-8").split(";"):
            if statement.strip():
                connection.execute(statement)
        legacy_image_column = connection.execute(
            """
            SELECT 1 FROM information_schema.columns
            WHERE table_schema = current_schema()
              AND table_name = 'courses'
              AND column_name = 'image'
            """
        ).fetchone()
        if legacy_image_column is not None:
            connection.execute(
                "ALTER TABLE courses ALTER COLUMN image SET DEFAULT ''"
            )
        connection.commit()


def init_db() -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if bool(admin_email) != bool(admin_password):
        raise RuntimeError("Set both ADMIN_EMAIL and ADMIN_PASSWORD to create an admin.")

    init_schema()
    if admin_email:
        with closing(get_db_connection()) as connection:
            connection.execute(
                """
                INSERT INTO users (email, password, role)
                VALUES (%s, %s, 'admin')
                ON CONFLICT DO NOTHING
                """,
                (admin_email, hash_pw(admin_password)),
            )
            connection.commit()
