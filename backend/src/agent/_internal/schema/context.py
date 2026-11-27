from typing import Literal  # Restrict authenticated roles and thinking settings.
from typing_extensions import NotRequired, TypedDict  # Keep old direct callers compatible.


class MyAgentContext(TypedDict):  # Keep per-run settings out of checkpointed state.
    user_id: int  # Identify the authenticated account.
    role: Literal["customer", "seller"]  # Select the authenticated account role.
    longterm_memory_middleware_enabled: bool  # Enable or disable reflection and memory search.
    human_in_the_loop_middleware_enabled: bool  # Enable or disable refund review.
    agent_action_budget_middleware_enabled: bool  # Enable all four secure action limits for this run.
    user_timezone: str  # Format current time in the supplied timezone.
    current_location_address: str | None  # Use None when location is unavailable.
    thinking_mode: NotRequired[Literal["off", "low", "high", "max"]]  # Select answer reasoning; absent means off.
