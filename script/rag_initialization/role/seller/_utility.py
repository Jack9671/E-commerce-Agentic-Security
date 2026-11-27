"""Store seller seed documents without importing graph or page code."""  # Keep ingestion local to maintenance.

from hashlib import sha256  # Give each seed document a stable identifier and content digest.
from pathlib import Path  # Read the checked-in Markdown source.
from typing import Any, Literal  # Type catalog values and visibility.

from langchain_core.documents import Document  # Carry text into the existing splitter.
from langchain_text_splitters import RecursiveCharacterTextSplitter  # Match document chunk boundaries.
from langgraph.store.base import PutOp, SearchItem  # Type writes and verification reads.
from langgraph.store.postgres import PostgresStore  # Write through the configured PostgreSQL store.


def _list_all(store: PostgresStore, namespace: tuple[str, ...]) -> list[SearchItem]:  # Read a complete document namespace.
    requested: int = 32  # Start with a small request.
    while True:  # Grow until the full namespace is returned.
        items: list[SearchItem] = store.search(namespace, query=None, filter=None, limit=requested, offset=0)  # Read without embedding a query.
        if len(items) < requested:  # Detect the last page.
            return items  # Return every chunk.
        requested *= 2  # Avoid a fixed result cap.


def ingest_seed_document(*, store: PostgresStore, account_id: int, visibility: Literal["public", "private"], source: Path) -> str:  # Save one seller seed file.
    if account_id <= 0 or visibility not in {"public", "private"}:  # Require a valid fixed seller and scope.
        raise ValueError("A seller account and visibility are required.")  # Reject an invalid namespace.
    data: bytes = source.read_bytes()  # Read the checked-in sample file.
    content: str = data.decode("utf-8-sig")  # Require a readable Markdown document.
    if source.suffix.lower() != ".md" or not content.strip():  # Reject empty or unexpected seed files.
        raise ValueError("Seller seed documents must be nonempty Markdown files.")  # Avoid empty index entries.
    document_id: str = sha256(f"seller-seed:{account_id}:{visibility}:{source.name}".encode()).hexdigest()  # Keep reruns on one catalog key.
    digest: str = sha256(data).hexdigest()  # Detect edits to the source content.
    catalog_ns: tuple[str, ...] = ("uploaded_document_catalog", "public") if visibility == "public" else ("uploaded_document_catalog", "seller", str(account_id))  # Match graph catalog prefixes.
    chunk_ns: tuple[str, ...] = ("uploaded_document", "public", document_id) if visibility == "public" else ("uploaded_document", "seller", str(account_id), document_id)  # Match graph search prefixes.
    splitter: RecursiveCharacterTextSplitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)  # Preserve existing chunk settings.
    chunks: list[Document] = splitter.split_documents([Document(page_content=content, metadata={"page": None})])  # Keep citation metadata.
    prior = store.get(catalog_ns, document_id)  # Inspect an earlier seed run.
    saved_chunks: list[SearchItem] = _list_all(store, chunk_ns)  # Check all existing vectors.
    if prior is not None and prior.value.get("status") == "active" and prior.value.get("source_digest") == digest and len(saved_chunks) == len(chunks):  # Skip an unchanged complete seed.
        return document_id  # Avoid duplicate records or embedding calls.
    record: dict[str, Any] = {"filename": source.name, "status": "ingesting", "chunk_count": len(chunks), "owner_account_id": account_id, "source_digest": digest}  # Hide work until verified.
    store.put(catalog_ns, document_id, record, index=False)  # Persist the inactive catalog entry.
    try:  # Mark any interrupted replacement as unavailable.
        for item in saved_chunks:  # Remove stale chunks from a changed version.
            store.delete(chunk_ns, item.key)  # Delete its vector and text.
        for batch_start in range(0, len(chunks), 64):  # Keep provider requests within the existing batch size.
            operations: list[PutOp] = []  # Collect this batch of indexed writes.
            for number in range(batch_start, min(batch_start + 64, len(chunks))):  # Save each cited passage.
                value: dict[str, Any] = {"text": chunks[number].page_content, "filename": source.name, "page": None, "document_id": document_id, "owner_account_id": account_id}  # Match graph citation fields.
                operations.append(PutOp(namespace=chunk_ns, key=f"{number:08d}", value=value, index=["text"], ttl=None))  # Embed only passage text.
            store.batch(operations)  # Persist the complete embedding batch.
        if len(_list_all(store, chunk_ns)) != len(chunks):  # Verify the saved passage count.
            raise RuntimeError("Seller document indexing is incomplete.")  # Keep an incomplete record hidden.
    except Exception:  # Preserve an honest catalog status.
        record["status"] = "failed"  # Mark incomplete content unavailable to search.
        store.put(catalog_ns, document_id, record, index=False)  # Save the failure state.
        raise  # Return the original error to the command.
    record["status"] = "active"  # Publish the verified document.
    store.put(catalog_ns, document_id, record, index=False)  # Make its chunks searchable.
    return document_id  # Return the stable seed identifier.
