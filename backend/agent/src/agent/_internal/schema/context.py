from typing import Literal  # Restrict authenticated roles and thinking settings.
from typing_extensions import NotRequired, TypedDict  # Keep old direct callers compatible.


class MyAgentContext(TypedDict):  # Keep per-run settings out of checkpointed state.
    user_id: int  # Identify the authenticated account.
    role: Literal["customer", "seller"]  # Select the authenticated account role.
    user_timezone: str  # Format current time in the supplied timezone.
    current_location_address: str | None  # Use None when location is unavailable.
    thinking_mode: NotRequired[Literal["off", "low", "high", "max"]]  # Select answer reasoning; absent means off.
