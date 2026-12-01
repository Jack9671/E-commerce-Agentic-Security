"""Exercise memory clearing and seller ingestion without external providers."""  # Keep all fixtures synthetic and workspace owned.

from concurrent.futures import Future  # Simulate queued work accepted before a clear.
from functools import lru_cache  # Preserve feature shutdown interfaces.
from io import BytesIO  # Create a minimal synthetic PDF in memory.
from threading import Event  # Coordinate concurrent operations without external providers.
from concurrent.futures import ThreadPoolExecutor  # Observe serialized upload/delete and reflection/clear races.
from typing import Any  # Type store adapters and monkeypatch boundaries.
import pytest  # Parametrize meaningful input and ownership cases.
from langgraph.store.memory import InMemoryStore  # Avoid database and embedding services in these unit tests.
from pydantic import ValidationError  # Verify removed context fields are rejected.
from pypdf import PdfWriter  # Produce a valid PDF with no extractable text.
from agent_services.authentication import Account  # Reuse verified-identity contracts.
from agent_services import documents  # Exercise the packaged ingestion implementation.
from agent_services.errors import ServiceError  # Assert safe failure status and machine codes.
from agent._internal.schema.trusted_context import AgentRunOptions  # Keep policy switches out of public options.


def seller(identity: int = 201) -> Account:  # Return a synthetic seller identity without credentials.
    return Account(account_id=identity, name="Test seller", email=f"seller{identity}@example.com", role="seller", store_id=identity)  # Keep ownership explicit.


@pytest.mark.parametrize("flag", ["longterm_memory_middleware_enabled", "human_in_the_loop_middleware_enabled", "agent_action_budget_middleware_enabled"])  # Reject each retired runtime switch independently.
def test_removed_flags_are_rejected(flag: str) -> None:  # Keep graph construction authoritative.
    with pytest.raises(ValidationError):  # Fail before accepting a run.
        AgentRunOptions.model_validate({flag: False})  # Never restore an implicit opt-out path.


def test_private_presentation_channels_use_their_reducers() -> None:  # Verify actual schema metadata ordering rather than helpers in isolation.
    from langgraph.channels.binop import BinaryOperatorAggregate  # Inspect the compiled channel contract.
    from langgraph.graph import StateGraph, END  # Compile a minimal state graph without providers.
    from agent._internal.schema.my_agent_state import MyAgentState  # Use the actual private field annotations.
    def finish(state: MyAgentState) -> dict[str, Any]:  # Supply a minimal typed graph node.
        return {}  # No model or database work is needed.
    graph: Any = StateGraph(MyAgentState).add_node("finish", finish).set_entry_point("finish").add_edge("finish", END).compile()  # Build the real channel objects.
    assert isinstance(graph.channels["display_history"], BinaryOperatorAggregate)  # Retain history when model messages are compacted.
    assert isinstance(graph.channels["diagnostics"], BinaryOperatorAggregate)  # Merge parallel tool measurements without lost updates.


def test_memory_clear_keeps_three_types_and_invalidates_queued_work(monkeypatch: Any) -> None:  # Clear a type and its search index without provider calls.
    from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Use the actual canonical layout and clear operation.
    @lru_cache(maxsize=1)  # Match the production getter's lifecycle.
    def store() -> InMemoryStore:  # Supply a fixture-owned key-value store.
        return InMemoryStore()  # No embedding index is configured.
    monkeypatch.setattr(memory, "get_long_term_memory_store", store)  # Keep the production service logic.
    for category in memory.MEMORY_TYPES:  # Seed all three categories and one derived entry each.
        store().put(("agent_memory", "101"), category, memory._bucket_value(category, {"fact": category}), index=False)  # Save canonical fixture data.
        store().put(("agent_memory_search", "101"), category, {"category": category}, index=False)  # Save a corresponding derived entry.
    store().put(("agent_memory", "102"), "semantic", memory._bucket_value("semantic", {"other": "untouched"}), index=False)  # Seed another account for isolation.
    queued: Future[Any] = Future()  # Represent an older delayed reflection.
    monkeypatch.setattr(memory, "_pending_long_term_memory_reflections", {(101, "thread"): queued})  # Expose pending account work.
    assert memory.list_account_memory(101)["pending"]  # Report the queued job without a model call.
    memory.clear_account_memory(101, "semantic")  # Execute the real per-type clear.
    records: list[dict[str, Any]] = memory.list_account_memory(101)["memories"]  # Read only the three canonical categories.
    assert [record["type"] for record in records] == ["semantic", "episodic", "procedural"]  # Never expose control records as extra memory.
    assert records[0]["entries"] == {} and records[1]["entry_count"] == records[2]["entry_count"] == 1  # Preserve both other types.
    assert store().get(("agent_memory_search", "101"), "semantic") is None  # Delete the derived hit too.
    assert store().get(("agent_memory_search", "101"), "episodic") is not None  # Keep unrelated search entries.
    assert queued.cancelled() and memory.memory_generation(store(), 101) == 1  # Cancel and invalidate previously accepted payloads.
    monkeypatch.setattr(memory, "get_long_term_memory_manager", lambda: pytest.fail("An older queued job must not reach the model"))  # Detect accidental resurrection through extraction.
    from langchain_core.messages import HumanMessage  # Supply a real native message to the stale job.
    memory._reflect_long_term_memory({"account_id": 101, "thread_id": "thread", "messages": [HumanMessage(content="Old fact")], "generation": 0})  # Attempt an uncancellable older reflection.
    assert memory.list_account_memory(101)["memories"][0]["entries"] == {}  # Keep the category cleared.
    assert memory.list_account_memory(102)["memories"][0]["entries"] == {"other": "untouched"}  # Preserve another account.


def test_clear_serializes_with_running_reflection(monkeypatch: Any) -> None:  # Keep a reflection already inside extraction from restoring cleared data.
    from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Use the real reflection and clear locks.
    from langchain_core.messages import HumanMessage  # Supply a real accepted turn.
    store: InMemoryStore = InMemoryStore()  # Replace providers while retaining canonical writes and index maintenance.
    monkeypatch.setattr(memory, "get_long_term_memory_store", lambda: store)  # Keep all operations in one fixture-owned store.
    entered: Event = Event(); release: Event = Event(); clearing: Event = Event(); cleared: Event = Event()  # Coordinate actual overlapping operations.
    class Manager:  # Replace extraction only, while the production reflection holds its account lock.
        def invoke(self, value: Any, config: Any) -> None:  # Match the manager's synchronous interface.
            entered.set(); assert release.wait(5)  # Hold the running extraction until clear has started.
            store.put(("agent_memory", "101"), "semantic", memory._bucket_value("semantic", {"preference": "Older accepted fact"}), index=False)  # Simulate the earlier manager's write.
    monkeypatch.setattr(memory, "get_long_term_memory_manager", lambda: Manager())  # Keep production validation and rollback around the fake extractor.
    def clear() -> None:  # Observe completion separately from the worker's start.
        clearing.set(); memory.clear_account_memory(101, "semantic"); cleared.set()  # Clear must wait until the running reflection releases the lock.
    with ThreadPoolExecutor(max_workers=2) as executor:  # Reap both controlled operations.
        reflection: Any = executor.submit(memory._reflect_long_term_memory, {"account_id": 101, "thread_id": "race", "messages": [HumanMessage(content="Old preference")], "generation": 0})  # Execute the real running reflection path.
        try:  # Always release the fixture after checking overlap.
            assert entered.wait(5)  # Require actual extraction entry.
            deletion: Any = executor.submit(clear); assert clearing.wait(5)  # Start the real clear concurrently.
            assert not cleared.wait(0.05)  # Do not report success while the older write can still run.
        finally:
            release.set()  # Allow reflection and its index update to finish.
        reflection.result(timeout=5); deletion.result(timeout=5)  # Observe both results rather than discarding worker errors.
    assert memory.list_account_memory(101)["memories"][0]["entries"] == {}  # Clear wins after the running job.
    assert not store.search(("agent_memory_search", "101"), filter={"category": "semantic"})  # Keep the corresponding index empty too.


def test_cold_store_factory_opens_one_pool() -> None:  # Verify concurrent first-use requests share a successful cached store.
    from agent_services.store_setup import serialized_store  # Use the production cache boundary.
    calls: list[int] = []  # Observe actual construction rather than duplicated return values.
    @serialized_store  # Serialize the cache check as well as construction.
    def factory() -> object:  # Create one minimal resource without a database.
        calls.append(1)  # Count each actual factory invocation.
        return object()  # A new object would reveal duplicate initialization.
    with ThreadPoolExecutor(max_workers=8) as executor:  # Simulate concurrent cold-start reads.
        results: list[Any] = list(executor.map(lambda index: factory(), range(16)))  # Call the actual synchronized getter.
    assert len(calls) == 1 and all(result is results[0] for result in results)  # Preserve one resource and its lifecycle.
    factory.cache_clear()  # type: ignore[attr-defined] # Keep the established shutdown interface available.


@pytest.mark.parametrize("filename,data,code", [("file.exe", b"example", "unsupported_file_type"), ("file.txt", b"\xff\xff", "invalid_document"), ("file.md", b"   ", "no_extractable_text"), ("file.txt", b"\x00data", "invalid_document_text"), ("file.txt", b"a" * 100_001, "invalid_document_text"), ("file.txt", b"a" * (documents.MAX_FILE_BYTES + 1), "invalid_file_size")])  # Reject unsupported and bounded input before indexing.
def test_upload_validation(filename: str, data: bytes, code: str) -> None:  # Avoid provider work on invalid documents.
    with pytest.raises(ServiceError) as failure:  # Preserve a useful sanitized code.
        documents.extract_documents(filename, data)  # Exercise the shared parser directly.
    assert failure.value.code == code  # Keep errors deterministic.


def test_pdf_without_text_is_rejected() -> None:  # Explain why scanned or blank PDF files cannot be searched.
    writer: PdfWriter = PdfWriter()  # Build a tiny valid PDF fixture.
    writer.add_blank_page(width=100, height=100)  # Provide no extractable text.
    output: BytesIO = BytesIO()  # Keep fixture bytes out of the repository.
    writer.write(output)  # Serialize the supported container format.
    with pytest.raises(ServiceError, match="no extractable text"):  # Require honest failure rather than an active empty document.
        documents.extract_documents("blank.pdf", output.getvalue())  # Reject before embeddings.


@pytest.mark.parametrize("encrypted", [False, True])  # Reject page overflows and encrypted PDFs before extraction.
def test_pdf_bounds(encrypted: bool) -> None:  # Keep parsing and indexing limits explicit.
    writer: PdfWriter = PdfWriter()  # Create synthetic input without external file assets.
    for number in range(1 if encrypted else 51):  # Exceed the page limit only in the unencrypted case.
        writer.add_blank_page(width=100, height=100)  # Keep this fixture small.
    if encrypted:  # Even a known password is outside the accepted upload contract.
        writer.encrypt("synthetic-pdf-password")  # Exercise the actual PDF encryption flag.
    output: BytesIO = BytesIO()  # Retain no original file.
    writer.write(output)  # Serialize a real PDF container.
    with pytest.raises(ServiceError) as failure:  # Require a useful bounded-input error.
        documents.extract_documents("limited.pdf", output.getvalue())  # Reject before provider work.
    assert failure.value.code == "unsupported_pdf"  # Keep the reason stable for the frontend.


def test_document_idempotency_visibility_and_ownership(monkeypatch: Any) -> None:  # Use real catalog and chunk operations with a local store.
    store: InMemoryStore = InMemoryStore()  # Keep the service independent of external providers.
    monkeypatch.setattr(documents, "document_store", lambda: store)  # Replace storage construction only.
    first: dict[str, Any] = documents.upload_document(seller(), "public", "policy.md", b"Full refunds include shipping.")  # Publish one owned public document.
    repeated: dict[str, Any] = documents.upload_document(seller(), "public", "policy.md", b"Full refunds include shipping.")  # Repeat the same complete upload.
    private: dict[str, Any] = documents.upload_document(seller(), "private", "notes.txt", b"Private seller note.")  # Publish one private document.
    assert repeated["reused"] and repeated["document_id"] == first["document_id"]  # Reuse identical content without duplicate chunks.
    assert len(documents.list_documents(seller())["documents"]) == 2  # Show only file metadata in both scopes.
    assert documents.list_documents(seller(202))["documents"] == []  # Hide another seller's public file list.
    with pytest.raises(ServiceError) as failure:  # Another seller cannot delete a public document.
        documents.delete_document(seller(202), first["document_id"])  # Require server-derived ownership.
    assert failure.value.status_code == 404  # Hide unowned targets.
    documents.delete_document(seller(), first["document_id"])  # Delete metadata and its complete chunk namespace.
    assert store.get(("uploaded_document_catalog", "public"), first["document_id"]) is None  # Remove the active catalog record.
    assert not documents.all_items(store, ("uploaded_document", "public", first["document_id"]))  # Remove searchable text too.
    assert documents.list_documents(seller())["documents"][0]["document_id"] == private["document_id"]  # Preserve the other file.


def test_incomplete_index_stays_unavailable(monkeypatch: Any) -> None:  # Fail after catalog creation and before activation.
    store: InMemoryStore = InMemoryStore()  # Keep writes observable without embeddings.
    original = InMemoryStore.batch  # Retain normal metadata writes.
    def broken_batch(self: InMemoryStore, operations: Any) -> Any:  # Inject only a chunk-write failure.
        operations = list(operations)  # Inspect the proposed batch once.
        if any(getattr(operation, "namespace", (None,))[0] == "uploaded_document" and getattr(operation, "value", None) is not None for operation in operations):  # Preserve catalog status writes.
            raise RuntimeError("synthetic provider failure")  # Simulate an indexing failure.
        return original(self, operations)  # Allow sanitized failure metadata to persist.
    monkeypatch.setattr(InMemoryStore, "batch", broken_batch)  # Substitute a real write boundary.
    with pytest.raises(ServiceError) as failure:  # Return only a safe service error.
        documents.ingest_document(store=store, account_id=201, visibility="public", filename="policy.txt", data=b"Refund policy")  # Attempt actual catalog publication.
    assert failure.value.code == "document_indexing_failed"  # Never expose provider exception text.
    item: Any = documents.all_items(store, ("uploaded_document_catalog", "public"))[0]  # Inspect the failed record.
    assert item.value["status"] == "failed" and "synthetic" not in item.value["error"]  # Keep incomplete content unavailable to retrieval.


def test_delete_waits_for_upload_and_cannot_be_reactivated(monkeypatch: Any) -> None:  # Serialize a deletion against an earlier in-flight embedding batch.
    store: InMemoryStore = InMemoryStore()  # Use real store operations with deterministic text.
    monkeypatch.setattr(documents, "document_store", lambda: store)  # Keep the production lock and catalog logic.
    entered: Event = Event()  # Observe when the earlier upload reaches chunk publication.
    release: Event = Event()  # Hold the batch while deletion starts.
    original: Any = InMemoryStore.batch  # Preserve normal reads and final cleanup.
    def delayed_batch(self: InMemoryStore, operations: Any) -> Any:  # Pause only chunk insertion.
        batch: list[Any] = list(operations)  # Avoid consuming the input twice.
        if any(getattr(operation, "namespace", (None,))[0] == "uploaded_document" and getattr(operation, "value", None) is not None for operation in batch):  # Keep metadata operations unblocked.
            entered.set()  # Let the test start the concurrent deletion.
            assert release.wait(5)  # Bound the owned worker's wait.
        return original(self, batch)  # Finish the accepted store operation.
    monkeypatch.setattr(InMemoryStore, "batch", delayed_batch)  # Inject at the real publication boundary.
    with ThreadPoolExecutor(max_workers=2) as executor:  # Reap both owned operations.
        upload: Any = executor.submit(documents.upload_document, seller(), "private", "race.txt", b"Refund policy")  # Start the earlier upload.
        try:  # Always release the controlled batch after assertions.
            assert entered.wait(5)  # Wait until its catalog entry exists.
            catalog: Any = documents.all_items(store, ("uploaded_document_catalog", "seller", "201"))[0]  # Use the server-generated document identity.
            deletion: Any = executor.submit(documents.delete_document, seller(), catalog.key)  # Queue deletion behind the upload lock.
            assert not deletion.done()  # Never report deletion while the earlier upload can reactivate content.
        finally:  # Avoid leaking a paused fixture worker.
            release.set()  # Let upload finish before deletion owns the lock.
        upload.result(timeout=5)  # Require complete indexing rather than an ignored upload failure.
        deletion.result(timeout=5)  # Confirm cleanup after the earlier publication.
    assert documents.list_documents(seller())["documents"] == []  # The old upload cannot restore a deleted record.
    assert not documents.all_items(store, ("uploaded_document", "seller", "201"))  # Remove every text and vector entry too.
