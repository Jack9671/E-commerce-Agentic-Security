"""Manage seller document metadata and searchable chunks in the existing store."""  # Keep original uploads transient.

from contextlib import contextmanager  # Serialize publishing and deletion.
from hashlib import sha256  # Give identical uploads stable identifiers.
from io import BytesIO  # Parse bounded PDF bytes without saving originals.
from pathlib import PurePosixPath  # Validate display filenames without using them as paths.
from threading import Lock, RLock, BoundedSemaphore  # Bound ingestion and serialize each document.
from typing import Any, Iterator, Literal  # Type catalog and visibility contracts.
from langchain_core.documents import Document  # Preserve source page attribution.
from langchain_text_splitters import RecursiveCharacterTextSplitter  # Keep existing chunk settings.
from langgraph.store.base import PutOp  # Batch vector writes with existing store operations.
from pypdf import PdfReader  # Extract text from supported PDF uploads.
from agent_services.authentication import Account  # Accept verified application identity.
from agent_services.business import require_role  # Restrict document management to sellers.
from agent_services.errors import ServiceError  # Expose safe application failures.

Visibility = Literal["public", "private"]  # Match existing retrieval scopes.
MAX_FILE_BYTES: int = 5 * 1024 * 1024  # Bound upload memory and temporary storage.
MAX_PDF_PAGES: int = 50  # Bound PDF extraction work.
MAX_TEXT_CHARACTERS: int = 100_000  # Bound embedding work after decompression.
MAX_CHUNKS: int = 128  # Bound indexing work per upload.
_guard: Lock = Lock()  # Protect the process-local document lock map.
_locks: dict[str, RLock] = {}  # Serialize a file's upload and deletion.
_ingestion_slots: BoundedSemaphore = BoundedSemaphore(2)  # Keep initial one-worker hosting within bounded memory.


def document_store() -> Any:  # Reuse the search toolkit's managed pool and vector configuration.
    from agent._internal.custom_middlewares.search_toolkit.tools import get_search_store  # Avoid provider imports until use.
    return get_search_store()  # Retrieval and management share identical namespaces.


def namespaces(owner: int, visibility: Visibility, document_id: str) -> tuple[tuple[str, ...], tuple[str, ...]]:  # Construct server-owned storage keys.
    catalog: tuple[str, ...] = ("uploaded_document_catalog", "public") if visibility == "public" else ("uploaded_document_catalog", "seller", str(owner))  # Preserve existing public and private catalogs.
    chunks: tuple[str, ...] = ("uploaded_document", "public", document_id) if visibility == "public" else ("uploaded_document", "seller", str(owner), document_id)  # Preserve retrieval prefixes.
    return catalog, chunks  # Keep both producers and consumers aligned.


def all_items(store: Any, namespace: tuple[str, ...]) -> list[Any]:  # Read complete unembedded namespaces in bounded pages.
    result: list[Any] = []  # Accumulate file records or chunk identifiers.
    while True:  # Avoid a silent fixed result cap.
        page: list[Any] = store.search(namespace, query=None, limit=100, offset=len(result))  # This read performs no embedding call.
        result.extend(page)  # Keep stable store pagination.
        if len(page) < 100:  # The final page may be empty.
            return result  # Return every record in this exact namespace.


def summary(item: Any, visibility: Visibility) -> dict[str, Any]:  # Return metadata without file contents.
    value: dict[str, Any] = item.value  # Existing seeded documents may omit newer metadata fields.
    return {"document_id": item.key, "filename": value["filename"], "visibility": visibility, "status": value.get("status", "failed"), "size_bytes": value.get("size_bytes"), "chunk_count": value.get("chunk_count", 0), "created_at": item.created_at.isoformat(), "updated_at": item.updated_at.isoformat(), "error": value.get("error")}  # Never return passages or digests.


def list_documents(account: Account) -> dict[str, Any]:  # List the current seller's public and private files only.
    require_role(account, "seller")  # Hide management from customers.
    store: Any = document_store()  # Open the store lazily without querying embeddings.
    records: list[dict[str, Any]] = []  # Preserve metadata for all processing statuses.
    for visibility in ("public", "private"):  # Include both owned scopes.
        catalog, _ = namespaces(account.account_id, visibility, "")  # Ignore the unused chunk namespace.
        for item in all_items(store, catalog):  # Public scope also contains other sellers and shared documents.
            if item.value.get("owner_account_id") == account.account_id:  # Never expose another owner's file list.
                records.append(summary(item, visibility))  # Return only the declared metadata fields.
    records.sort(key=lambda item: (item["created_at"], item["document_id"]), reverse=True)  # Show recent uploads first.
    return {"documents": records, "limits": {"max_file_bytes": MAX_FILE_BYTES, "max_pdf_pages": MAX_PDF_PAGES, "max_text_characters": MAX_TEXT_CHARACTERS, "max_chunks": MAX_CHUNKS}}  # Let the UI display current backend limits.


@contextmanager  # Hold one file's lock across publish and cleanup.
def file_lock(document_id: str) -> Iterator[None]:  # Serialize operations in the configured single worker.
    with _guard:  # Create one shared lock for concurrent requests.
        lock: RLock = _locks.setdefault(document_id, RLock())  # Reuse the existing lock.
    with lock:  # A delete cannot race an earlier upload's activation.
        yield  # Preserve synchronization through failure cleanup.


def extract_documents(filename: str, data: bytes) -> list[Document]:  # Validate bounded uploads before making embedding calls.
    if not data or len(data) > MAX_FILE_BYTES:  # Reject empty and oversized input.
        raise ServiceError(413 if data else 422, "invalid_file_size", "Choose a nonempty file no larger than 5 MiB.")  # Give a safe actionable failure.
    suffix: str = PurePosixPath(filename).suffix.lower()  # Select only the documented parsers.
    pages: list[Document] = []  # Preserve PDF page numbers for citations.
    try:  # Translate only parser and encoding failures into a safe input error.
        if suffix == ".pdf":  # Handle text PDFs without optical character recognition.
            reader: PdfReader = PdfReader(BytesIO(data))  # Keep the original file transient.
            if reader.is_encrypted or len(reader.pages) > MAX_PDF_PAGES:  # Bound work and reject protected input.
                raise ServiceError(422, "unsupported_pdf", "Use an unencrypted PDF with no more than 50 pages.")  # Avoid password prompts or partial extraction.
            total: int = 0  # Stop before embedding excessive extracted text.
            for number, page in enumerate(reader.pages, start=1):  # Use human-readable page numbers.
                text: str = page.extract_text() or ""  # Empty scanned pages have no text.
                total += len(text)  # Count decompressed content.
                if total > MAX_TEXT_CHARACTERS:  # Reject the complete file rather than silently truncating it.
                    raise ServiceError(422, "document_too_long", "The document exceeds 100,000 extracted characters.")  # Keep indexing bounded.
                if text.strip():  # Preserve nonempty passages only.
                    pages.append(Document(page_content=text, metadata={"page": number}))  # Retain citation attribution.
        elif suffix in {".md", ".txt"}:  # Accept explicit UTF-8 text formats.
            text = data.decode("utf-8-sig")  # Support a UTF-8 byte-order mark.
            if len(text) > MAX_TEXT_CHARACTERS or "\x00" in text:  # Reject binary or excessive text.
                raise ServiceError(422, "invalid_document_text", "Use UTF-8 text with no more than 100,000 characters.")  # Keep input validation deterministic.
            pages = [Document(page_content=text, metadata={"page": None})] if text.strip() else []  # Reject whitespace-only files below.
        else:  # Never execute or auto-detect an unsupported file format.
            raise ServiceError(415, "unsupported_file_type", "Choose a PDF, Markdown (.md), or text (.txt) file.")  # State accepted formats.
    except ServiceError:  # Preserve documented input failures.
        raise  # Keep their status and code.
    except UnicodeDecodeError:  # Name the supported encoding without echoing file bytes.
        raise ServiceError(422, "invalid_document", "The text file must use UTF-8 encoding.") from None  # Give a useful correction.
    except Exception:  # Parser diagnostics can include file contents.
        raise ServiceError(422, "invalid_document", "The file could not be read as a supported text document.") from None  # Sanitize parser failures.
    if not pages:  # Do not index scanned PDFs or empty text.
        raise ServiceError(422, "no_extractable_text", "The file contains no extractable text.")  # Explain why indexing cannot proceed.
    chunks: list[Document] = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150).split_documents(pages)  # Preserve canonical chunk settings.
    if len(chunks) > MAX_CHUNKS:  # Page boundaries can increase the chunk count.
        raise ServiceError(422, "too_many_chunks", "The document exceeds 128 searchable chunks.")  # Reject rather than publish incomplete content.
    return chunks  # Return validated text before any store mutation.


def ingest_document(*, store: Any, account_id: int, visibility: Visibility, filename: str, data: bytes, document_id: str | None = None) -> dict[str, Any]:  # Share ingestion between HTTP and checked-in seed commands.
    if visibility not in {"public", "private"} or account_id <= 0 or not filename or len(filename) > 255 or "/" in filename or "\\" in filename or any(ord(character) < 32 for character in filename):  # Keep filenames as labels and ownership server supplied.
        raise ServiceError(422, "invalid_document", "A valid filename and visibility are required.")  # Never construct a filesystem destination.
    chunks: list[Document] = extract_documents(filename, data)  # Validate before creating catalog entries.
    digest: str = sha256(data).hexdigest()  # Detect identical content.
    identity: str = document_id or sha256(f"upload:{account_id}:{visibility}:{filename}:{digest}".encode()).hexdigest()  # Preserve seed IDs when explicitly supplied by trusted code.
    catalog, chunk_namespace = namespaces(account_id, visibility, identity)  # Bind all storage to the verified owner.
    with file_lock(identity), _ingestion_slots:  # Bound work and prevent publish/delete races.
        previous: Any = store.get(catalog, identity)  # Reuse an identical completed upload.
        if previous is not None and previous.value.get("owner_account_id") == account_id and previous.value.get("status") == "active" and previous.value.get("source_digest") == digest:  # Avoid repeated provider charges.
            return {**summary(previous, visibility), "reused": True}  # Return the existing metadata.
        record: dict[str, Any] = {"filename": filename, "owner_account_id": account_id, "source_digest": digest, "status": "ingesting", "size_bytes": len(data), "chunk_count": len(chunks)}  # Keep incomplete files out of retrieval.
        store.put(catalog, identity, record, index=False)  # Publish processing metadata without embeddings.
        try:  # A failed upload must remain unavailable to search.
            stale: list[PutOp] = [PutOp(namespace=chunk_namespace, key=item.key, value=None, index=False, ttl=None) for item in all_items(store, chunk_namespace)]  # Remove failed previous chunks.
            if stale:  # Avoid an unnecessary empty batch.
                store.batch(stale)  # Delete stale text and vectors together.
            for start in range(0, len(chunks), 64):  # Preserve the existing embedding batch bound.
                operations: list[PutOp] = []  # Collect one chunk batch.
                for number in range(start, min(start + 64, len(chunks))):  # Keep stable chunk ordering.
                    value: dict[str, Any] = {"text": chunks[number].page_content, "filename": filename, "page": chunks[number].metadata.get("page"), "document_id": identity, "owner_account_id": account_id}  # Preserve retrieval and citation fields.
                    operations.append(PutOp(namespace=chunk_namespace, key=f"{number:08d}", value=value, index=["text"], ttl=None))  # Embed only the extracted passage.
                store.batch(operations)  # Finish this complete embedding batch.
            if len(all_items(store, chunk_namespace)) != len(chunks):  # Never activate a partial index.
                raise RuntimeError("Incomplete indexing")  # Translate this failure below.
        except Exception:  # Keep provider errors and document contents out of logs and responses.
            record.update(status="failed", error="Document indexing failed. You can delete the file or upload it again.")  # Preserve an honest status.
            store.put(catalog, identity, record, index=False)  # Keep partial chunks unavailable.
            raise ServiceError(503, "document_indexing_failed", record["error"]) from None  # Return only a sanitized failure.
        record["status"] = "active"  # Publish only verified complete content.
        store.put(catalog, identity, record, index=False)  # Activation is serialized with deletion.
        return {**summary(store.get(catalog, identity), visibility), "reused": False}  # Return metadata without original bytes.


def upload_document(account: Account, visibility: Visibility, filename: str, data: bytes) -> dict[str, Any]:  # Authenticate the HTTP upload adapter.
    require_role(account, "seller")  # Never accept customer management requests.
    return ingest_document(store=document_store(), account_id=account.account_id, visibility=visibility, filename=filename, data=data)  # Derive owner identity from verified authentication.


def delete_document(account: Account, document_id: str) -> None:  # Hide and remove one owned document.
    require_role(account, "seller")  # Enforce role even for direct service calls.
    store: Any = document_store()  # Reuse the retrieval store.
    with file_lock(document_id):  # An earlier upload must finish before this deletion can complete.
        for visibility in ("public", "private"):  # Locate only an owned catalog entry.
            catalog, chunks = namespaces(account.account_id, visibility, document_id)  # Never accept an owner from the request.
            item: Any = store.get(catalog, document_id)  # Inspect the selected exact key.
            if item is None or item.value.get("owner_account_id") != account.account_id:  # Hide shared and other-seller records.
                continue  # Try the seller's other permitted visibility.
            store.put(catalog, document_id, {**item.value, "status": "deleting"}, index=False)  # Stop retrieval before removing text.
            operations: list[PutOp] = [PutOp(namespace=chunks, key=chunk.key, value=None, index=False, ttl=None) for chunk in all_items(store, chunks)]  # Delete text and its cascading vectors.
            operations.append(PutOp(namespace=catalog, key=document_id, value=None, index=False, ttl=None))  # Remove metadata last in the same batch.
            store.batch(operations)  # A failure leaves an unavailable deleting record for a later retry.
            return  # Confirm removal only after cleanup succeeds.
        raise ServiceError(404, "document_not_found", "Document not found.")  # Do not reveal another seller's file.
