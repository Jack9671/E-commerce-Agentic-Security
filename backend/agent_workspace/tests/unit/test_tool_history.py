"""Keep one presentation result per tool execution across graph lifecycle updates."""  # Use synthetic records without providers or databases.
from typing import Any  # Type saved presentation dictionaries.
from langchain_core.messages import ToolMessage  # Match real framework results.
from langgraph.graph.message import add_messages  # Reproduce native message-ID assignment.
from agent._internal.observability import display_records  # Exercise the production formatter.
from agent._internal.schema.my_agent_state import merge_history  # Exercise checkpoint compatibility.


def test_tool_result_identity_survives_message_reduction() -> None:  # Reproduce the original duplicate lifecycle.
    result: ToolMessage = ToolMessage(content="Synthetic result", tool_call_id="call_one", name="search_database")  # No message ID exists when the wrapper first observes a result.
    immediate: list[dict[str, Any]] = display_records([result], True)  # Observe the immediate tool result.
    stored: list[Any] = add_messages([], [result])  # Let the framework assign a message ID.
    revisited: list[dict[str, Any]] = display_records(stored, True)  # Observe the result again before the next model call.
    assert immediate[0]["id"] == revisited[0]["id"] == "tool:call_one"  # Keep logical identity stable.
    assert len(merge_history(immediate, revisited)) == 1  # Produce one completion card for one execution.


def test_history_repairs_old_duplicates_and_preserves_distinct_calls() -> None:  # Normalize old saved history without hiding real repeated tool use.
    user: dict[str, Any] = {"id": "user_one", "role": "user", "content": "Find an item"}  # Keep ordinary messages unchanged.
    old: dict[str, Any] = {"id": "call_one", "role": "tool", "tool_call_id": "call_one", "name": "search_database", "status": "success"}  # Model the old immediate record.
    final: dict[str, Any] = {**old, "id": "framework_uuid", "status": "error", "decision": "deny", "content": "Final action result"}  # Model a later authoritative result.
    repeated: dict[str, Any] = {**old, "id": "other_uuid", "tool_call_id": "call_two"}  # The same tool can genuinely execute again.
    history: list[dict[str, Any]] = merge_history([user, old, final, repeated], [])  # Normalize even when no new tool results arrive.
    assert [item["id"] for item in history] == ["user_one", "tool:call_one", "tool:call_two"]  # Preserve order and real executions.
    assert history[1]["status"] == "error" and history[1]["decision"] == "deny"  # Do not replace the latest result with a success card.
    assert history[1]["content"] == "Final action result"  # Preserve reviewed action feedback.
    assert old["id"] == "call_one" and final["id"] == "framework_uuid"  # Never mutate saved input objects.
    assert merge_history(history, history) == history  # Replayed snapshots remain idempotent.


def test_legacy_tool_without_call_identifier_remains_visible() -> None:  # Preserve incomplete historical records safely.
    record: dict[str, Any] = {"id": "legacy_result", "role": "tool", "name": "search_database"}  # Older records may lack tool-call metadata.
    assert merge_history([record], []) == [record]  # Keep the original stable message identity as fallback.
