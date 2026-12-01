"""Apply bounded provider calls only in the explicitly invoked local live check."""  # Never load this helper through production configuration.

from functools import lru_cache  # Reuse one bounded client for each tested setting.
import json  # Save sanitized call counts only.
import os  # Receive provider keys privately from the guarded parent process.
from pathlib import Path  # Write only the ignored workspace counter artifact.
from threading import Lock  # Count answering and reflection calls across threads.
import time  # Enforce the shared live-check deadline before every model call.
from typing import Any  # Type provider callback boundaries.
from langchain_core.callbacks import BaseCallbackHandler  # Count actual chat-model invocations.
from langchain_core.language_models import BaseChatModel  # Preserve native model interfaces.
import agent._internal.model as models  # Retain the production reasoning-replay adapter.


class BoundedCalls(BaseCallbackHandler):  # Enforce one budget across answering, summarization, and reflection.
    raise_error: bool = True  # Stop the provider call when the bound is reached.

    def __init__(self) -> None:  # Configure this owned process only.
        self.lock: Lock = Lock()  # Serialize callback counters across the memory worker and answering task.
        self.calls: int = 0  # Count accepted provider invocations.
        self.path: Path = Path(os.environ["PROJECT_A_LIVE_COUNTS"])  # Use an ignored artifact chosen by the parent.
        self.deadline: float = float(os.environ["PROJECT_A_LIVE_DEADLINE"])  # Share the parent's monotonic clock deadline.

    def on_chat_model_start(self, serialized: dict[str, Any], messages: Any, **kwargs: Any) -> None:  # Inspect no prompt contents.
        with self.lock:  # Reserve a call before any provider request.
            if self.calls >= 12 or time.monotonic() >= self.deadline:  # Enforce the approved hard bounds.
                raise RuntimeError("The bounded live check reached its call or time limit.")  # Do not accept more provider work.
            self.calls += 1  # Count the actual model invocation once.
            self.path.write_text(json.dumps({"model_calls": self.calls, "maximum": 12}), encoding="utf-8")  # Never save tokens, credentials, or conversation text.


counter: BoundedCalls = BoundedCalls()  # Share the count across both graphs and the memory manager.


@lru_cache(maxsize=2)  # Keep the live check restricted to nonthinking clients.
def bounded_model(mode: str = "off", *, streaming: bool = True) -> BaseChatModel:  # Preserve the production adapter with smaller test-only bounds.
    if mode != "off":  # Thinking is outside this small smoke check.
        raise ValueError("The bounded live check uses thinking Off.")  # Avoid unexpected provider work.
    return models.ReplayableChatDeepSeek(model="deepseek-flash", api_key=os.environ["DEEPSEEK_API_KEY"], base_url="https://api.deepseek.com", max_tokens=512, timeout=20, max_retries=0, streaming=streaming, stream_usage=True, temperature=0, extra_body={"thinking": {"type": "disabled"}}, callbacks=[counter])  # Bound calls without changing the production graph topology.


models.get_answer_model = bounded_model  # Count all answering-model selections.
models.llm = bounded_model(streaming=False)  # Count summary and reflection calls too.
from langchain_openai import OpenAIEmbeddings  # Retain the production embedding model and vector dimensions.
from agent._internal.custom_middlewares.search_toolkit import tools as search_tools  # Bound document embedding requests only in this helper.
from agent._internal.custom_middlewares.long_term_memory import long_term_memory as memory  # Bound delayed reflection indexing too.


def bounded_embeddings() -> OpenAIEmbeddings:  # Keep the same vector space with finite request time.
    return OpenAIEmbeddings(model="text-embedding-3-large", dimensions=3072, api_key=os.environ["OPENAI_API_KEY"], base_url="https://api.openai.com/v1", model_kwargs={"encoding_format": "float"}, chunk_size=64, check_embedding_ctx_length=False, request_timeout=20, max_retries=0)  # Do not retry chargeable work in the smoke check.


search_tools.create_embeddings = bounded_embeddings  # Exercise actual provider vectors with a bounded transport.
memory.create_embeddings = bounded_embeddings  # Preserve the same embedding configuration for memory.
from agent.server import comparison_agent, secure_agent  # Import the real graph factories after installing the bounded clients.
