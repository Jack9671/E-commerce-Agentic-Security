"""Borrow transaction-scoped backend connections from a bounded pool."""  # Share service connections safely.

import os  # Read only server-controlled connection settings.
from collections.abc import Iterator  # Type the transaction lifetime.
from contextlib import contextmanager  # Commit successful actions and roll back failures.
from threading import Lock  # Serialize lazy pool creation.
from typing import Any  # Type dictionary rows returned by PostgreSQL.
import psycopg  # Type database connections.
from psycopg.conninfo import make_conninfo  # Quote connection parameters safely.
from psycopg.rows import dict_row  # Return named database columns.
from psycopg_pool import ConnectionPool  # Reuse bounded database sessions.
from traditional_services.settings import load_local_settings  # Load optional local settings first.

_pools: dict[str, ConnectionPool] = {}  # Keep one pool per configured traditional_database.
_lock: Lock = Lock()  # Guard first use and shutdown.


def get_pool() -> ConnectionPool:  # Resolve settings at use time for isolated tests too.
    load_local_settings()  # Preserve environment variables already supplied by the server.
    conninfo: str = make_conninfo(host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"], dbname=os.environ["POSTGRES_DB"], user=os.environ["POSTGRES_USER"], password=os.environ["POSTGRES_PASSWORD"], sslmode=os.environ.get("PGSSLMODE", "require"), connect_timeout=10)  # Fail on missing database configuration.
    with _lock:  # Avoid opening duplicate pools for concurrent first requests.
        pool: ConnectionPool | None = _pools.get(conninfo)  # Find the pool for these settings.
        if pool is None or pool.closed:  # Reopen after a completed application lifespan.
            pool = ConnectionPool(conninfo=conninfo, min_size=0, max_size=10, timeout=10, kwargs={"row_factory": dict_row}, open=True)  # Open connections only when required.
            _pools[conninfo] = pool  # Reuse the pool for subsequent actions.
        return pool  # Return its transaction-aware connection manager.


@contextmanager  # Give each service call one complete transaction.
def connect_database() -> Iterator[psycopg.Connection[dict[str, Any]]]:  # Borrow a dictionary-row connection.
    with get_pool().connection() as connection:  # Commit only after a successful service return.
        yield connection  # Roll back automatically when a service raises.


def close_database_pools() -> None:  # Close application-owned connections during shutdown.
    with _lock:  # Avoid racing lazy pool creation.
        for pool in _pools.values():  # Visit each configured traditional_database.
            pool.close()  # Return all sessions to PostgreSQL.
        _pools.clear()  # Permit the next lifespan to start fresh.
