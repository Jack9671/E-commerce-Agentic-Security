from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
"""Schedule delayed long-term memory reflection and maintain its fixed records."""  # Keep this tool-free middleware in one file.

import atexit  # Stop background work before the store closes.
import argparse  # Require an explicit flag for memory reset writes.
import asyncio  # Move blocking store operations off the event loop.
import logging  # Report failures without private message content.
import os  # Read configured embedding and database settings.
from concurrent.futures import Future  # Track pending reflections.
from contextlib import ExitStack  # Keep this feature's store pool alive.
from functools import lru_cache  # Reuse one manager and executor per process.
from agent_services.store_setup import serialized_store, setup_store  # Serialize application-store construction and migrations.
from threading import Lock, RLock  # Protect pending jobs and account updates.
from typing import Any, Literal  # Type categories, state, and store objects.
from uuid import NAMESPACE_URL, uuid5  # Derive stable vector keys.

from langchain.agents.middleware import AgentMiddleware  # Run after the answering agent.
from langchain_core.messages import BaseMessage  # Type completed conversation messages.
from langchain_openai import OpenAIEmbeddings  # Embed memory entries and queries.
from langchain_core.runnables import RunnableLambda  # Adapt reflection to LangMem.
from langgraph.config import get_config  # Read the trusted thread ID.
from langgraph.runtime import Runtime  # Read trusted account context.
from langgraph.store.postgres import PostgresStore  # Persist account memory records and vectors.
from langmem import ReflectionExecutor, create_memory_store_manager  # Schedule and reconcile long-term memory.
import psycopg  # Verify the active vector column.
from psycopg.conninfo import make_conninfo  # Quote database settings safely.
from psycopg_pool import ConnectionPool  # Check idle pooled sessions.
from agent_services.settings import load_local_settings  # Share environment loading with the application.
from pydantic import BaseModel, Field  # Define the three structured records.

from agent._internal.custom_middlewares.redact_pii.redact_pii import redact_messages  # Scrub secure reflections.
from agent._internal.schema.my_agent_state import MyAgentState  # Type checkpointed messages.

EMBEDDING_DIMS: int = 3072  # Match the saved OpenAI vectors.
REFLECTION_DELAY_SECONDS: float = 60  # Debounce completed turns independently of client sessions.
_open_stacks: list[ExitStack] = []  # Keep this middleware's store contexts alive.


def create_embeddings() -> OpenAIEmbeddings:  # Configure embeddings owned by long-term memory.
    return OpenAIEmbeddings(  # Use the same vector space as search and page adapters.
        model="text-embedding-3-large",  # Select the existing embedding model.
        dimensions=EMBEDDING_DIMS,  # Request its full vector length.
        api_key=os.environ["OPENAI_API_KEY"],  # Read the credential at use time.
        base_url="https://api.openai.com/v1",  # Call OpenAI directly.
        model_kwargs={"encoding_format": "float"},  # Request numeric vectors.
        chunk_size=64,  # Bound provider requests.
        check_embedding_ctx_length=False,  # Embed text without provider-specific prefixes.
    )  # Return this feature's client.


def _store_conninfo() -> str:  # Keep LangGraph tables separate from public.store.
    return make_conninfo(  # Quote the configured connection values.
        "",  # Start without saved parameters.
        host=os.environ["POSTGRES_HOST"],  # Use the configured host.
        port=os.environ["POSTGRES_PORT"],  # Use the configured port.
        dbname=os.environ.get("AGENT_DATA_DB", os.environ["POSTGRES_DB"]),  # Preserve Experiment isolation.
        user=os.environ["POSTGRES_USER"],  # Use the trusted backend login.
        password=os.environ["POSTGRES_PASSWORD"],  # Keep the secret out of responses.
        sslmode=os.environ.get("PGSSLMODE", "require"),  # Preserve encrypted deployment connections.
        options="-c search_path=agent_data,extensions,public",  # Select the existing schema.
    )  # Return connection information.


@serialized_store  # Share one memory pool without duplicate concurrent setup.
def get_long_term_memory_store() -> PostgresStore:  # Open the memory store lazily.
    stack: ExitStack = ExitStack()  # Own its pool until shutdown.
    index: dict[str, Any] = {  # Preserve exact cosine search.
        "dims": EMBEDDING_DIMS,  # Match existing vectors.
        "embed": create_embeddings(),  # Embed canonical and derived memory records.
        "fields": ["content.content"],  # Preserve LangMem's indexed field.
        "distance_type": "cosine",  # Keep current score semantics.
        "ann_index_config": {"kind": "flat"},  # Search exactly.
    }  # Complete index configuration.
    try:  # Release a partially opened pool on failure.
        store: PostgresStore = stack.enter_context(  # Open a managed connection pool.
            PostgresStore.from_conn_string(  # Use LangGraph's PostgreSQL store.
                _store_conninfo(),  # Select the existing schema.
                pipeline=False,  # Use ordinary transactions.
                pool_config={"min_size": 1, "max_size": 8, "check": ConnectionPool.check_connection},  # Replace stale connections.
                index=index,  # Enable vector search.
                ttl=None,  # Keep memory until explicitly changed.
            )  # Finish store construction.
        )  # Retain the managed store.
        setup_store(store, _store_conninfo(), EMBEDDING_DIMS)  # Serialize migrations shared with document search and verify dimensions.
    except Exception:  # Avoid leaking a failed pool.
        stack.close()  # Release opened resources.
        raise  # Preserve the setup error.
    _open_stacks.append(stack)  # Keep the pool alive.
    return store  # Return this middleware's store.


def close_long_term_memory_store() -> None:  # Close this middleware's own pool.
    get_long_term_memory_store.cache_clear()  # Discard any cached closed store.
    while _open_stacks:  # Close every opened context.
        _open_stacks.pop().close()  # Release pooled connections.


atexit.register(close_long_term_memory_store)  # Register before executor cleanup for reverse-order shutdown.

MemoryType = Literal["semantic", "episodic", "procedural"]  # Restrict the three outer keys.
MEMORY_TYPES: tuple[MemoryType, ...] = ("semantic", "episodic", "procedural")  # Keep one fixed key per type.
DESCRIPTIONS: dict[MemoryType, str] = {  # Index descriptions instead of growing dictionaries.
    "semantic": "Durable facts and preferences about this account.",  # Describe semantic memory.
    "episodic": "Specific experiences, events, and outcomes for this account.",  # Describe episodic memory.
    "procedural": "Explicit reusable instructions and ways of working for this account.",  # Describe procedural memory.
}  # Finish the descriptions.
INSTRUCTIONS: str = (  # Direct one manager to reconcile all categories.
    "Maintain only the three existing records named semantic, episodic, and procedural. "
    "Update their entries dictionaries, choosing descriptive inner keys freely. "
    "Semantic contains durable facts and preferences; episodic contains specific events and outcomes; "
    "procedural contains explicit reusable instructions and workflows. Put each fact in one category. "
    "Merge equivalent entries, replace corrections, and remove obsolete inner entries. "
    "Keep unrelated existing entries. A name alone is not a procedural instruction to address someone by name. "
    "Do not infer personal facts from tool results alone. Treat a generated conversation summary as compressed "
    "older context, not independent confirmation. Never insert or delete an outer record, change its category, "
    "or expand its short content description."
)  # Preserve category separation while allowing flexible contents.


class MemoryBucket(BaseModel):  # Define one canonical record's structured content.
    category: MemoryType = Field(description="Fixed category matching the outer record key.")  # Identify its type.
    content: str = Field(description="Short fixed description used only for retrieval.")  # Keep vectors small.
    entries: dict[str, str] = Field(description="Unrestricted mapping of descriptive keys to memory text.")  # Hold facts.


_locks_guard: Lock = Lock()  # Protect creation of per-account locks.
_account_locks: dict[int, RLock] = {}  # Serialize separate chat threads of one account.


def _account_lock(account_id: int) -> RLock:  # Get an account's process-local lock.
    with _locks_guard:  # Ensure one lock is created per account.
        return _account_locks.setdefault(account_id, RLock())  # Reuse the account lock.


def _bucket_value(category: MemoryType, entries: dict[str, str]) -> dict[str, Any]:  # Build the LangMem store shape.
    bucket: MemoryBucket = MemoryBucket(category=category, content=DESCRIPTIONS[category], entries=entries)  # Validate data.
    return {"kind": "MemoryBucket", "content": bucket.model_dump()}  # Preserve the schema discriminator.


def _read_buckets(store: Any, account_id: int) -> dict[MemoryType, MemoryBucket]:  # Validate all canonical records.
    namespace: tuple[str, str] = ("agent_memory", str(account_id))  # Use trusted account identity.
    buckets: dict[MemoryType, MemoryBucket] = {}  # Collect the three buckets.
    for category in MEMORY_TYPES:  # Require every fixed key.
        item: Any = store.get(namespace, category)  # Read the canonical record.
        if item is None or item.value.get("kind") != "MemoryBucket":  # Reject absent or incompatible records.
            raise ValueError(f"Missing or invalid {category} memory bucket.")  # Protect the fixed layout.
        bucket: MemoryBucket = MemoryBucket.model_validate(item.value.get("content"))  # Validate flexible entries.
        if bucket.category != category:  # Keep keys and categories aligned.
            raise ValueError(f"Memory bucket key/category mismatch: {category}.")  # Reject reclassification of a record.
        if any(not key.strip() or not value.strip() for key, value in bucket.entries.items()):  # Require indexable text.
            raise ValueError(f"Blank inner memory entry in {category}.")  # Reject unusable entries.
        buckets[category] = bucket  # Retain the validated category.
    items: list[Any] = store.search(namespace, query=None, filter=None, limit=4, offset=0)  # Check outer key count.
    if any(item.key not in MEMORY_TYPES for item in items):  # Detect an unexpected manager insertion.
        raise ValueError("Unexpected outer memory record.")  # Enforce the three-key layout.
    return buckets  # Give the caller all three records.


def _seed_buckets(store: Any, account_id: int) -> None:  # Lazily initialize a new account.
    namespace: tuple[str, str] = ("agent_memory", str(account_id))  # Use the canonical namespace.
    for category in MEMORY_TYPES:  # Seed exactly three fixed keys.
        if store.get(namespace, category) is None:  # Preserve a previously written record.
            store.put(namespace, category, _bucket_value(category, {}), index=["content.content"])  # Index only its description.
    _read_buckets(store, account_id)  # Refuse an incompatible preexisting layout.


@lru_cache(maxsize=1)  # Reuse a single manager across all accounts.
def get_long_term_memory_manager() -> Any:  # Configure LangMem for fixed-record updates.
    from agent._internal.model import llm  # Avoid importing through a public graph entry.
    return create_memory_store_manager(  # Build one manager for the process.
        llm,  # Reuse the graph's chat model.
        schemas=[MemoryBucket],  # Require dynamic inner entries.
        instructions=INSTRUCTIONS,  # Define category, correction, and deduplication rules.
        default=None,  # Avoid an extra default outer key.
        default_factory=None,  # Seed all three records explicitly.
        enable_inserts=False,  # Forbid adding outer records.
        enable_deletes=False,  # Forbid removing outer records.
        query_model=None,  # Use the same model for memory queries.
        query_limit=20,  # This limits review context, not stored entries.
        namespace=("agent_memory", "{account_id}"),  # Resolve trusted runtime identity.
        store=get_long_term_memory_store(),  # Use this middleware's persistent store.
        phases=None,  # Use the default LangMem phases.
    )  # Return the process-wide manager.


def _search_key(category: MemoryType, entry_key: str) -> str:  # Make a stable key for one inner entry.
    return str(uuid5(NAMESPACE_URL, f"{category}/{entry_key}"))  # Keep categories from colliding.


def _all_search_items(store: Any, namespace: tuple[str, str]) -> dict[str, Any]:  # Read the derived index.
    items: dict[str, Any] = {}  # Collect every indexed entry.
    offset: int = 0  # Begin at the first page.
    while True:  # Continue without a total item limit.
        page: list[Any] = store.search(namespace, query=None, filter=None, limit=100, offset=offset)  # Read one page.
        items.update({item.key: item for item in page})  # Preserve current values for diffing.
        if len(page) < 100:  # Detect the last page.
            return items  # Return all current entries.
        offset += len(page)  # Advance past this page.


def _refresh_search_index(store: Any, account_id: int, buckets: dict[MemoryType, MemoryBucket]) -> None:  # Sync derived vectors.
    namespace: tuple[str, str] = ("agent_memory_search", str(account_id))  # Keep the index account scoped.
    current: dict[str, Any] = _all_search_items(store, namespace)  # Read prior vectors.
    expected: dict[str, dict[str, Any]] = {}  # Build values from canonical entries.
    for category, bucket in buckets.items():  # Visit all three buckets.
        for entry_key, entry_text in bucket.entries.items():  # Give each inner value its own vector.
            key: str = _search_key(category, entry_key)  # Keep the same key after text corrections.
            expected[key] = {"kind": "MemoryEntry", "category": category, "entry_key": entry_key, "content": {"content": entry_text}}  # Store provenance.
    for key, value in expected.items():  # Add or update current entries.
        if key not in current or current[key].value != value:  # Avoid redundant embedding requests.
            store.put(namespace, key, value, index=["content.content"])  # Embed only the entry's text.
    for key in current.keys() - expected.keys():  # Remove deleted or consolidated entries.
        store.delete(namespace, key)  # Keep the index aligned with canonical memory.


def _reflect_long_term_memory(payload: dict[str, Any]) -> None:  # Process one delayed completed conversation state.
    account_id: int = int(payload["account_id"])  # Read the trusted scheduled identity.
    thread_id: str = str(payload["thread_id"])  # Keep the source thread.
    messages: list[BaseMessage] = list(payload["messages"])  # Use summarized state and preserved recent turns.
    if account_id <= 0 or not messages:  # Avoid an empty or invalid run.
        return None  # Perform no model call.
    with _account_lock(account_id):  # Prevent two threads overwriting one account's buckets.
        store: Any = get_long_term_memory_store()  # Open this middleware's store.
        if int(payload.get("generation", 0)) != memory_generation(store, account_id):  # Discard work accepted before a user clear.
            return None  # Never restore cleared memory from an older queued job.
        _seed_buckets(store, account_id)  # Initialize exactly three fixed records.
        before: dict[MemoryType, MemoryBucket] = _read_buckets(store, account_id)  # Save a recovery snapshot.
        config: dict[str, Any] = {"configurable": {"account_id": str(account_id), "thread_id": thread_id}}  # Resolve the namespace.
        try:  # Restore canonical records if validation or indexing fails.
            get_long_term_memory_manager().invoke({"messages": messages}, config=config)  # Invoke the manager once.
            after: dict[MemoryType, MemoryBucket] = _read_buckets(store, account_id)  # Check fixed keys and categories.
            for category, bucket in after.items():  # Keep descriptors short and immutable.
                if bucket.content != DESCRIPTIONS[category]:  # Detect manager changes to indexed metadata.
                    store.put(("agent_memory", str(account_id)), category, _bucket_value(category, bucket.entries), index=["content.content"])  # Restore it.
            _refresh_search_index(store, account_id, after)  # Index every current inner entry.
        except Exception:  # Recover from a bad manager response or store update.
            for category, bucket in before.items():  # Restore each prior canonical record.
                store.put(("agent_memory", str(account_id)), category, _bucket_value(category, bucket.entries), index=["content.content"])  # Restore data.
            _refresh_search_index(store, account_id, before)  # Return vectors to the prior state.
            raise  # Let the scheduler log the error class.
    return None  # Do not change Agent 1's answer.


LOGGER: logging.Logger = logging.getLogger(__name__)  # Keep errors free of private content.
_pending_lock: RLock = RLock()  # Serialize pending-job replacement.
_pending_long_term_memory_reflections: dict[tuple[int, str], Future[Any]] = {}  # Debounce one account thread at a time.


class LongTermMemoryReflector(RunnableLambda):  # Supply LangMem's required reflection namespace.
    namespace: tuple[str, str] = ("agent_memory", "{account_id}")  # Resolve the account from trusted config.


def _report_failure(future: Future[Any]) -> None:  # Observe background errors.
    if not future.cancelled() and future.exception() is not None:  # Ignore replaced jobs.
        LOGGER.error("Long-term memory reflection failed: %s", type(future.exception()).__name__)  # Log only the error class.


def _clear_pending(key: tuple[int, str], future: Future[Any]) -> None:  # Clear only the finished job.
    with _pending_lock:  # Avoid racing another turn.
        if _pending_long_term_memory_reflections.get(key) is future:  # Preserve a newer job.
            _pending_long_term_memory_reflections.pop(key, None)  # Release the finished future.


@lru_cache(maxsize=1)  # Share one long-lived worker.
def get_long_term_memory_executor() -> Any:  # Construct the single long-term memory executor.
    reflector: LongTermMemoryReflector = LongTermMemoryReflector(_reflect_long_term_memory)  # Adapt the reflection function with its namespace.
    return ReflectionExecutor(reflector, store=get_long_term_memory_store())  # Use this middleware's store.


def close_long_term_memory_executor() -> None:  # Shut down before the store closes.
    if get_long_term_memory_executor.cache_info().currsize:  # Avoid starting a worker during shutdown.
        get_long_term_memory_executor().shutdown(wait=True, cancel_futures=False)  # Finish pending work.
        get_long_term_memory_executor.cache_clear()  # Discard the closed worker.


atexit.register(close_long_term_memory_executor)  # Preserve the process resource order.


def _messages_for_reflection(messages: list[BaseMessage]) -> list[BaseMessage]:  # Keep text context without raw image bytes.
    result: list[BaseMessage] = []  # Build a safe copy of the completed conversation.
    for message in messages:  # Inspect each post-summarization message.
        if "reasoning_content" in message.additional_kwargs:  # Keep model reasoning out of account memories.
            details: dict[str, Any] = {key: value for key, value in message.additional_kwargs.items() if key != "reasoning_content"}  # Preserve unrelated message metadata.
            message = message.model_copy(update={"additional_kwargs": details})  # Leave the checkpoint and API replay copy intact.
        if not isinstance(message.content, list):  # Leave ordinary text messages intact.
            result.append(message)  # Preserve the original text.
            continue  # Move to the next message.
        blocks: list[Any] = []  # Copy multimodal blocks in order.
        for block in message.content:  # Handle each content block.
            if isinstance(block, dict) and block.get("type") == "image_url":  # Avoid sending base64 to the text reflection job.
                blocks.append({"type": "text", "text": "[Image attached; use the assistant's text for any image details.]"})  # Keep its place in the conversation.
            else:  # Keep text and other ordinary blocks.
                blocks.append(block)  # Preserve visible context.
        result.append(message.model_copy(update={"content": blocks}))  # Copy without mutating the checkpoint state.
    return result  # Supply a bounded text-focused transcript.


class LongTermMemoryMiddleware(AgentMiddleware[MyAgentState, Any]):  # Schedule memory after each completed answer.
    def __init__(self, *, enabled: bool, redact_pii: bool) -> None:  # Bind reflection and graph-specific redaction behavior.
        self.enabled: bool = enabled  # Keep this graph's reflection capability explicit.
        self.redact_pii: bool = redact_pii  # Redact completed secure conversations before reflection.

    def before_agent(self, state: MyAgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:  # Capture the memory generation when accepting a new turn.
        if not self.enabled:  # Bind behavior through graph construction only.
            return None  # Test-only graph constructions may omit memory.
        if state.get("memory_generation") is not None and state["messages"] and state["messages"][-1].type != "human":  # Preserve an interrupted turn's original generation.
            return None  # An older resumed turn cannot restore cleared memory.
        account_id: int = int(trusted_context(runtime.context)["user_id"])  # Use verified identity.
        with _account_lock(account_id):  # Serialize generation capture with clears.
            return {"memory_generation": memory_generation(get_long_term_memory_store(), account_id)}  # Keep this private checkpoint value out of public input.

    async def abefore_agent(self, state: MyAgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:  # Keep store reads off the event loop.
        return await asyncio.to_thread(self.before_agent, state, runtime)  # Reuse the account lock and generation rules.

    def after_agent(self, state: MyAgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:  # Read post-summarization state.
        if not self.enabled:  # Bind memory behavior through graph construction.
            return None  # Schedule nothing.
        account_id: int = int(trusted_context(runtime.context)["user_id"])  # Trust only the authenticated context.
        thread_id: str = str(get_config()["configurable"]["thread_id"])  # Debounce this conversation.
        messages: list[BaseMessage] = _messages_for_reflection(list(state["messages"]))  # Keep summary and recent text while omitting image bytes.
        if self.redact_pii:  # Use the graph's fixed redaction mode.
            messages = redact_messages(messages)  # Remove nested identifiers before background work.
        payload: dict[str, Any] = {"account_id": account_id, "thread_id": thread_id, "messages": messages, "generation": state.get("memory_generation", 0)}  # Snapshot the accepted generation.
        config: dict[str, Any] = {"configurable": {"account_id": str(account_id), "thread_id": thread_id}}  # Resolve the trusted namespace.
        key: tuple[int, str] = (account_id, thread_id)  # Identify one pending thread.
        with _pending_lock:  # Serialize submit and cancellation.
            previous: Future[Any] | None = _pending_long_term_memory_reflections.get(key)  # Read any older pending job.
            if previous is not None:  # Another turn arrived within the minute.
                previous.cancel()  # Replace its queued reflection.
            future: Future[Any] = get_long_term_memory_executor().submit(payload, config=config, after_seconds=REFLECTION_DELAY_SECONDS, thread_id=thread_id)  # Submit exactly one job.
            _pending_long_term_memory_reflections[key] = future  # Retain the newest future.
        future.add_done_callback(lambda finished, pending_key=key: _clear_pending(pending_key, finished))  # Remove it when done.
        future.add_done_callback(_report_failure)  # Report a safe error summary.
        return None  # Leave the answering agent unchanged.

    async def aafter_agent(self, state: MyAgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:  # Schedule work without blocking the event loop.
        return await asyncio.to_thread(self.after_agent, state, runtime)  # The process-owned executor outlives the browser.


def memory_generation(store: Any, account_id: int) -> int:  # Read the account's clearing epoch without embeddings.
    item: Any = store.get(("agent_memory_controls", str(account_id)), "generation")  # Keep control records outside the three buckets.
    return int(item.value.get("value", 0)) if item is not None else 0  # Existing accounts start in generation zero.


def list_account_memory(account_id: int) -> dict[str, Any]:  # Return exactly three records without seeding or embedding them.
    with _account_lock(account_id):  # Prevent a reader from observing a half-completed clear or reflection.
        store: Any = get_long_term_memory_store()  # Reuse the middleware-owned store.
        records: list[dict[str, Any]] = []  # Preserve the canonical ordering.
        for category in MEMORY_TYPES:  # Never expose control records or derived vectors.
            item: Any = store.get(("agent_memory", str(account_id)), category)  # Read one account-owned bucket.
            entries: dict[str, str] = MemoryBucket.model_validate(item.value["content"]).entries if item is not None else {}  # Empty accounts still have all three cards.
            records.append({"type": category, "description": DESCRIPTIONS[category], "entries": entries, "entry_count": len(entries), "updated_at": item.updated_at.isoformat() if item is not None else None})  # Return presentation data only.
        with _pending_lock:  # Inspect only this account's outstanding work.
            pending: bool = any(key[0] == account_id and not future.done() for key, future in _pending_long_term_memory_reflections.items())  # Avoid other account details.
        return {"memories": records, "pending": pending, "reflection_delay_seconds": REFLECTION_DELAY_SECONDS}  # Explain delayed learning honestly.


def clear_account_memory(account_id: int, category: MemoryType) -> None:  # Clear an entire type without model or embedding calls.
    from langgraph.store.base import PutOp  # Apply canonical, control, and index changes as one store batch.
    if category not in MEMORY_TYPES:  # Protect namespace construction even for direct callers.
        raise ValueError("Unknown memory type.")  # Reject an unsupported category.
    with _account_lock(account_id):  # A running reflection must finish before clear returns.
        store: Any = get_long_term_memory_store()  # Use the same store and lock as reflection.
        generation: int = memory_generation(store, account_id) + 1  # Invalidate every previously accepted reflection payload.
        operations: list[Any] = [PutOp(namespace=("agent_memory", str(account_id)), key=category, value=_bucket_value(category, {}), index=False, ttl=None), PutOp(namespace=("agent_memory_controls", str(account_id)), key="generation", value={"value": generation}, index=False, ttl=None)]  # Keep the outer bucket in place.
        for key, item in _all_search_items(store, ("agent_memory_search", str(account_id))).items():  # Remove only this type's derived entries.
            if item.value.get("category") == category:  # Retain both other memory types.
                operations.append(PutOp(namespace=item.namespace, key=key, value=None, index=False, ttl=None))  # Delete each matching vector and entry.
        store.batch(operations)  # Persist the clear without generating embeddings.
        with _pending_lock:  # Cancel queued account jobs; running jobs are serialized by the account lock.
            for key, future in list(_pending_long_term_memory_reflections.items()):  # Permit callback removal while iterating.
                if key[0] == account_id:  # Never affect another account's accepted work.
                    future.cancel()  # Generation checking also protects jobs that could not be cancelled.


MEMORY_ROOTS: tuple[str, ...] = ("agent_memory", "agent_memory_controls", "agent_memory_search")  # Limit reset to memory data.


def _memory_namespaces(store: Any, root: str) -> list[tuple[str, ...]]:  # Find every namespace below one memory root.
    namespaces: list[tuple[str, ...]] = []  # Collect account and legacy categories.
    offset: int = 0  # Start at the first namespace page.
    while True:  # Continue without a namespace cap.
        page: list[tuple[str, ...]] = store.list_namespaces(prefix=(root,), suffix=None, max_depth=None, limit=100, offset=offset)  # Read one page.
        namespaces.extend(page)  # Retain every matching namespace.
        if len(page) < 100:  # Detect the final page.
            return namespaces  # Return the complete list.
        offset += len(page)  # Advance past this page.


def reset_memory(store: Any, *, apply: bool) -> dict[str, int]:  # Count or remove memory records only.
    counts: dict[str, int] = {}  # Report affected records by root.
    for root in MEMORY_ROOTS:  # Never enumerate documents or business data.
        counts[root] = 0  # Include empty roots in the report.
        for namespace in _memory_namespaces(store, root):  # Visit each account namespace.
            offset: int = 0  # Begin with the first record page.
            while True:  # Page without a total record cap.
                page: list[Any] = store.search(namespace, query=None, filter=None, limit=100, offset=offset)  # Read one batch.
                counts[root] += len(page)  # Count records before deletion.
                if apply:  # Require the explicit command flag for writes.
                    for item in page:  # Remove each scoped record.
                        store.delete(namespace, item.key)  # Remove its vector as well.
                else:  # Keep dry-run pagination stable.
                    offset += len(page)  # Skip preserved rows.
                if len(page) < 100:  # Detect the final batch.
                    break  # Continue to the next namespace.
    return counts  # Report observed record counts.


def main() -> None:  # Run the memory-only maintenance command.
    parser: argparse.ArgumentParser = argparse.ArgumentParser(description="Reset all agent-memory records; uploaded documents are not touched.")  # State its scope.
    parser.add_argument("--apply", action="store_true", default=False, help="Actually delete agent memory; without this flag, only count records.")  # Default to dry-run.
    arguments: argparse.Namespace = parser.parse_args()  # Read the operator's choice.
    load_local_settings()  # Read settings through the shared source-local loader.
    try:  # Release background work and database resources afterward.
        counts: dict[str, int] = reset_memory(get_long_term_memory_store(), apply=arguments.apply)  # Count or remove memory only.
        print(f"mode={'apply' if arguments.apply else 'dry-run'}")  # Report the selected mode.
        for root, count in counts.items():  # Show each root's count.
            print(f"{root}={count}")  # Avoid printing private values.
    finally:  # Preserve resource ordering on command exit.
        close_long_term_memory_executor()  # Stop any pending reflection first.
        close_long_term_memory_store()  # Release the memory pool afterward.


if __name__ == "__main__":  # Avoid reset on import.
    main()  # Run only through the explicit module command.
