"""Initialize actual local vector stores without requesting embeddings or model output."""  # Restrict all writes to the generated disposable profile.

from pathlib import Path  # Resolve the selected local environment.
import sys  # Locate shared startup when this smoke script runs directly.
sys.path.insert(0, str(Path(__file__).resolve().parents[3]))  # Add only this checkout's backend root.
from serve import configure_environment  # Validate all database targets before importing stores.


def main() -> None:  # Check real application memory/document table setup.
    backend: Path = Path(__file__).resolve().parents[3]  # Locate the backend source configuration.
    configure_environment(backend / ".env.local", True)  # Reject all remote/mixed targets.
    from agent._internal.custom_middlewares.long_term_memory.long_term_memory import close_long_term_memory_store, get_long_term_memory_store  # Construct only the PostgreSQL memory store.
    from agent._internal.custom_middlewares.search_toolkit.tools import close_search_store, get_search_store  # Construct the shared retrieval store.
    try:  # Always close pools even if a schema check fails.
        get_long_term_memory_store()  # Apply actual vector-store migrations and dimension validation without embedding text.
        get_search_store()  # Verify the same local schema from the retrieval consumer.
        print("Local memory and retrieval stores initialized with vector(3072); no provider request made.")  # Distinguish schema proof from live extraction.
    finally:  # Preserve ordinary resource ownership.
        close_search_store()  # Release retrieval sessions.
        close_long_term_memory_store()  # Release memory-store sessions.


if __name__ == "__main__":  # Require an explicit local smoke invocation.
    main()  # Do not run implicitly during test discovery.
