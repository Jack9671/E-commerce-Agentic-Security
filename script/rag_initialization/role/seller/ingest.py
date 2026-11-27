"""Idempotently ingest seller sample documents into PostgreSQL."""  # Keep the seller fixture command separate.

import argparse  # Select one seller or both from the command line.
import os  # Read database and embedding settings.
import sys  # Make the repository package importable when run directly.
from contextlib import contextmanager  # Close the ingestion store after the command.
from pathlib import Path  # Locate fixed seed files and schema SQL.
from typing import Any, Iterator, Literal  # Type store settings and document visibility.

import psycopg  # Prepare the isolated document schema.
from dotenv import load_dotenv  # Read local settings without saving secrets.
from langchain_openai import OpenAIEmbeddings  # Embed seller passages with the active model.
from langgraph.store.postgres import PostgresStore  # Save seller documents in PostgreSQL.
from psycopg.conninfo import make_conninfo  # Quote connection parameters safely.

PROJECT_ROOT: Path = Path(__file__).resolve().parents[3]  # Find the repository root.
sys.path.insert(0, str(PROJECT_ROOT))  # Import only ingestion-local helpers.

from rag_initialization.role.seller._utility import ingest_seed_document  # Save seller samples without graph or page imports.

EMBEDDING_DIMS: int = 3072  # Match the graph and page stores.
SOURCE_ROOT: Path = Path(__file__).resolve().parent / "uploaded_documents"  # Find the checked-in seller samples.
SCHEMA_SQL: Path = PROJECT_ROOT / "postgresql_initialization" / "create_schema_and_data" / "create_agent_data_schema" / "create_agent_data_schema.sql"  # Prepare isolated tables.
SELLER_IDS: tuple[int, int] = (201, 202)  # Limit this fixture command to its two synthetic sellers.
SEED_FILES: tuple[tuple[Literal["public", "private"], str], ...] = (("public", "store_history.md"), ("private", "about_seller.md"))  # Map files to visibility.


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
def open_document_store() -> Iterator[PostgresStore]:  # Open and close one ingestion store.
    index: dict[str, Any] = {  # Mirror the existing store configuration.
        "dims": EMBEDDING_DIMS,  # Match saved vector dimensions.
        "embed": _create_embeddings(),  # Embed seller chunks.
        "fields": ["content.content"],  # Keep the shared store's memory field configuration.
        "distance_type": "cosine",  # Use the graph's similarity metric.
        "ann_index_config": {"kind": "flat"},  # Keep exact search.
    }  # Finish index configuration.
    with PostgresStore.from_conn_string(  # Open a managed PostgreSQL pool.
        agent_data_conninfo(),  # Apply the dedicated schema search path.
        pipeline=False,  # Use ordinary transactions.
        pool_config={"min_size": 1, "max_size": 8},  # Match the graph and page pool settings.
        index=index,  # Enable embeddings for saved passages.
        ttl=None,  # Keep seller documents until explicitly changed.
    ) as store:  # Close the store when this command ends.
        store.setup()  # Prepare LangGraph tables inside agent_data.
        with psycopg.connect(agent_data_conninfo(), autocommit=True) as connection:  # Verify existing vectors before writing.
            with connection.cursor() as cursor:  # Inspect the vector column.
                cursor.execute("SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = 'agent_data.store_vectors'::regclass AND attname = 'embedding'")  # Read its declared size.
                vector_type: str = cursor.fetchone()[0]  # Keep the database result.
        if vector_type != f"vector({EMBEDDING_DIMS})":  # Reject an incompatible embedding space.
            raise RuntimeError(f"agent_data.store_vectors uses {vector_type}; expected vector({EMBEDDING_DIMS}). Rebuild stored vectors before starting the app.")  # Fail before ingestion.
        yield store  # Let the command ingest and inspect the seller corpus.


def main() -> None:  # Ingest the selected seller fixtures.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Ingest seller sample documents.")  # Explain the command.
    parser.add_argument("--account-id", type=int, choices=SELLER_IDS, default=None, help="Ingest only one seller; omit to ingest both.")  # Support the account 201 test run.
    args: argparse.Namespace = parser.parse_args()  # Read the selected account.
    account_ids: tuple[int, ...] = (args.account_id,) if args.account_id is not None else SELLER_IDS  # Choose one or both fixtures.
    load_dotenv(PROJECT_ROOT / ".env", override=False)  # Read configured database and embedding credentials.
    with psycopg.connect(agent_data_conninfo(), autocommit=True) as connection:  # Open the trusted database session.
        with connection.cursor() as cursor:  # Prepare the dedicated schema.
            cursor.execute(SCHEMA_SQL.read_text(encoding="utf-8"))  # ty: ignore[no-matching-overload] -- Execute the fixed checked-in schema script.
    with open_document_store() as store:  # Close the store and pool after ingestion.
        for account_id in account_ids:  # Process only the selected synthetic sellers.
            for visibility, filename in SEED_FILES:  # Ingest the public history and private profile.
                source: Path = SOURCE_ROOT / str(account_id) / visibility / filename  # Build a fixed path, never a model argument.
                document_id: str = ingest_seed_document(store=store, account_id=account_id, visibility=visibility, source=source)  # Save or verify this version.
                catalog_ns: tuple[str, ...] = ("uploaded_document_catalog", "public") if visibility == "public" else ("uploaded_document_catalog", "seller", str(account_id))  # Select the matching catalog.
                record = store.get(catalog_ns, document_id)  # Verify the published record.
                if record is None or record.value.get("status") != "active":  # Reject an incomplete seed.
                    raise RuntimeError(f"Seller {account_id} {visibility} document was not activated.")  # Surface a failed run.
                print(f"seller={account_id} visibility={visibility} document_id={document_id} chunks={record.value['chunk_count']}")  # Report counts without document text.


if __name__ == "__main__":  # Run only by an explicit command.
    main()  # Ingest the selected fixture set.
