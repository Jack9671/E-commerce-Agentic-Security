"""Serialize lazy application-store construction and its PostgreSQL migrations."""  # Memory and uploaded documents share one physical store schema.

from functools import lru_cache, wraps  # Preserve cached store and cleanup interfaces.
from threading import RLock  # Avoid duplicate cold-start pools in one process.
from typing import Any, Callable  # Type the shared store-factory adapter.
import psycopg  # Serialize migrations across independently started backend processes too.

_initialization: RLock = RLock()  # Protect the cache lookup as well as construction.


def serialized_store(factory: Callable[[], Any]) -> Callable[[], Any]:  # Keep each feature's existing pool ownership.
    cached: Any = lru_cache(maxsize=1)(factory)  # Reuse one successfully initialized feature store.
    @wraps(factory)  # Preserve useful source and symbol information.
    def get() -> Any:  # Prevent concurrent cache misses from opening duplicate pools.
        with _initialization:  # Memory and search use the same application schema.
            return cached()  # Cache the successful result before another request enters.
    get.cache_clear = cached.cache_clear  # type: ignore[attr-defined] # Preserve the established shutdown and test interface.
    return get  # Return a normal zero-argument store getter.


def setup_store(store: Any, conninfo: str, dimensions: int) -> None:  # Guard the actual migration boundary in PostgreSQL.
    with psycopg.connect(conninfo, autocommit=True) as connection:  # Hold a separate session while the store's own pool migrates.
        connection.execute("SELECT pg_advisory_lock(8603052001)")  # Serialize only application-store setup in this agent_database.
        try:  # Release the advisory lock even after failed setup.
            store.setup()  # Preserve LangGraph's idempotent store and vector migrations.
            row: Any = connection.execute("SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = 'agent_data.store_vectors'::regclass AND attname = 'embedding'").fetchone()  # Check the shared vector space after migrations.
            if row is None or row[0] != f"vector({dimensions})":  # Never query or write incompatible vectors.
                raise RuntimeError("The application vector store has incompatible embedding dimensions.")  # Keep connection details out of errors.
        finally:  # Session close is an additional cleanup boundary.
            connection.execute("SELECT pg_advisory_unlock(8603052001)")  # Release setup capacity for later processes.
