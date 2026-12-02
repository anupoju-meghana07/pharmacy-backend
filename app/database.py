import os
import ssl
from typing import Generator
from dotenv import load_dotenv
from sqlalchemy import create_engine, text
from sqlalchemy.engine import URL
from sqlalchemy.orm import sessionmaker, declarative_base, Session

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "root")
DB_NAME = os.getenv("DB_NAME", "pharmacare_db")
DB_SSL = os.getenv("DB_SSL", "false").strip().lower() in ("1", "true", "yes", "require")
DB_SSL_CA = os.getenv("DB_SSL_CA", "").strip()


def _build_connect_args() -> dict:
    """Builds PyMySQL SSL options when connecting to cloud MySQL/TiDB databases."""
    if not DB_SSL and not DB_SSL_CA:
        return {}
    if DB_SSL_CA and os.path.exists(DB_SSL_CA):
        return {"ssl": {"ca": DB_SSL_CA}}
    ssl_ctx = ssl.create_default_context()
    return {"ssl": ssl_ctx}


CONNECT_ARGS = _build_connect_args()

RAW_DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
DATABASE_URL = (
    RAW_DATABASE_URL
    if RAW_DATABASE_URL
    else URL.create(
        drivername="mysql+pymysql",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
        database=DB_NAME,
    )
)

engine = create_engine(
    DATABASE_URL,
    echo=False,
    connect_args=CONNECT_ARGS,
    pool_pre_ping=True,
    pool_size=int(os.getenv("DB_POOL_SIZE", "10")),
    max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "20")),
    pool_recycle=int(os.getenv("DB_POOL_RECYCLE", "3600")),
)

SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)

Base = declarative_base()


def ensure_database_exists() -> None:
    """Creates the target MySQL database if it does not already exist."""
    if os.getenv("DB_SKIP_CREATE_DATABASE", "false").strip().lower() in ("1", "true", "yes"):
        return
    if RAW_DATABASE_URL:
        return

    root_url = URL.create(
        drivername="mysql+pymysql",
        username=DB_USER,
        password=DB_PASSWORD,
        host=DB_HOST,
        port=DB_PORT,
    )
    temp_engine = create_engine(root_url, connect_args=CONNECT_ARGS, pool_pre_ping=True)
    try:
        with temp_engine.connect() as conn:
            conn.execute(
                text(
                    f"CREATE DATABASE IF NOT EXISTS `{DB_NAME}` "
                    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
                )
            )
            conn.commit()
    except Exception as exc:
        print(f" -> Skipping CREATE DATABASE (assuming pre-provisioned DB '{DB_NAME}'): {exc}")
    finally:
        temp_engine.dispose()


def get_db() -> Generator[Session, None, None]:
    """FastAPI database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_db_connection() -> bool:
    """Verifies that the database engine can successfully connect and query."""
    with engine.connect() as connection:
        connection.execute(text("SELECT 1"))
        return True
