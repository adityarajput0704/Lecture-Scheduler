import hashlib
import hmac
import os
import secrets
import sqlite3
from contextlib import closing
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
DATABASE_PATH = Path(os.environ.get("DATABASE_PATH", BASE_DIR / "database.db"))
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


def get_db_connection() -> sqlite3.Connection:
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


def init_db() -> None:
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip()
    admin_password = os.environ.get("ADMIN_PASSWORD", "")
    if bool(admin_email) != bool(admin_password):
        raise RuntimeError("Set both ADMIN_EMAIL and ADMIN_PASSWORD to create an admin.")

    with closing(get_db_connection()) as connection:
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        user_columns = {
            column["name"]
            for column in connection.execute("PRAGMA table_info(users)")
        }
        if "name" not in user_columns:
            connection.execute(
                "ALTER TABLE users ADD COLUMN name TEXT NOT NULL DEFAULT ''"
            )
        lecture_columns = {
            column["name"]
            for column in connection.execute("PRAGMA table_info(lectures)")
        }
        if "start_time" not in lecture_columns:
            connection.execute("ALTER TABLE lectures ADD COLUMN start_time TEXT")
        if admin_email:
            connection.execute(
                """
                INSERT OR IGNORE INTO users (email, password, role)
                VALUES (?, ?, 'admin')
                """,
                (admin_email, hash_pw(admin_password)),
            )
        connection.commit()
