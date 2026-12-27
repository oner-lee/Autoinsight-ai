"""数据库连接（SQLite开发 / PostgreSQL生产，通过DATABASE_URL切换）。"""
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import settings

connect_args = {}
if settings.database_url.startswith("sqlite"):
    connect_args = {"check_same_thread": False}

engine = create_engine(settings.database_url, connect_args=connect_args, pool_pre_ping=True)

if settings.database_url.startswith("sqlite"):
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL")
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    pass


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def ensure_new_columns():
    """轻量补充新增列（已有库升级，与Alembic迁移等效）：customers.sector。"""
    cols = {c["name"] for c in inspect(engine).get_columns("customers")}
    if "sector" not in cols:
        with engine.begin() as conn:
            conn.execute(text("ALTER TABLE customers ADD COLUMN sector VARCHAR(20) NOT NULL DEFAULT ''"))
            conn.execute(text("CREATE INDEX IF NOT EXISTS ix_customers_sector ON customers (sector)"))