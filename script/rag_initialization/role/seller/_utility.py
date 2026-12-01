"""Adapt checked-in seller fixtures to the packaged document ingestion service."""  # Keep one ingestion implementation.

from hashlib import sha256  # Preserve existing seeded catalog identifiers.
from pathlib import Path  # Read only the caller-selected checked-in source file.
from typing import Any, Literal  # Type the shared store and visibility.
from agent_services.documents import ingest_document  # Reuse production parsing, chunking, publishing, and cleanup.


def ingest_seed_document(*, store: Any, account_id: int, visibility: Literal["public", "private"], source: Path) -> str:  # Preserve the existing seed command's public interface.
    identity: str = sha256(f"seller-seed:{account_id}:{visibility}:{source.name}".encode()).hexdigest()  # Keep seed reruns on the same catalog key.
    result: dict[str, Any] = ingest_document(store=store, account_id=account_id, visibility=visibility, filename=source.name, data=source.read_bytes(), document_id=identity)  # Delegate the actual operation to the packaged service.
    return result["document_id"]  # Preserve the command's existing verification and output.
