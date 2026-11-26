"""Idempotently ingest the shared PDF corpus into PostgreSQL."""  # Keep maintenance code local.

import os  # Read database and embedding settings.
from contextlib import contextmanager  # Close the ingestion store after the command.
from hashlib import sha256  # Preserve deterministic public document IDs.
from io import BytesIO  # Read PDF bytes without a temporary file.
from pathlib import Path  # Keep only the display filename.
from typing import Any, Iterator  # Type store configuration and context management.

import psycopg  # Verify the vector column after store setup.
from dotenv import load_dotenv  # Read local credentials without saving them.
from langchain_core.documents import Document  # Carry PDF page numbers into chunks.
from langchain_openai import OpenAIEmbeddings  # Embed public passages with the active model.
from langchain_text_splitters import RecursiveCharacterTextSplitter  # Preserve existing chunk boundaries.
from langgraph.store.base import PutOp, SearchItem  # Type chunk writes and catalog reads.
from langgraph.store.postgres import PostgresStore  # Save public documents in PostgreSQL.
from psycopg.conninfo import make_conninfo  # Quote connection parameters safely.
from pypdf import PdfReader  # Extract text-layer PDF pages.

EMBEDDING_DIMS: int = 3072  # Match the graph and page stores.
PUBLIC_CATALOG: tuple[str, str] = ("uploaded_document_catalog", "public")  # Match the graph's public catalog.


def agent_data_conninfo() -> str:  # Connect to the isolated LangGraph schema.
    return make_conninfo(  # Build libpq options without manual quoting.
        "",  # Start without saved parameters.
        host=os.environ["POSTGRES_HOST"],  # Select the configured server.
        port=os.environ["POSTGRES_PORT"],  # Select the configured port.
        dbname=os.environ.get("AGENT_DATA_DB", os.environ["POSTGRES_DB"]),  # Use the persistent agent-data database when configured.
        user=os.environ["POSTGRES_USER"],  # Use the trusted backend role.
        password=os.environ["POSTGRES_PASSWORD"],  # Read its secret from the environment.
        options="-c search_path=agent_data,extensions,public",  # Keep LangGraph tables out of public.store.
    )  # Return connection information.


def _create_embeddings() -> OpenAIEmbeddings:  # Match the graph's embedding space.
    return OpenAIEmbeddings(  # Configure the provider explicitly.
        model="text-embedding-3-large",  # Use the active embedding model.
        dimensions=EMBEDDING_DIMS,  # Keep full-size vectors.
        api_key=os.environ["OPENAI_API_KEY"],  # Read the provider key at use time.
        base_url="https://api.openai.com/v1",  # Use OpenAI directly.
        model_kwargs={"encoding_format": "float"},  # Request numeric vectors.
        chunk_size=64,  # Bound each provider request.
        check_embedding_ctx_length=False,  # Send original passage text.
    )  # Return the embedding client.


@contextmanager  # Give the ingestion command ownership of its connection pool.
def open_public_store() -> Iterator[PostgresStore]:  # Open and close one ingestion store.
    index: dict[str, Any] = {  # Mirror the existing store configuration.
        "dims": EMBEDDING_DIMS,  # Match saved vector dimensions.
        "embed": _create_embeddings(),  # Embed public chunks.
        "fields": ["content.content"],  # Keep the shared store's memory field configuration.
        "distance_type": "cosine",  # Use the graph's similarity metric.
        "ann_index_config": {"kind": "flat"},  # Keep exact search.
    }  # Finish index configuration.
    with PostgresStore.from_conn_string(  # Open a managed PostgreSQL pool.
        agent_data_conninfo(),  # Apply the dedicated schema search path.
        pipeline=False,  # Use ordinary transactions.
        pool_config={"min_size": 1, "max_size": 8},  # Match the graph and page pool settings.
        index=index,  # Enable embeddings for saved passages.
        ttl=None,  # Keep public documents until explicitly changed.
    ) as store:  # Close the store when this command ends.
        store.setup()  # Prepare LangGraph tables inside agent_data.
        with psycopg.connect(agent_data_conninfo(), autocommit=True) as connection:  # Verify existing vectors before writing.
            with connection.cursor() as cursor:  # Inspect the vector column.
                cursor.execute("SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = 'agent_data.store_vectors'::regclass AND attname = 'embedding'")  # Read its declared size.
                vector_type: str = cursor.fetchone()[0]  # Keep the database result.
        if vector_type != f"vector({EMBEDDING_DIMS})":  # Reject an incompatible embedding space.
            raise RuntimeError(f"agent_data.store_vectors uses {vector_type}; expected vector({EMBEDDING_DIMS}). Rebuild stored vectors before starting the app.")  # Fail before ingestion.
        yield store  # Let the command ingest and inspect the public corpus.


def _list_all(store: PostgresStore, namespace: tuple[str, ...]) -> list[SearchItem]:  # Read a complete namespace.
    requested: int = 32  # Start with a small request.
    while True:  # Increase the request until all items fit.
        items: list[SearchItem] = store.search(namespace, query=None, filter=None, limit=requested, offset=0)  # Read a trusted prefix.
        if len(items) < requested:  # Detect the complete result.
            return items  # Return every item.
        requested *= 2  # Avoid a fixed catalog or chunk cap.


def ingest_public_pdf(store: PostgresStore, filename: str, data: bytes) -> str:  # Save one public text-layer PDF.
    clean_name: str = Path(filename.replace("\\", "/")).name  # Preserve the existing display name rule.
    if Path(clean_name).suffix.lower() != ".pdf":  # Restrict the maintenance command to PDFs.
        raise ValueError("Public ingestion requires a .pdf file.")  # Explain unsupported input.
    reader: PdfReader = PdfReader(BytesIO(data))  # Read the uploaded PDF bytes.
    pages: list[Document] = [Document(page_content=page.extract_text() or "", metadata={"page": number + 1}) for number, page in enumerate(reader.pages)]  # Preserve page citations.
    if not any(page.page_content.strip() for page in pages):  # Reject PDFs without extractable text.
        raise ValueError("The file contains no extractable text.")  # Avoid an empty index entry.
    splitter: RecursiveCharacterTextSplitter = RecursiveCharacterTextSplitter(chunk_size=1000, chunk_overlap=150)  # Match current public chunks.
    chunks: list[Document] = splitter.split_documents(pages)  # Keep page metadata on passages.
    document_id: str = sha256(clean_name.encode() + b"\0" + data).hexdigest()  # Match existing public document IDs.
    chunk_ns: tuple[str, str, str] = ("uploaded_document", "public", document_id)  # Match graph search namespaces.
    prior = store.get(PUBLIC_CATALOG, document_id)  # Check an earlier ingestion.
    if prior is not None and prior.value.get("status") == "active" and len(_list_all(store, chunk_ns)) == len(chunks):  # Verify idempotent active content.
        return document_id  # Skip unchanged embeddings.
    record: dict[str, Any] = {"filename": clean_name, "status": "ingesting", "chunk_count": len(chunks)}  # Hide incomplete content.
    store.put(PUBLIC_CATALOG, document_id, record, index=False)  # Save the initial catalog status.
    try:  # Mark incomplete ingestion as failed.
        for batch_start in range(0, len(chunks), 64):  # Bound provider embedding batches.
            operations: list[PutOp] = []  # Collect one batch of chunk writes.
            for number in range(batch_start, min(batch_start + 64, len(chunks))):  # Write each cited passage.
                chunk: Document = chunks[number]  # Read its text and page.
                value: dict[str, Any] = {"text": chunk.page_content, "filename": clean_name, "page": chunk.metadata["page"], "document_id": document_id}  # Match graph citation fields.
                operations.append(PutOp(namespace=chunk_ns, key=f"{number:08d}", value=value, index=["text"], ttl=None))  # Embed only text.
            store.batch(operations)  # Persist the bounded batch.
        if len(_list_all(store, chunk_ns)) != len(chunks):  # Verify every saved chunk.
            raise RuntimeError("The document was not fully indexed.")  # Keep partial content hidden.
    except Exception:  # Preserve an honest catalog state.
        record["status"] = "failed"  # Mark content unavailable to graph search.
        store.put(PUBLIC_CATALOG, document_id, record, index=False)  # Save failure status.
        raise  # Return the original ingestion error.
    record["status"] = "active"  # Publish the complete document.
    store.put(PUBLIC_CATALOG, document_id, record, index=False)  # Make its chunks searchable.
    return document_id  # Return the stable public identifier.


def list_public_documents(store: PostgresStore) -> list[dict[str, Any]]:  # Summarize public catalog records.
    return [{"document_id": item.key, **item.value} for item in _list_all(store, PUBLIC_CATALOG)]  # Keep all public versions visible.

PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]  # Find the repository root.
DOCUMENTS_DIR: Path = Path(__file__).resolve().parent / "uploaded_documents"  # Select the checked-in public corpus.
SCHEMA_SQL: Path = PROJECT_ROOT / "postgresql_initialization" / "create_schema_and_data" / "create_agent_data_schema" / "create_agent_data_schema.sql"  # Prepare isolated tables.


def main() -> None:  # Ingest every shared text-layer PDF.
    load_dotenv(PROJECT_ROOT / ".env", override=False)  # Read local configuration only when needed.
    pdf_paths: list[Path] = sorted(DOCUMENTS_DIR.glob("*.pdf"))  # Find public source files.
    if not pdf_paths:  # Avoid an empty migration.
        raise FileNotFoundError("No public PDF files were found.")  # Explain the missing source.
    with psycopg.connect(agent_data_conninfo(), autocommit=True) as connection:  # Connect with trusted backend credentials.
        with connection.cursor() as cursor:  # Apply the isolated schema SQL.
            cursor.execute(SCHEMA_SQL.read_text(encoding="utf-8"))  # Keep business public.store intact.
    with open_public_store() as store:  # Close the ingestion connection pool after this command.
        for pdf_path in pdf_paths:  # Embed and save each public document.
            ingest_public_pdf(store=store, filename=pdf_path.name, data=pdf_path.read_bytes())  # Reuse unchanged public versions.
        records = list_public_documents(store=store)  # Read the verified catalog.
    active = [record for record in records if record["status"] == "active"]  # Count searchable documents only.
    print(f"Indexed {len(active)} public PDFs and {sum(record['chunk_count'] for record in active)} chunks.")  # Report counts without content.


if __name__ == "__main__":  # Run ingestion only when requested.
    main()  # Build or confirm the public index.
