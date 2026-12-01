"""Run production server factories with deterministic model and memory adapters."""  # Loaded only by the local server integration fixture.

from functools import lru_cache  # Preserve the real store cleanup interface.
from typing import Any  # Type synthetic reflection payloads.
from langchain_core.embeddings import Embeddings  # Keep real PostgreSQL vectors with deterministic embeddings.
from hashlib import sha256  # Map synthetic words to stable test-only vector coordinates.
from fake_model import FakeModel  # Provide a deterministic native LangChain model.
import agent._internal.model as model_module  # Replace provider calls inside the isolated server process.

model_module.llm = FakeModel()  # Substitute the answering, summary, and reflection model reference.
model_module.get_answer_model = lambda mode="off": model_module.llm  # Keep per-run model selection deterministic.

from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Exercise the actual server-owned reflection executor.
from traditional_database.connection import connect_database  # Persist a small completion marker in the disposable database.


class TestEmbeddings(Embeddings):  # Exercise actual vector storage without external network calls.
    def embed_documents(self, texts: list[str]) -> list[list[float]]:  # Match the production embedding interface.
        return [self.embed_query(text) for text in texts]  # Use identical query and passage coordinates.

    def embed_query(self, text: str) -> list[float]:  # Return one deterministic 3072-dimensional vector.
        vector: list[float] = [0.0] * 3072  # Match production vector dimensions.
        for word in text.lower().split():  # Retain a minimal meaningful similarity signal.
            vector[int.from_bytes(sha256(word.encode()).digest()[:4], "big") % len(vector)] += 1.0  # Hash words without global random state.
        vector[0] += 0.1  # Keep every vector nonzero.
        return vector  # Supply the real PostgreSQL store's indexer.


from agent._internal.custom_middlewares.search_toolkit import tools as search_tools  # Replace provider dependencies in retrieval too.
memory.create_embeddings = lambda: TestEmbeddings()  # Preserve the real memory store and lifecycle.
search_tools.create_embeddings = lambda: TestEmbeddings()  # Keep seller uploads and search on the real indexed store.


def reflect(payload: dict[str, Any]) -> None:  # Record execution after the browser request has ended.
    with memory._account_lock(payload["account_id"]):  # Preserve the production clear/reflection synchronization.
        store: Any = memory.get_long_term_memory_store()  # Persist canonical buckets in PostgreSQL.
        if payload.get("generation", 0) != memory.memory_generation(store, payload["account_id"]):  # Discard invalidated queued work.
            return  # Never restore memory after a clear.
        memory._seed_buckets(store, payload["account_id"])  # Keep the exact three-record layout.
        store.put(("agent_memory", str(payload["account_id"])), "semantic", memory._bucket_value("semantic", {"answer_preference": "Prefers clear answers."}), index=False)  # Substitute only deterministic extraction.
        memory._refresh_search_index(store, payload["account_id"], memory._read_buckets(store, payload["account_id"]))  # Exercise real vector maintenance.
    with connect_database() as connection:  # Write only to the disposable test database.
        final_turn: bool = any(message.type == "human" and message.content == "Remember this completed turn" for message in payload["messages"])  # Identify the explicit detached-turn marker.
        connection.execute("INSERT INTO public.reflection_events (account_id,final_turn) VALUES (%s,%s)", (payload["account_id"], final_turn))  # Prove that exact queued turn completed.


memory._reflect_long_term_memory = reflect  # Replace only extraction and embedding work.
memory.REFLECTION_DELAY_SECONDS = 0.1  # Avoid a one-minute wait for every integration check.

from agent.server import comparison_agent, secure_agent  # Export the production factories after test dependencies are installed.
