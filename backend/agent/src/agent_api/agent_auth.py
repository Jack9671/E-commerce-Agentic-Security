"""Authenticate graph requests and isolate resources by account ownership."""  # Reuse the form API's token verifier.

import asyncio  # Keep database-backed token verification outside the event loop.
from typing import Any  # Type mutable authorization payloads.
from langgraph_sdk import Auth  # Configure Agent Server authentication and resource authorization.
from psycopg import Error as DatabaseError  # Sanitize failed identity lookups.
from psycopg_pool import PoolTimeout  # Handle unavailable authentication database connections.
from agent_services.authentication import Account, verify_authorization  # Resolve current account identity.
from agent_services.errors import ServiceError  # Translate invalid application tokens.
from agent_services.agent_conversations import GRAPH_MODES, owned_thread  # Bind conversation mode through the pinned runtime adapter.
from agent._internal.schema.trusted_context import AgentRunOptions  # Reject removed flags before accepting a run.
from pydantic import ValidationError  # Sanitize public option failures.
from agent_api.models import ApprovalRequest, RefundRequest  # Validate only declared review arguments.

auth: Auth = Auth()  # Export the configured Agent Server auth object.


def pending_reviews(value: Any) -> dict[str, dict[str, Any]]:  # Read only runtime-authored tool approval interrupts.
    result: dict[str, dict[str, Any]] = {}  # Key each decision by its actual checkpoint interrupt identifier.
    if isinstance(value, list):  # Native tasks can contain several independently reviewed calls.
        for item in value:  # Preserve every pending call.
            result.update(pending_reviews(item))  # Reuse one payload parser.
    elif isinstance(value, dict):  # Native thread interrupt maps wrap their values by task.
        payload: Any = value.get("value")  # Inspect only the supported middleware interrupt.
        if isinstance(value.get("id"), str) and isinstance(payload, dict) and payload.get("type") == "tool_approval":  # Ignore unrelated runtime containers.
            result[value["id"]] = payload  # Preserve its server-controlled tool name and arguments.
        for item in value.values():  # Traverse task maps and interrupt lists.
            result.update(pending_reviews(item))  # Retain the exact identifiers rather than positional guesses.
    return result  # Return no reviews for completed or ordinary conversations.


def validate_review(command: Any, thread: dict[str, Any]) -> None:  # Reject obsolete or changed review decisions before accepting work.
    decisions: Any = command.get("resume") if isinstance(command, dict) else None  # Require the native per-call mapping.
    pending: dict[str, dict[str, Any]] = pending_reviews(thread["interrupts"])  # Resolve current durable review state.
    if not isinstance(decisions, dict) or not decisions or not set(decisions).issubset(pending):  # An earlier decision cannot be replayed after completion.
        raise Auth.exceptions.HTTPException(status_code=409, detail="This review is no longer pending. Recover the conversation status.")  # Prevent uncertain writes from being repeated.
    for identifier, decision in decisions.items():  # Validate each independently selected action.
        if not isinstance(decision, dict) or not isinstance(decision.get("type"), str) or decision.get("type") not in {"approve", "edit", "reject"}:  # Keep supported choices explicit.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Choose Approve, Edit, or Reject.")  # Reject undeclared decision types.
        allowed: set[str] = {"type", "edited_action"} if decision["type"] == "edit" else {"type", "message"} if decision["type"] == "reject" else {"type"}  # Reject identity and security overrides too.
        if set(decision) - allowed:  # Do not let extra fields reach middleware.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Review decisions contain unsupported fields.")  # Keep the public review contract narrow.
        if decision["type"] == "edit":  # Only the declared arguments may change.
            action: Any = decision.get("edited_action")  # Keep the tool name fixed by the pending interrupt.
            name: str = pending[identifier]["name"]  # Read trusted tool identity.
            if not isinstance(action, dict) or set(action) != {"name", "args"} or action["name"] != name:  # Prevent switching the deterministic action.
                raise Auth.exceptions.HTTPException(status_code=422, detail="Editing cannot change the proposed tool.")  # Keep graph policy authoritative.
            try:  # Use the same field rules as protected forms.
                (RefundRequest if name == "request_customer_refund" else ApprovalRequest).model_validate(action["args"])  # Exclude account identity, amounts, and switches.
            except ValidationError:  # Do not echo raw request values.
                raise Auth.exceptions.HTTPException(status_code=422, detail="The edited action has invalid or unsupported arguments.") from None  # Keep correction useful and safe.


@auth.authenticate  # Verify every protected Agent Server request.
async def authenticate(authorization: str | None) -> dict[str, Any]:  # Accept the same bearer credential as form endpoints.
    try:  # Keep identity verification identical across entry points.
        account: Account = await asyncio.to_thread(verify_authorization, authorization)  # Read the verified account and current role.
    except ServiceError as error:  # Translate invalid credentials into Agent Server's auth error type.
        raise Auth.exceptions.HTTPException(status_code=error.status_code, detail=str(error)) from None  # Expose only safe messages.
    except (DatabaseError, PoolTimeout):  # Never expose database connection errors through authentication.
        raise Auth.exceptions.HTTPException(status_code=503, detail="The authentication service is temporarily unavailable.") from None  # Return only a safe dependency failure.
    return {"identity": str(account.account_id), "is_authenticated": True, "role": account.role}  # Never return password hashes or access tokens.


@auth.on  # Deny unhandled administrative resources by default.
async def deny_unhandled(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> bool:  # Restrict direct stores, crons, and administrative assistant changes.
    return False  # Require an explicit resource-specific rule.


@auth.on.threads  # Scope all conversation and run operations to their account.
async def own_threads(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> dict[str, str] | bool:  # Prevent cross-account conversation reuse.
    thread: dict[str, Any] | None = None  # Stateless native runs have no conversation preferences.
    if ctx.action == "create":  # Validate new Optimaval metadata before the runtime persists it.
        metadata: dict[str, Any] = value.setdefault("metadata", {})  # Preserve legacy callers without Optimaval settings.
        if metadata.get("security_mode") is not None and (not isinstance(metadata["security_mode"], str) or metadata["security_mode"] not in GRAPH_MODES):  # Bind only the two registered variants.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Unsupported assistant.")  # Expose a safe validation error.
        if not isinstance(metadata.get("thinking_mode", "off"), str) or metadata.get("thinking_mode", "off") not in {"off", "low", "high", "max"}:  # Validate saved model preferences.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Invalid thinking mode.")  # Reject before creating resources.
        if metadata.get("graph_id") not in (None, GRAPH_MODES["secure"]):  # Reject retired or forged graph associations.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Unsupported assistant.")  # Keep public configuration single-agent.
        metadata["security_mode"] = "secure"  # Preserve the internal saved-conversation contract.
        metadata["graph_id"] = GRAPH_MODES["secure"]  # Always bind the protected graph.
        if "title" in metadata and (not isinstance(metadata["title"], str) or not metadata["title"].strip() or len(metadata["title"]) > 120):  # Bound display labels.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Conversation titles need 1 to 120 characters.")  # Avoid storing unusable labels.
        if metadata.get("security_mode"):  # Keep auxiliary graph metadata consistent with the fixed choice.
            metadata["graph_id"] = GRAPH_MODES["secure"]  # Never trust a caller-authored graph association.
    if ctx.action in {"read", "update", "delete", "create_run"} and value.get("thread_id") is not None:  # Reject unowned targets before the pinned runtime starts concurrent reads on its shared session.
        try:  # Keep custom services and native errors consistent.
            thread = await owned_thread(str(value["thread_id"]), int(ctx.user.identity))  # Read only the verified owner's metadata.
        except ServiceError as error:  # Hide another account's target.
            raise Auth.exceptions.HTTPException(status_code=error.status_code, detail=str(error)) from None  # Do not leak ownership details.
        if ctx.action == "update":  # Distinguish metadata preferences, cancellation, and forbidden raw state updates.
            if value.get("action") == "interrupt" and set(value.get("metadata") or {}) <= {"run_ids", "status"}:  # The pinned runtime attaches only cancellation selectors to this action.
                return {"owner": ctx.user.identity}  # Require native cancellation ownership checks too.
            metadata = value.get("metadata")  # Raw state updates do not carry editable metadata.
            if not isinstance(metadata, dict) or not metadata or set(metadata) - {"title", "thinking_mode"}:  # Keep owner and mode immutable.
                return False  # Never allow raw checkpoint updates through this exception.
            if thread["status"] not in {"idle", "interrupted"} or pending_reviews(thread["interrupts"]):  # A stopped run has no pending approval to preserve.
                raise Auth.exceptions.HTTPException(status_code=409, detail="Finish or review the current run before changing conversation settings.")  # Preserve resume context.
            if "thinking_mode" in metadata and (not isinstance(metadata["thinking_mode"], str) or metadata["thinking_mode"] not in {"off", "low", "high", "max"}):  # Validate each preference change.
                raise Auth.exceptions.HTTPException(status_code=422, detail="Invalid thinking mode.")  # Reject unknown provider settings.
            if "title" in metadata and (not isinstance(metadata["title"], str) or not metadata["title"].strip() or len(metadata["title"]) > 120):  # Bound rename requests.
                raise Auth.exceptions.HTTPException(status_code=422, detail="Conversation titles need 1 to 120 characters.")  # Preserve useful validation.
        if ctx.action == "delete" and (thread["status"] == "busy" or pending_reviews(thread["interrupts"])):  # Preserve active work and unresolved refund reviews.
            raise Auth.exceptions.HTTPException(status_code=409, detail="Stop the active run before deleting this conversation.")  # Keep financial outcomes observable.
        if ctx.action == "create_run":  # Enforce fixed mode for Optimaval conversations.
            from langgraph_runtime.database import connect  # Reuse the runtime's initialized session.
            from langgraph_runtime_pg.models import AssistantRow  # Resolve UUID assistants to registered graph IDs.
            async with connect() as connection:  # Native run creation already resolved the assistant identifier.
                assistant: Any = await connection.session.get(AssistantRow, value["assistant_id"])  # Read its authoritative graph association.
            expected: str = GRAPH_MODES["secure"]  # Ignore any caller-authored graph metadata.
            if assistant is None or assistant.graph_id != expected:  # Prevent switching graph variants inside one fixed-mode history.
                raise Auth.exceptions.HTTPException(status_code=409, detail="This assistant is unavailable.")  # Require a new conversation for a mode change.
    if ctx.action == "create_run":  # Restrict public input even for legacy and stateless runs.
        options: dict[str, Any] = value.get("kwargs", {})  # Inspect the actual native queued payload.
        try:  # Reject unknown identity and removed middleware switches immediately.
            AgentRunOptions.model_validate(options.get("context") or {})  # Preserve only supported public preferences.
        except ValidationError:  # Never echo raw input values in an error.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Run context contains invalid or unsupported preferences.") from None  # Keep server policy immutable.
        incoming: Any = options.get("input")  # Clients may submit user messages or a review resume.
        if incoming is not None and (not isinstance(incoming, dict) or set(incoming) != {"messages"} or not isinstance(incoming["messages"], list) or any(not isinstance(message, dict) or message.get("role", message.get("type")) not in {"user", "human"} or set(message) - {"role", "type", "content", "id"} for message in incoming["messages"])):  # Prevent private state, system, and tool-result injection.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Run input must contain user messages only.")  # Keep presentation and diagnostic state server written.
        if incoming is not None:  # Reject malformed attachments before queueing or checkpointing a run.
            from langchain_core.messages import HumanMessage  # Parse only the already-authorized user input.
            from agent._internal.images import validate_messages  # Share graph and HTTP validation.
            try:  # Normalize validation errors without reflecting binary input.
                validate_messages([HumanMessage(content=message.get("content", "")) for message in incoming["messages"]])  # Preserve ordinary text input.
            except ValueError as error:  # Image validation messages contain no supplied bytes.
                raise Auth.exceptions.HTTPException(status_code=422, detail=str(error) if not isinstance(error, ValidationError) else "Invalid message content.") from None  # Avoid Pydantic input-value dumps.
        command: Any = options.get("command")  # Native review decisions remain supported.
        if command is not None and (not isinstance(command, dict) or set(command) != {"resume"}):  # Reject raw Command.update and navigation overrides.
            raise Auth.exceptions.HTTPException(status_code=422, detail="Only review-resume commands are supported.")  # Require normal message execution for all other work.
        if thread and thread["metadata"].get("security_mode"):  # Use saved Optimaval preferences for new and resumed execution.
            if command is not None:  # Require the exact currently pending review identifier.
                validate_review(command, thread)  # Reject stale decisions without accepting a new run.
            elif pending_reviews(thread["interrupts"]):  # Native cancellation also uses interrupted status without an approval.
                raise Auth.exceptions.HTTPException(status_code=409, detail="Review the pending action before sending another message.")  # Preserve the interrupted run's settings.
            options["context"] = {**(options.get("context") or {}), "thinking_mode": thread["metadata"].get("thinking_mode", "off")}  # The saved preference is authoritative and cannot change during review.
    if ctx.action in {"create", "create_run"}:  # Tag resources when accepting new work.
        value.setdefault("metadata", {})["owner"] = ctx.user.identity  # Overwrite client-authored ownership metadata.
    return {"owner": ctx.user.identity}  # Apply the same ownership filter to reads, searches, deletion, and runs.


@auth.on.assistants.read  # Let authenticated users inspect either registered graph.
@auth.on.assistants.search  # Let authenticated users discover both default assistants.
async def read_assistants(ctx: Auth.types.AuthContext, value: dict[str, Any]) -> bool:  # Assistant creation and mutation remain denied.
    if ctx.action == "read":  # Do not expose stale persisted assistants for a removed graph.
        from langgraph_runtime.database import connect  # Read runtime-owned assistant metadata.
        from langgraph_runtime_pg.models import AssistantRow  # Keep implementation ownership within the agent package.
        async with connect() as connection:  # Borrow the initialized conversation session.
            assistant: Any = await connection.session.get(AssistantRow, value["assistant_id"])  # Resolve the native identifier.
        if assistant is None or assistant.graph_id != GRAPH_MODES["secure"]:  # Retired registrations remain inaccessible.
            raise Auth.exceptions.HTTPException(status_code=404, detail="Assistant not found.")  # Preserve old data without exposing a runnable agent.
    return True  # Only the registered protected agent is available.
