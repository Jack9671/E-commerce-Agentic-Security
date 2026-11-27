from services.settings import load_local_settings  # Centralize source-local environment loading.
from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
import atexit  # Close this toolkit's store at process exit.
import os  # Read database reader credentials.
import time
import hashlib  # Provide SHA-256 hashing.
import hmac  # Sign authenticated identity claims.
import psycopg  # Report model-generated SQL errors without stopping the graph.
from psycopg.conninfo import make_conninfo  # Quote backend login settings safely.
from psycopg.rows import dict_row  # Return dictionary rows from a fresh backend connection.
from pathlib import Path  # Locate project environment settings.
from contextlib import contextmanager  # Return borrowed reader sessions.
from collections.abc import Generator  # Type reader connection lifetime.
from langchain.tools import ToolRuntime  # Receive the trusted invocation context.
from agent._internal.schema.context import MyAgentContext  # Type trusted invocation context.

from typing import Any, cast  # Type search-result dictionaries and cast psycopg's dynamic row factory.
from contextlib import ExitStack  # Keep this feature's store pool alive.
from functools import lru_cache  # Open this feature's store once per process.
from urllib.parse import urlsplit  # Accept only webpage links from search results.

from ddgs import DDGS  # Search the web and extract page text.
from ddgs.exceptions import DDGSException  # Recognize search and extraction failures.
from langchain_core.tools import BaseTool  # Preserve the registered class-based tools.
from langgraph.store.base import SearchItem  # Type scored memory and document results.
from langgraph.store.postgres import PostgresStore  # Persist searchable memory and document vectors.
from langchain_openai import OpenAIEmbeddings  # Embed document and memory search queries.
from langmem import create_search_memory_tool  # Use LangMem's account memory search.
from psycopg_pool import ConnectionPool  # Check pooled connections before reuse.

SEARCH_SCORE_CUTOFF: float = 0.0  # Apply the current minimum similarity score to both searches.
EMBEDDING_DIMS: int = 3072  # Match the stored OpenAI vectors.
_open_stacks: list[ExitStack] = []  # Keep this toolkit's store contexts alive.

load_local_settings()  # Read project settings from any working directory.
_reader_pools: dict[str, ConnectionPool] = {}  # Own reader sessions within the search toolkit.


@contextmanager  # Return each borrowed reader session to its own login pool.
def get_reader_connection(db_user: str, db_password: str) -> Generator[psycopg.Connection[dict[str, Any]]]:  # Use the selected reader login.
    conninfo: str = make_conninfo(host=os.environ["POSTGRES_HOST"], port=os.environ["POSTGRES_PORT"], dbname=os.environ["POSTGRES_DB"], user=db_user, password=db_password, sslmode=os.environ.get("PGSSLMODE", "prefer"))  # Preserve reader settings.
    pool: ConnectionPool | None = _reader_pools.get(conninfo)  # Keep reader identities separate.
    if pool is None or pool.closed:  # Open this login's pool only when first used.
        pool = ConnectionPool(conninfo=conninfo, min_size=1, max_size=10, timeout=10, kwargs={"row_factory": dict_row}, open=True)  # Preserve prior reader pool behavior.
        _reader_pools[conninfo] = pool  # Reuse this reader login later.
    with pool.connection() as conn:  # Finish the transaction and return the session.
        yield cast(psycopg.Connection[dict[str, Any]], conn)  # Run the account-scoped query with dictionary rows.


@atexit.register  # Release reader sessions independently of vector store sessions.
def close_reader_pools() -> None:  # Close every toolkit-owned reader pool.
    for pool in _reader_pools.values():  # Visit each login and database pair.
        if not pool.closed:  # Skip already closed pools.
            pool.close()  # Release its sessions.
    _reader_pools.clear()  # Remove stale references.


def create_embeddings() -> OpenAIEmbeddings:  # Configure embeddings owned by this search feature.
    return OpenAIEmbeddings(  # Use the same vector space as the page and ingestion adapters.
        model="text-embedding-3-large",  # Select the existing embedding model.
        dimensions=EMBEDDING_DIMS,  # Request its full vector length.
        api_key=os.environ["OPENAI_API_KEY"],  # Read the credential at use time.
        base_url="https://api.openai.com/v1",  # Call OpenAI directly.
        model_kwargs={"encoding_format": "float"},  # Request numeric vectors.
        chunk_size=64,  # Bound each embedding request.
        check_embedding_ctx_length=False,  # Embed the original text without prefixes.
    )  # Return this feature's client.


def _store_conninfo() -> str:  # Keep LangGraph tables separate from public.store.
    return make_conninfo(  # Quote database settings safely.
        "",  # Start without saved parameters.
        host=os.environ["POSTGRES_HOST"],  # Use the configured host.
        port=os.environ["POSTGRES_PORT"],  # Use the configured port.
        dbname=os.environ.get("AGENT_DATA_DB", os.environ["POSTGRES_DB"]),  # Keep Experiment storage separate.
        user=os.environ["POSTGRES_USER"],  # Use the trusted backend login.
        password=os.environ["POSTGRES_PASSWORD"],  # Keep the credential out of responses.
        sslmode=os.environ.get("PGSSLMODE", "require"),  # Preserve deployment transport settings for vector stores.
        options="-c search_path=agent_data,extensions,public",  # Select the existing schema.
    )  # Return connection information.


@lru_cache(maxsize=1)  # Reuse this search feature's pool across chat turns.
def get_search_store() -> PostgresStore:  # Open the indexed store lazily.
    stack: ExitStack = ExitStack()  # Own its pool until feature shutdown.
    index: dict[str, Any] = {  # Preserve exact cosine search.
        "dims": EMBEDDING_DIMS,  # Match existing vectors.
        "embed": create_embeddings(),  # Embed documents and search queries.
        "fields": ["content.content"],  # Preserve the existing memory field.
        "distance_type": "cosine",  # Keep existing score semantics.
        "ann_index_config": {"kind": "flat"},  # Search exactly.
    }  # Complete index configuration.
    try:  # Release a partially opened pool on failure.
        store: PostgresStore = stack.enter_context(  # Open a managed connection pool.
            PostgresStore.from_conn_string(  # Use LangGraph's PostgreSQL store.
                _store_conninfo(),  # Select the existing schema.
                pipeline=False,  # Use ordinary transactions.
                pool_config={"min_size": 1, "max_size": 8, "check": ConnectionPool.check_connection},  # Replace stale sessions.
                index=index,  # Enable vector search.
                ttl=None,  # Keep records until explicitly removed.
            )  # Finish store construction.
        )  # Retain the managed store.
        store.setup()  # Verify and apply LangGraph store migrations.
        with psycopg.connect(_store_conninfo(), autocommit=True) as connection:  # Inspect the active vector column.
            with connection.cursor() as cursor:  # Read its declared dimensions.
                cursor.execute("SELECT format_type(atttypid, atttypmod) FROM pg_attribute WHERE attrelid = 'agent_data.store_vectors'::regclass AND attname = 'embedding'")  # Detect incompatible vectors.
                vector_type: str = cursor.fetchone()[0]  # Read the existing column type.
        if vector_type != f"vector({EMBEDDING_DIMS})":  # Fail before querying another vector space.
            raise RuntimeError(f"agent_data.store_vectors uses {vector_type}; expected vector({EMBEDDING_DIMS}). Rebuild stored vectors before starting the app.")  # Explain the mismatch.
    except Exception:  # Avoid leaking a failed pool.
        stack.close()  # Release opened resources.
        raise  # Preserve the setup error.
    _open_stacks.append(stack)  # Keep the pool alive.
    return store  # Return this feature's store.


def close_search_store() -> None:  # Close this toolkit's own pool.
    get_search_store.cache_clear()  # Remove any cached closed store.
    while _open_stacks:  # Close each opened context.
        _open_stacks.pop().close()  # Release pooled connections.


atexit.register(close_search_store)  # Release this feature on process exit.


def _document_catalog_namespace(scope: str, account_id: int | None) -> tuple[str, ...]:  # Find catalog metadata by trusted scope.
    return ("uploaded_document_catalog", scope) if scope == "public" else ("uploaded_document_catalog", "seller", str(account_id))  # Preserve existing namespaces.


def _scored_document_matches(store: PostgresStore, namespace: tuple[str, ...], query: str) -> list[SearchItem]:  # Read every qualifying chunk.
    requested: int = 32  # Start with a small exact-search request.
    while True:  # Expand until every relevant match was examined.
        items: list[SearchItem] = store.search(namespace, query=query, filter=None, limit=requested, offset=0)  # Search a trusted prefix.
        if len(items) < requested or (items and items[-1].score is not None and items[-1].score < SEARCH_SCORE_CUTOFF):  # Stop past the cutoff.
            return [item for item in items if item.score is not None and item.score >= SEARCH_SCORE_CUTOFF]  # Keep every qualifying item.
        requested *= 2  # Avoid an application result cap.


def search_documents(*, query: str, account_id: int, role: str) -> list[SearchItem]:  # Search public and own private documents.
    if role not in {"customer", "seller"} or account_id <= 0:  # Require authenticated context.
        raise PermissionError("A valid account is required for document search.")  # Fail closed.
    scopes: list[tuple[str, int | None]] = [("public", None)]  # Share public documents with both roles.
    if role == "seller":  # Add only this seller's private corpus.
        scopes.append(("seller", account_id))  # Never accept a model-supplied account.
    matches: list[SearchItem] = []  # Merge cited passages from permitted scopes.
    store: PostgresStore = get_search_store()  # Use this toolkit's pool.
    for scope, owner in scopes:  # Search each permitted corpus.
        prefix: tuple[str, ...] = ("uploaded_document", scope) if scope == "public" else ("uploaded_document", "seller", str(owner))  # Construct a trusted prefix.
        for item in _scored_document_matches(store, prefix, query):  # Consider each matching chunk.
            catalog = store.get(_document_catalog_namespace(scope, owner), item.value["document_id"])  # Verify active catalog state.
            if catalog is not None and catalog.value.get("status") == "active":  # Hide incomplete or deleted files.
                matches.append(item)  # Retain this cited passage.
    return sorted(matches, key=lambda item: item.score or 0.0, reverse=True)  # Preserve score order.

# Add rules/narrow down the search internet tool
class SearchInternetTool(BaseTool):  # Search public pages and fetch their actual text.
    name: str = "search_internet"  # Preserve the tool name used by both graphs.
    description: str = "Search public webpages for information that may be current or unavailable in the application. Provide a focused search query. Returns titles, URLs, and extracted text from up to three accessible pages. Absolutely do not use this tool to search topics not related to e-commerce matter"
    def _run(self, query: str) -> str:  # Accept one model-provided search query.
        client: Any = DDGS(timeout=10)  # Bound each search or extraction request.
        try:  # Keep search failure distinct from an empty result set.
            results: list[dict[str, Any]] = client.text(query, max_results=5)  # Search up to five candidate pages.
        except DDGSException:  # Report a search service failure without inventing results.
            return "Internet search is unavailable right now."  # Give the agent an honest failure result.
        if not results:  # Handle a successful search with no candidates.
            return "No web search results found."  # Avoid implying that pages were read.
        pages: list[str] = []  # Collect pages whose content was actually fetched.
        for result in results:  # Try candidates in search order.
            url: str = str(result.get("href") or "")  # Read the webpage URL from DDGS.
            if urlsplit(url).scheme not in {"http", "https"}:  # Skip unsupported or malformed links.
                continue  # Only fetch ordinary webpages.
            try:  # A single blocked page must not discard other results.
                extracted: dict[str, str | bytes] = client.extract(url, fmt="text_plain")  # Fetch readable page content.
            except DDGSException:  # Continue to the next candidate after a fetch failure.
                continue  # Never substitute a search snippet for missing page text.
            content: str | bytes | None = extracted.get("content")  # Read the extracted body.
            if not isinstance(content, str) or not content.strip():  # Ignore empty or nontext responses.
                continue  # Search the next candidate for actual text.
            title: str = str(result.get("title") or "Untitled page")  # Label the source for citation.
            pages.append(f"Title: {title}\nURL: {url}\nContent:\n{content.strip()[:4000]}")  # Cap page text at 4,000 characters.
            if len(pages) == 3:  # Stop after three successful page extractions.
                break  # Keep the tool response bounded.
        if not pages:  # Distinguish inaccessible pages from an empty search.
            return "Search results were found, but no webpage content could be retrieved."  # Do not present snippets as content.
        return "\n\n".join(pages)  # Keep each fetched page and URL together.


class SearchDatabaseTool(BaseTool):  # Define the generic read-only database tool.
    name: str = "search_database"  # Register the renamed tool.
    search_database_tool_security_enabled: bool  # Bind database-native security when the graph is built.
    description: str = (  # Explain available functionality to the model.
        "You should inspect database schemas first and then execute read-only PostgreSQL query. "
        "Supports SELECT, JOIN, filtering, aggregation, and subqueries. "
        "Available rows and schemas depend on this chat's database access mode. "
        "Current tables include \"order\", complaint, complaint_refund, store, and item. "
        "Do not use SQL aliases unless necessary."
    )  # Finish the tool description.

    def _run(self, query: str, runtime: ToolRuntime[MyAgentContext]) -> dict[str, Any]:  # Execute the model-generated query.
        if not self.search_database_tool_security_enabled:  # Use the backend login only for the graph bound to nonsecure mode.
            return self._run_backend_query(query)  # Return every row from the read-only transaction.

        user_id: int = int(trusted_context(runtime.context)["user_id"])  # Read authenticated identity.
        role: str = trusted_context(runtime.context)["role"]  # Read authenticated application role.

        if role == "customer":  # Select customer reader credentials.
            db_user: str = os.environ["POSTGRES_CUSTOMER_READER_USER"]  # Customer database login.
            db_password: str = os.environ["POSTGRES_CUSTOMER_READER_PASSWORD"]  # Customer reader secret.
        elif role == "seller":  # Select seller reader credentials.
            db_user = os.environ["POSTGRES_SELLER_READER_USER"]  # Seller database login.
            db_password = os.environ["POSTGRES_SELLER_READER_PASSWORD"]  # Seller reader secret.
        else:  # Reject unexpected application roles.
            raise PermissionError("Unsupported role.")  # Deny the query.

        expires_at: int = int(time.time()) + 60  # Expire the identity claim after 60 seconds.
        db_role: str = db_user.partition(".")[0]  # Remove the Supabase pooler project suffix from the PostgreSQL role.
        payload: str = f"{user_id}:{expires_at}:{db_role}"  # Bind identity to the database session role.
        signature: str = hmac.new(  # Sign the identity claim.
            os.environ["APP_RLS_SIGNING_KEY"].encode(),  # Use a private backend key.
            payload.encode(),  # Encode the signed message.
            hashlib.sha256,  # Use SHA-256.
        ).hexdigest()  # Generate a hexadecimal signature.

        with get_reader_connection(db_user, db_password) as conn:  # Borrow the matching reader session.
            conn.read_only = True  # Make new transactions read-only.

            with conn.cursor() as cur:  # Create a cursor.
                cur.execute(  # Set transaction-local verified identity inputs.
                    "SELECT set_config('app.account_id', %s, true), set_config('app.expires_at', %s, true), set_config('app.signature', %s, true)",  # Set three local claims.
                    (str(user_id), str(expires_at), signature),  # Bind trusted values.
                    prepare=True,  # Use PostgreSQL prepared execution.
                )  # Complete context initialization.

                cur.execute("SET LOCAL statement_timeout = '3000ms'")  # Restrict execution to three seconds.
                cur.execute("SET LOCAL lock_timeout = '500ms'")  # Limit lock waiting.

                try:  # Let the model correct a malformed read query.
                    cur.execute(query, prepare=True)  # ty: ignore[no-matching-overload] -- The query is intentionally model-provided SQL.
                except psycopg.ProgrammingError as error:  # Catch query syntax, column, and permission errors.
                    conn.rollback()  # Reset the failed read-only transaction before returning the connection.
                    return {"error": error.diag.message_primary or str(error)}  # Give the model the database error to correct.

                if cur.description is None:  # Require a result-producing statement.
                    raise PermissionError("Query must return rows.")  # Reject non-result statements.

                rows: list[dict[str, Any]] = cur.fetchmany(101)  # Fetch up to 101 rows.

        return {  # Return a bounded result.
            "rows": rows[:100],  # Return at most 100 rows.
            "truncated": len(rows) > 100,  # Report result truncation.
        }  # Finish the tool response.

    def _run_backend_query(self, query: str) -> dict[str, Any]:  # Execute one read-only query with the configured backend login.
        conninfo: str = make_conninfo(  # Build a fresh connection without exposing its credentials.
            host=os.environ["POSTGRES_HOST"],  # Use the configured database host.
            port=os.environ["POSTGRES_PORT"],  # Use the configured database port.
            dbname=os.environ["POSTGRES_DB"],  # Use the configured database name.
            user=os.environ["POSTGRES_USER"],  # Use the backend login.
            password=os.environ["POSTGRES_PASSWORD"],  # Read its secret from the environment.
            sslmode=os.environ.get("PGSSLMODE", "prefer"),  # Keep the configured transport setting.
        )  # Finish the connection settings.
        with psycopg.connect(conninfo=conninfo, row_factory=dict_row, autocommit=False) as conn:  # ty: ignore[invalid-argument-type] -- dict_row sets dictionary rows on this fresh session.
            conn.read_only = True  # Set read-only mode before starting a query transaction.
            with conn.cursor() as cur:  # Open a cursor for the model's one statement.
                try:  # Return PostgreSQL query errors so the model can correct its SQL.
                    cur.execute(query, prepare=True)  # ty: ignore[no-matching-overload] -- The query is intentionally model-provided SQL.
                    if cur.description is None:  # Require a result set.
                        raise PermissionError("Query must return rows.")  # Reject session commands that return no rows.
                    rows: list[dict[str, Any]] = cast(list[dict[str, Any]], cur.fetchall())  # Return all dictionary rows without an application cap.
                except psycopg.Error as error:  # Include read-only transaction errors as well as SQL errors.
                    conn.rollback()  # End the failed transaction before closing the connection.
                    return {"error": error.diag.message_primary or type(error).__name__}  # Avoid disclosing connection details.
        return {"rows": rows, "truncated": False}  # Preserve the tool result shape.


class SearchLongtermMemoryTool(BaseTool):  # Search all three memory types for this account.
    name: str = "search_longterm_memory"  # Expose one stable tool name.
    description: str = "Search your own semantic, episodic, and procedural memories to help provide personalized answers. Give a focused search query."  # Guide Agent 1.

    def _run(self, query: str, runtime: ToolRuntime[MyAgentContext]) -> str:  # Accept only the model's query.
        account_id: int = int(trusted_context(runtime.context)["user_id"])  # Derive the account from trusted runtime.
        if account_id <= 0:  # Reject an invalid identity.
            raise PermissionError("An authenticated account is required.")  # Fail closed.
        if trusted_context(runtime.context).get("longterm_memory_middleware_enabled", True) is False:  # Keep synthetic Experiment IDs away from live memories.
            return "Memory search is unavailable during Experiment runs."  # Report fixture mode honestly.
        namespace: tuple[str, str] = ("agent_memory_search", str(account_id))  # Search individual entries in this account's derived index.
        store = get_search_store()  # Reuse this toolkit's store for both checks.
        search_tool = create_search_memory_tool(  # Use the LangMem search tool under this account prefix.
            namespace=namespace,  # Include only this account's derived entries.
            instructions="Read only memories for the authenticated account.",  # Explain the scope.
            store=store,  # Use this toolkit's account-scoped store.
            response_format="content_and_artifact",  # Retain raw scores and namespaces.
            name="search_longterm_memory",  # Keep the public tool name consistent.
        )  # Finish the scoped LangMem tool.
        requested: int = 32  # Start with a small request, not a final result cap.
        while True:  # Expand until every qualifying memory was considered.
            search_function = search_tool.func  # Access the scoped LangMem implementation.
            if search_function is None:  # Guard against an incompatible library version.
                raise RuntimeError("LangMem search function is unavailable.")  # Fail visibly.
            _, artifacts = search_function(query=query, limit=requested, offset=0, filter=None)  # Get scored items without model-supplied filters.
            items: list[SearchItem] = list(artifacts)  # Type the returned memory items.
            if len(items) < requested or (items and items[-1].score is not None and items[-1].score < SEARCH_SCORE_CUTOFF):  # Stop beyond the shared cutoff.
                break  # All qualifying results have been examined.
            requested *= 2  # Grow without a top-k limit.
        matches: list[SearchItem] = [item for item in items if item.score is not None and item.score >= SEARCH_SCORE_CUTOFF]  # Apply the shared cutoff.
        if not matches:  # Distinguish a weak match from an empty account.
            existing: list[SearchItem] = store.search(namespace, query=None, filter=None, limit=1, offset=0)  # Check the account's derived index.
            if not existing:  # An index rebuild may still be pending.
                for category in ("semantic", "episodic", "procedural"):  # Inspect the canonical source of truth.
                    bucket: Any = store.get(("agent_memory", str(account_id)), category)  # Read one fixed account record.
                    saved: Any = bucket.value.get("content", {}) if bucket is not None else {}  # Read its structured content.
                    if isinstance(saved, dict) and saved.get("entries"):  # Detect saved memories without vectors.
                        existing = [bucket]  # Avoid falsely claiming that memory is empty.
                        break  # No further category lookup is needed.
            if existing:  # A failed match does not prove the store is empty.
                return "No memories matched this query at the current score cutoff. This account has saved memories; try a different query."  # Prevent a false empty-store claim.
            return "No saved memories exist for this account."  # Report an actually empty account.
        lines: list[str] = []  # Format only still-current canonical memories.
        buckets: dict[str, Any] = {}  # Cache the three fixed records during this search.
        for item in matches:  # Preserve score order.
            category: str = str(item.value.get("category", ""))  # Read the index's category pointer.
            entry_key: str = str(item.value.get("entry_key", ""))  # Read the inner dictionary key.
            content: Any = item.value.get("content", {})  # Read the indexed text.
            text: str = str(content.get("content", "")) if isinstance(content, dict) else ""  # Require the expected shape.
            if category not in {"semantic", "episodic", "procedural"} or not entry_key or not text:  # Reject malformed index rows.
                continue  # Never show a derived row without a canonical source.
            if category not in buckets:  # Read each canonical bucket once.
                buckets[category] = store.get(("agent_memory", str(account_id)), category)  # Verify against the trusted account.
            bucket: Any = buckets[category]  # Inspect the current source of truth.
            if bucket is None or bucket.value.get("kind") != "MemoryBucket":  # Reject a deleted or changed bucket.
                continue  # Hide a stale hit.
            saved: Any = bucket.value.get("content", {})  # Read structured bucket content.
            entries: Any = saved.get("entries", {}) if isinstance(saved, dict) else {}  # Find its dynamic inner dictionary.
            if not isinstance(entries, dict) or entries.get(entry_key) != text:  # Check the current exact text.
                continue  # Hide an obsolete index entry.
            lines.append(f"Type: {category}\nKey: {entry_key}\nMemory: {text}")  # Return a current account memory.
        if not lines:  # Distinguish stale vectors from genuine matches.
            return "No memories matched this query at the current score cutoff. This account may have saved memories; try a different query."  # Avoid a false empty-store claim.
        return "\n\n".join(lines)  # Return every qualifying current entry.


class SearchUploadedDocumentTool(BaseTool):  # Retrieve cited passages for this account.
    name: str = "search_uploaded_document"  # Expose the requested tool name.
    description: str = "Search shared and seller-public uploaded documents. A signed-in seller can also search their own private documents. Use this for document passages such as a return policy. Provide a focused natural-language query. Returns passages with filename, seller attribution when applicable, and PDF page when available."  # Explain scope and citations.

    def _run(self, query: str, runtime: ToolRuntime[MyAgentContext]) -> str:  # Accept only a query from the model.
        account_id: int = int(trusted_context(runtime.context)["user_id"])  # Use trusted authentication context.
        role: str = str(trusted_context(runtime.context)["role"])  # Check the caller's database-backed role.
        matches: list[SearchItem] = search_documents(query=query, account_id=account_id, role=role)  # Search public and own private chunks.
        if not matches:  # Distinguish a valid empty search.
            return "No relevant uploaded document passages found."  # Report no qualifying results.
        passages: list[str] = []  # Format cited passages.
        for item in matches:  # Return every above-threshold match.
            page: object = item.value.get("page")  # Read optional PDF page.
            owner: object = item.value.get("owner_account_id") if item.namespace[1] == "public" else None  # Identify the source of seller-created public passages.
            citation: str = f"Source: {item.value['filename']}" + (f" (seller {owner})" if owner is not None else "") + (f", page {page}" if page is not None else "")  # Cite source and page.
            passages.append(f"{citation}\n{item.value['text']}")  # Attach the passage text.
        return "\n\n".join(passages)  # Keep passages distinct.
