"""Run production server factories with deterministic model and memory adapters."""  # Loaded only by the local server integration fixture.

from functools import lru_cache  # Preserve the real store cleanup interface.
from typing import Any  # Type synthetic reflection payloads.
from langgraph.store.memory import InMemoryStore  # Avoid external vector and embedding services.
from fake_model import FakeModel  # Provide a deterministic native LangChain model.
import agent._internal.model as model_module  # Replace provider calls inside the isolated server process.

model_module.llm = FakeModel()  # Substitute the answering, summary, and reflection model reference.
model_module.get_answer_model = lambda mode="off": model_module.llm  # Keep per-run model selection deterministic.

from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Exercise the actual server-owned reflection executor.
from database.connection import connect_database  # Persist a small completion marker in the disposable database.


@lru_cache(maxsize=1)  # Match the production store getter's shutdown contract.
def test_store() -> InMemoryStore:  # Supply a local store to the real executor.
    return InMemoryStore()  # Keep this integration check free of embedding calls.


def reflect(payload: dict[str, Any]) -> None:  # Record execution after the browser request has ended.
    with connect_database() as connection:  # Write only to the disposable test database.
        connection.execute("INSERT INTO public.reflection_events (account_id) VALUES (%s)", (payload["account_id"],))  # Prove the queued job completed independently of its client.


memory.get_long_term_memory_store = test_store  # Keep real job scheduling with a local store.
memory._reflect_long_term_memory = reflect  # Replace only extraction and embedding work.
memory.REFLECTION_DELAY_SECONDS = 0.1  # Avoid a one-minute wait for every integration check.

from agent.server import comparison_agent, secure_agent  # Export the production factories after test dependencies are installed.
