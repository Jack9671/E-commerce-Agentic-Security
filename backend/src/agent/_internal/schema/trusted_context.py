"""Resolve server-authenticated context while retaining trusted local callers."""  # Keep identity out of public run options.

from contextvars import ContextVar  # Bind one authenticated context to an execution task.
from typing import Any, Literal, cast  # Preserve the existing internal context contract.
from pydantic import BaseModel, ConfigDict, Field  # Validate only public run preferences.
from agent._internal.schema.context import MyAgentContext  # Retain internal identity and middleware flags.

active_context: ContextVar[MyAgentContext | None] = ContextVar("authenticated_agent_context", default=None)  # Propagate through model hooks and worker threads.


class AgentRunOptions(BaseModel):  # Describe the public Agent Server context schema.
    model_config = ConfigDict(extra="forbid", strict=True)  # Reject account IDs and security overrides.
    longterm_memory_middleware_enabled: bool = True  # Enable account memory by default.
    human_in_the_loop_middleware_enabled: bool = False  # Opt into refund review per run.
    user_timezone: str = Field(default="UTC", min_length=1, max_length=100)  # Bound the supplied timezone name.
    current_location_address: str | None = Field(default=None, max_length=1000)  # Permit an unavailable location.
    thinking_mode: Literal["off", "low", "high", "max"] = "off"  # Preserve provider thinking choices.


def trusted_context(local_context: Any) -> MyAgentContext:  # Resolve identity for tools and middleware alike.
    bound: MyAgentContext | None = active_context.get()  # Prefer server-authenticated execution context.
    return bound if bound is not None else cast(MyAgentContext, local_context)  # Retain the explicit trusted local invocation interface.
