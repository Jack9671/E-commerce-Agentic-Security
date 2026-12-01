from typing import Annotated  # Mark the message reducer.
from typing_extensions import Required  # Require the message channel.
from langchain.agents.middleware import AgentState  # Extend the built-in agent state.
from langchain_core.messages import AnyMessage  # Type saved messages.
from langgraph.graph.message import add_messages  # Preserve normal message merging.
from typing import Any  # Type sanitized presentation records.
from typing_extensions import NotRequired  # Keep older checkpoints readable.
from langchain.agents.middleware.types import PrivateStateAttr  # Reject client-written presentation state.


def merge_history(previous: list[dict[str, Any]], incoming: list[dict[str, Any]]) -> list[dict[str, Any]]:  # Retain messages when model context is summarized.
    records: dict[str, dict[str, Any]] = {}  # Keep the first occurrence's insertion order.
    for item in [*previous, *incoming]:  # Normalize older checkpoint duplicates and new updates together.
        identity: str = f"tool:{item['tool_call_id']}" if item.get("role") == "tool" and item.get("tool_call_id") else item["id"]  # Distinct executions retain distinct tool-call IDs.
        records[identity] = {**item, "id": identity}  # Replace the same result with its latest status without mutating checkpoint inputs.
    return list(records.values())  # Preserve the complete display transcript.


def merge_diagnostics(previous: dict[str, Any], incoming: dict[str, Any]) -> dict[str, Any]:  # Merge parallel tool measurements without losing counts.
    if previous.get("run_id") != incoming.get("run_id"):  # A new invocation starts a separate snapshot.
        return incoming  # Keep completed measurements until the next accepted run.
    calls: dict[str, dict[str, Any]] = {call["id"]: call for call in previous.get("calls", [])}  # Keep completed provider calls by stable identity.
    calls.update({call["id"]: call for call in incoming.get("calls", [])})  # Deduplicate checkpoint replays and parallel updates.
    tool_ids: list[str] = list(dict.fromkeys([*previous.get("tool_call_ids", []), *incoming.get("tool_call_ids", [])]))  # Count each completed tool once.
    return {**previous, **incoming, "calls": list(calls.values()), "model_calls": sum(call["phase"] == "answer" for call in calls.values()), "summary_calls": sum(call["phase"] == "summarization" for call in calls.values()), "tool_call_ids": tool_ids, "tool_calls": len(tool_ids)}  # Preserve actual per-run totals.



class MyAgentState(AgentState):  # Describe checkpointed agent state only.
    messages: Required[Annotated[list[AnyMessage], add_messages]]  # Apply the reducer when replaying checkpoints.
    display_history: NotRequired[Annotated[list[dict[str, Any]], PrivateStateAttr, merge_history]]  # Keep the reducer last so LangGraph applies it while LangChain excludes public writes.
    diagnostics: NotRequired[Annotated[dict[str, Any], PrivateStateAttr, merge_diagnostics]]  # Preserve parallel measurements through the compiled reducer channel.
    memory_generation: NotRequired[Annotated[int, PrivateStateAttr]]  # Invalidate reflection accepted before a memory clear.
