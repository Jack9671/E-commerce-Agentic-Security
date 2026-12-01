"""Retain safe display history and measure agent work without changing its policy."""  # Share instrumentation between both variants.

from contextlib import contextmanager  # Scope observation to the currently executing node.
from collections.abc import Iterator  # Type the measurement scope lifetime.
from contextvars import ContextVar  # Isolate measurements for parallel runs.
from dataclasses import replace  # Preserve tool commands and their existing updates.
from datetime import datetime, timezone  # Timestamp saved measurements.
from typing import Any, Callable  # Type model and tool continuations.
from uuid import uuid4  # Label local invocations without a server run identifier.
from langchain.agents.middleware import AgentMiddleware, SummarizationMiddleware  # Observe actual graph execution and context compaction.
from langchain.agents.middleware.types import ExtendedModelResponse  # Persist node measurements through supported state updates.
from agent._internal.images import image_attachments  # Preserve verified user images in owned history.
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage  # Render only supported messages.
from agent._internal.images import count_tokens_approximately  # Label context size as an estimate.
from langgraph.config import get_config, get_stream_writer  # Emit native custom streaming events.
from langgraph.types import Command  # Preserve middleware-owned tool updates.
from langchain_core.messages import get_buffer_string  # Match the framework's summary input formatting.
from langchain.agents.middleware.summarization import DEFAULT_SUMMARY_PROMPT  # Preserve the canonical summary instructions.
from langchain_core.runnables import RunnableLambda  # Supply synchronous and asynchronous unmetered summaries.
from agent._internal.schema.my_agent_state import MyAgentState  # Reuse private presentation channels.
from agent._internal.custom_middlewares.redact_pii.redact_pii import redact_text  # Preserve secure redaction in display history.

_metrics: ContextVar[dict[str, Any] | None] = ContextVar("optimaval_metrics", default=None)  # Bind one mutable accumulator to one execution task.
REFUND_TOOLS: set[str] = {"request_customer_refund", "approve_customer_refund_complaint"}  # Show editable arguments only for reviewed actions.


@contextmanager  # Child graph nodes do not propagate ContextVar changes to sibling nodes.
def measurement_scope(state: Any) -> Iterator[None]:  # Restore the checkpointed accumulator for one node.
    value: dict[str, Any] = state.get("diagnostics", {})  # Read server-authored state only.
    scope: Any = _metrics.set({**value, "calls": list(value.get("calls", [])), "tool_call_ids": list(value.get("tool_call_ids", []))})  # Avoid mutating earlier checkpoint objects.
    try:  # Keep inner model, summary, and formatting helpers on the same accumulator.
        yield  # Let the framework execute the node.
    finally:  # Release the task-local binding on cancellation, interruption, and failure too.
        _metrics.reset(scope)  # Never attach a later operation to an earlier run.


def snapshot() -> dict[str, Any]:  # Return a detached JSON-safe snapshot.
    value: dict[str, Any] = _metrics.get() or {}  # Permit inspection outside a run.
    return {**value, "calls": list(value.get("calls", [])), "updated_at": datetime.now(timezone.utc).isoformat()}  # Avoid exposing prompts or credentials.


def emit() -> None:  # Publish current measurements through the normal graph stream.
    try:  # Direct local calls need not install a custom stream writer.
        get_stream_writer()({"type": "optimaval_diagnostics", "diagnostics": snapshot()})  # Keep the event payload presentation-only.
    except RuntimeError:  # No LangGraph execution context exists during plain helper tests.
        pass  # Saved checkpoints remain the durable source.


def record_context(request: Any) -> None:  # Measure the final model request after system context is prepared.
    value: dict[str, Any] | None = _metrics.get()  # Read only this run's accumulator.
    if value is None:  # Introspection performs no measurement or resource admission.
        return  # Leave graph inspection side-effect free.
    messages: list[Any] = list(request.messages)  # Include the prepared system message in the estimate.
    if request.system_message is not None:  # The framework keeps system context outside saved messages.
        messages.insert(0, request.system_message)  # Account for its input tokens.
    profile: dict[str, Any] = getattr(request.model, "profile", None) or {}  # Use the actual selected model's capacity.
    estimated: int = max(0, count_tokens_approximately(messages, tools=request.tools))  # Include advertised tool schemas.
    capacity: int | None = profile.get("max_input_tokens")  # Keep an unavailable capacity explicitly unknown.
    value["context"] = {"estimated_input_tokens": estimated, "capacity_tokens": capacity, "percentage": round(estimated / capacity * 100, 2) if capacity else None, "summarization_threshold_percentage": 85, "estimated": True}  # Separate context from account allowance.
    emit()  # Update an open diagnostics panel during generation.


def record_usage(message: Any, phase: str = "answer") -> None:  # Measure provider usage for answering and summary calls.
    value: dict[str, Any] | None = _metrics.get()  # Reflections do not inherit this answering-run accumulator.
    if value is None:  # Background extraction has separate usage and no answering quota.
        return  # Avoid attaching it to a completed chat turn.
    usage: dict[str, Any] = getattr(message, "usage_metadata", None) or {}  # Prefer normalized provider measurements.
    estimate: int = int(value.get("context", {}).get("estimated_input_tokens", 0))  # Use the final prompt estimate when usage is absent.
    item: dict[str, Any] = {"id": str(uuid4()), "phase": phase, "input_tokens": usage.get("input_tokens", estimate), "output_tokens": usage.get("output_tokens"), "total_tokens": usage.get("total_tokens"), "input_token_details": usage.get("input_token_details", {}), "output_token_details": usage.get("output_token_details", {}), "estimated": not bool(usage)}  # Preserve unknown output as null.
    value.setdefault("calls", []).append(item)  # Retain detailed measurements for the current run.
    value["model_calls"] = sum(call["phase"] == "answer" for call in value["calls"])  # Match the answering-model call cap.
    value["summary_calls"] = sum(call["phase"] == "summarization" for call in value["calls"])  # Keep summary accounting visible separately.
    emit()  # Publish completed usage without provider reasoning text.


def comparison_summarizer(model: Any) -> RunnableLambda:  # Observe comparison summaries without installing Secure budgets.
    def summarize(messages: list[Any]) -> str:  # Preserve direct synchronous callers.
        prompt: str = DEFAULT_SUMMARY_PROMPT.format(messages=get_buffer_string(messages, format="xml")).rstrip()  # Match built-in formatting.
        response: Any = model.invoke(prompt)  # Use the existing nonthinking summary model.
        record_usage(response, "summarization")  # Keep comparison usage observable without quota writes.
        return response.text  # Give the middleware ordinary summary text.
    async def asummarize(messages: list[Any]) -> str:  # Preserve the server's asynchronous summary path.
        prompt: str = DEFAULT_SUMMARY_PROMPT.format(messages=get_buffer_string(messages, format="xml")).rstrip()  # Match synchronous formatting.
        response: Any = await model.ainvoke(prompt)  # Keep provider I/O asynchronous.
        record_usage(response, "summarization")  # Keep summary counts separate from answer counts.
        return response.text  # Preserve the expected summary result type.
    return RunnableLambda(summarize, afunc=asummarize)  # Retain identical formatting in both invocation modes.


class ObservedSummarizationMiddleware(SummarizationMiddleware):  # Checkpoint summary usage through the framework's normal hook contract.
    def before_model(self, state: Any, runtime: Any) -> dict[str, Any]:  # Observe synchronous context compaction.
        with measurement_scope(state):  # Restore the same run's previous measurements.
            update: dict[str, Any] = super().before_model(state, runtime) or {}  # Preserve message removal and summary insertion.
            return {**update, "diagnostics": snapshot()}  # Persist answering and summary usage separately.

    async def abefore_model(self, state: Any, runtime: Any) -> dict[str, Any]:  # Observe asynchronous server compaction.
        with measurement_scope(state):  # Keep summary accounting bound across the await.
            update: dict[str, Any] = await super().abefore_model(state, runtime) or {}  # Preserve the built-in summary algorithm.
            return {**update, "diagnostics": snapshot()}  # Save the completed summary measurement.


def display_records(messages: list[Any], secure: bool) -> list[dict[str, Any]]:  # Copy visible content without saving internal model metadata.
    records: list[dict[str, Any]] = []  # Retain stable message identifiers.
    for message in messages:  # Filter internal summaries and unsupported message types.
        if message.additional_kwargs.get("lc_source") == "summarization" or not isinstance(message, (HumanMessage, AIMessage, ToolMessage)):  # Never show generated summaries as user messages.
            continue  # Keep model compaction separate from the transcript.
        identity: str = f"tool:{message.tool_call_id}" if isinstance(message, ToolMessage) else str(message.id or "")  # Tool identity must survive later framework message-ID assignment.
        if not identity:  # Do not add unstable duplicate history rows.
            continue  # The next checkpoint can supply the stable ID.
        content: str = message.content if isinstance(message.content, str) else "\n".join(str(block.get("text", "")) for block in message.content if isinstance(block, dict) and block.get("type") == "text")  # Render ordinary text blocks only.
        text: str = redact_text(content) if secure else content  # Preserve each graph's existing presentation policy.
        if isinstance(message, ToolMessage):  # Show safe status and citations rather than arbitrary database results.
            sources: list[str] = [line for line in text.splitlines() if line.startswith("Source: ")] if message.name == "search_uploaded_document" else []  # Preserve filename/page citations.
            records.append({"id": identity, "role": "tool", "name": message.name, "tool_call_id": message.tool_call_id, "content": text if message.name in REFUND_TOOLS else "", "status": getattr(message, "status", "success"), "sources": sources, "decision": (message.artifact or {}).get("gateway_decision") if isinstance(message.artifact, dict) else None})  # Exclude raw SQL and search passages.
        else:  # Retain user text and assistant answers.
            calls: list[dict[str, Any]] = [{"id": call["id"], "name": call["name"], "args": call["args"] if call["name"] in REFUND_TOOLS else {}} for call in getattr(message, "tool_calls", [])]  # Preserve action arguments without unrelated internals.
            records.append({"id": identity, "role": "user" if isinstance(message, HumanMessage) else "assistant", "content": text, "tool_calls": calls, "images": image_attachments(message.content) if isinstance(message, HumanMessage) else []})  # Never copy reasoning_content.
    return records  # Return a presentation-only history increment.


class ObservabilityMiddleware(AgentMiddleware[MyAgentState, Any]):  # Install identical observation capabilities in both graphs.
    def __init__(self, *, secure: bool) -> None:  # Bind graph-owned presentation behavior.
        self.secure: bool = secure  # Keep comparison limits disabled.

    def before_agent(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Start a new invocation's measurements.
        config: dict[str, Any] = get_config()  # Use the actual server run identity when supplied.
        metadata: dict[str, Any] = config.get("metadata", {})  # Server metadata is separate from public input.
        metrics: dict[str, Any] = {"run_id": str(config.get("configurable", {}).get("run_id") or metadata.get("run_id") or uuid4()), "secure": self.secure, "model_calls": 0, "tool_calls": 0, "summary_calls": 0, "calls": [], "tool_call_ids": []}  # Isolate parallel executions and resumes using the actual server run identifier when available.
        return {"display_history": display_records(list(state["messages"]), self.secure), "diagnostics": metrics}  # Preserve incoming user messages before summarization.

    def before_model(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Save tool output before context compaction removes older messages.
        return {"display_history": display_records(list(state["messages"]), self.secure)}  # Deduplicate through the history reducer.

    def after_model(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Save the completed assistant response.
        return {"display_history": display_records(list(state["messages"]), self.secure)}  # Model and tool commands persist their own measurements.

    def after_agent(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Save the final tool statuses and answer.
        return self.after_model(state, runtime)  # Reuse one safe history formatter.

    def wrap_model_call(self, request: Any, handler: Callable[..., Any]) -> Any:  # Observe synchronous callers too.
        with measurement_scope(request.state):  # Restore measurements in this graph node rather than a sibling task.
            response: Any = handler(request)  # Preserve model and policy behavior.
            for message in response.result:  # One provider response can contain multiple framework messages.
                if isinstance(message, AIMessage):  # Meter only model-generated messages.
                    record_usage(message)  # Publish normalized counts.
            return ExtendedModelResponse(model_response=response, command=Command(update={"diagnostics": snapshot()}))  # Persist through the supported model middleware contract.

    async def awrap_model_call(self, request: Any, handler: Callable[..., Any]) -> Any:  # Observe the server's asynchronous model calls.
        with measurement_scope(request.state):  # Bind measurements only for this asynchronous model node.
            response: Any = await handler(request)  # Keep provider I/O asynchronous.
            for message in response.result:  # Preserve usage from complete assembled streams.
                if isinstance(message, AIMessage):  # Ignore non-model messages.
                    record_usage(message)  # Update live and durable measurements.
            return ExtendedModelResponse(model_response=response, command=Command(update={"diagnostics": snapshot()}))  # Preserve framework streaming and state reducers.

    def _tool_result(self, result: Any, call_id: str) -> Command:  # Merge observation updates with tool-owned state changes.
        value: dict[str, Any] | None = _metrics.get()  # Update this invocation only.
        if value is not None:  # Plain helper invocations may lack graph scope.
            value.setdefault("tool_call_ids", []).append(call_id)  # Merge parallel calls by their actual identities.
            value["tool_calls"] = len(set(value["tool_call_ids"]))  # Count completed tool invocations once.
        update: dict[str, Any] = dict(result.update or {}) if isinstance(result, Command) else {"messages": [result]}  # Preserve filesystem and business commands.
        update["display_history"] = display_records(list(update.get("messages", [])), self.secure)  # Retain the safe result immediately.
        update["diagnostics"] = snapshot()  # Save counts even when the graph ends after a tool.
        emit()  # Update open diagnostics panels.
        return replace(result, update=update) if isinstance(result, Command) else Command(update=update)  # Preserve routing and resume fields.

    def wrap_tool_call(self, request: Any, handler: Callable[..., Any]) -> Any:  # Keep review interrupts outside observation side effects.
        with measurement_scope(request.state):  # Restore server-authored measurements for the tool node.
            return self._tool_result(handler(request), request.tool_call["id"])  # An interrupted tool never reaches the result recorder.

    async def awrap_tool_call(self, request: Any, handler: Callable[..., Any]) -> Any:  # Support native asynchronous tools.
        with measurement_scope(request.state):  # Keep each parallel tool's state update independently mergeable.
            return self._tool_result(await handler(request), request.tool_call["id"])  # Preserve cancellation and interrupt propagation.

    async def abefore_agent(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Keep context variables in the executing task.
        return self.before_agent(state, runtime)  # This hook performs no blocking I/O.

    async def abefore_model(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Preserve asynchronous checkpoint updates.
        return self.before_model(state, runtime)  # Formatting performs no external I/O.

    async def aafter_model(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Save completed asynchronous responses.
        return self.after_model(state, runtime)  # Share the safe formatter.

    async def aafter_agent(self, state: MyAgentState, runtime: Any) -> dict[str, Any]:  # Save the final asynchronous turn.
        return self.after_agent(state, runtime)  # Leave reflection scheduling to its own middleware.
