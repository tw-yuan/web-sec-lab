import os
from contextlib import contextmanager

from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

from .config import secret

_pool: ConnectionPool | None = None


def _dsn() -> str:
    return os.environ.get("DATABASE_URL") or secret(os.environ["DB_SECRET"])


def pool() -> ConnectionPool:
    # 延遲建立：gunicorn fork 之後每個 worker 各自一個 pool
    global _pool
    if _pool is None:
        _pool = ConnectionPool(
            _dsn(),
            min_size=1,
            max_size=int(os.environ.get("DB_POOL_MAX", "8")),
            kwargs={"row_factory": dict_row, "autocommit": True},
            open=True,
        )
    return _pool


def query(sql: str, params=None) -> list[dict]:
    with pool().connection() as conn:
        return conn.execute(sql, params).fetchall()


def one(sql: str, params=None) -> dict | None:
    with pool().connection() as conn:
        return conn.execute(sql, params).fetchone()


def execute(sql: str, params=None) -> int:
    with pool().connection() as conn:
        return conn.execute(sql, params).rowcount


@contextmanager
def tx():
    """交易區塊，yield cursor（dict rows）。例外時 rollback。"""
    with pool().connection() as conn:
        with conn.transaction():
            with conn.cursor() as cur:
                yield cur
