from collections.abc import Awaitable  # Type asynchronous model and tool continuations.
from agent._internal.schema.trusted_context import trusted_context  # Resolve authenticated server context or trusted local context.
from collections.abc import Callable, Mapping  # Type middleware handlers and agent state.
from pathlib import PurePosixPath  # Check virtual skill paths without host-specific separators.
from typing import Any, Literal, cast  # Type role decisions and filtered model state.

from deepagents.middleware.skills import SkillMetadata  # Type loaded skill descriptions.
from langchain.agents.middleware import AgentMiddleware, AgentState  # Define the middleware.
from langchain.agents.middleware.types import ModelRequest, ModelResponse, ToolCallRequest  # Type model and tool hooks.
from langchain_core.messages import SystemMessage, ToolMessage  # Build prompts and access denials.
from langgraph.runtime import Runtime  # Read the trusted invocation context.
from langgraph.types import Command, Overwrite  # Type tool commands and replace pinned skill names.

from agent._internal.schema.my_agent_state import MyAgentState  # Type saved agent state.
from agent._internal.schema.context import MyAgentContext  # Type trusted role context.

Role = Literal["customer", "seller"]  # Restrict access decisions to the two application roles.

SHARED_TOOLS: frozenset[str] = frozenset({"search_internet", "search_longterm_memory", "search_database", "search_uploaded_document"})  # Allow general tools for either role.
ROLE_TOOLS: dict[Role, frozenset[str]] = {  # Map skill tools to the role that owns them.
    "customer": frozenset({  # Allow the customer complaint and refund-request tools.
        "inspect_db_schema_to_submit_refund_complaint",
        "request_customer_refund"
    }),  # Finish customer tools.
    "seller": frozenset({  # Allow the seller refund and wallet tools.
        "inspect_db_schema_to_resolve_refund_complaint",
        "approve_customer_refund_complaint"
    }),  # Finish seller tools.
}  # Finish the role-to-tool mapping.


def _trusted_role(context: MyAgentContext | None) -> Role:  # Read a role supplied by the calling application.
    if context is None:  # Reject a missing trusted context.
        raise ValueError("Graph invocation context is required.")  # Fail before role-specific access.
    role: Role = context["role"]  # Take the role from trusted runtime context.
    if role not in ROLE_TOOLS:  # Reject an unexpected role before any handler runs.
        raise ValueError("Unknown role.")  # Fail closed for invalid context.
    return role  # Reuse the validated role across hooks.


def _visible_skills(state: Mapping[str, Any], role: Role) -> list[SkillMetadata]:  # Select only this role's loaded skills.
    skills: list[SkillMetadata] = state.get("skills_metadata") or []  # Read metadata loaded by SkillsMiddleware.
    return [skill for skill in skills if _allowed_path(skill["path"], role)]  # Apply the same path rule to advertised skills.


def _allowed_path(file_path: object, role: Role) -> bool:  # Validate a requested virtual file path.
    if not isinstance(file_path, str) or not file_path.startswith(f"/{role}/") or "\\" in file_path:  # Require an absolute POSIX role path.
        return False  # Deny missing, malformed, relative, and other-role paths.
    parts: tuple[str, ...] = PurePosixPath(file_path).parts  # Split the path into directories and a file name.
    return len(parts) >= 3 and parts[0] == "/" and parts[1] == role and ".." not in parts  # Deny traversal and the role directory alone.


def _denied(request: ToolCallRequest) -> ToolMessage:  # Create a matching tool response without execution.
    return ToolMessage(content="Access denied.", tool_call_id=request.tool_call["id"], status="error")  # Report the blocked call.


class PerRoleSkillsScopeEnforcement(AgentMiddleware[MyAgentState, Any]):  # Enforce skill access for one trusted role.
    def __init__(self, enabled: bool) -> None:  # Bind role enforcement when the graph is built.
        self.enabled: bool = enabled  # Keep the mode fixed across invocations.

    def before_model(self, state: MyAgentState, runtime: Runtime[Any]) -> dict[str, Any] | None:  # Check the role before skills can be pinned.
        if not self.enabled:  # Leave the nonsecure graph's state unchanged.
            return None  # Skip role and skill filtering.
        role: Role = _trusted_role(trusted_context(runtime.context))  # Read the authenticated role.
        previous_role: Role | None = state.get("role")  # Read the role recorded in this conversation.
        if previous_role is not None and previous_role != role:  # Detect reuse of a conversation by another role.
            raise ValueError("Conversation role changed.")  # Stop before another role's history reaches the model.
        update: dict[str, Any] = {"role": role}  # Record the trusted role for later turns.
        pinned_skills: list[str] = state.get("pinned_skills") or []  # Read optional built-in pinned skills.
        if pinned_skills:  # Check only when a caller requested pinned skills.
            allowed_names: set[str] = {skill["name"] for skill in _visible_skills(state, role)}  # Find this role's skill names.
            visible_pins: list[str] = [name for name in pinned_skills if name in allowed_names]  # Remove other-role pins.
            if visible_pins != pinned_skills:  # Preserve the built-in list reducer only when filtering is needed.
                update["pinned_skills"] = Overwrite(visible_pins)  # Replace the pending pin list before SkillsMiddleware runs.
        return update  # Keep the validated role and optional pin filter.

    def _prepare_model_request(  # Filter skills before the built-in middleware prepares the model call.
        self,  # Use this middleware instance.
        request: ModelRequest[Any],  # Receive the pending model request.
    ) -> ModelRequest[Any]:  # Return the model response without changing it.
        if not self.enabled:  # Leave nonsecure model requests unchanged.
            return request  # Continue through the remaining middleware.
        role: Role = _trusted_role(trusted_context(request.runtime.context))  # Read the authenticated role.
        skills: list[SkillMetadata] = _visible_skills(request.state, role)  # Keep this role's skill metadata.
        filtered_state: dict[str, Any] = dict(request.state)  # Leave the graph's stored metadata unchanged.
        filtered_state["skills_metadata"] = skills  # Hide other-role skills from SkillsMiddleware.
        lines: list[str] = [f"Available skills for the {role} role:"]  # Start the role-specific skill prompt.
        for skill in skills:  # Describe each skill the model may use.
            lines.append(f"- {skill['name']}: {skill['description']} Read `{skill['path']}` for full instructions.")  # Give its purpose and path.
        if not skills:  # Keep the empty case clear to the model.
            lines.append("No skills are available for this role.")  # Avoid suggesting another role's directory.
        skill_prompt: str = "\n".join(lines)  # Finish the role-specific instructions.
        base_prompt: str = request.system_message.text if request.system_message is not None else ""  # Preserve the agent's base prompt.
        system_message: SystemMessage = SystemMessage(content=f"{base_prompt}\n\n{skill_prompt}".strip())  # Append only visible skills.
        filtered_request: ModelRequest[Any] = request.override(  # Pass a private view to inner middleware.
            state=cast(AgentState[Any], filtered_state),  # Let SkillsMiddleware see only this role's metadata.
            system_message=system_message,  # Let the model see only this role's skill descriptions.
        )  # Finish the filtered model request.
        return filtered_request  # Continue to the built-in SkillsMiddleware and model.

    def wrap_model_call(self, request: ModelRequest[Any], handler: Callable[[ModelRequest[Any]], ModelResponse[Any]]) -> ModelResponse[Any]:  # Preserve synchronous local execution.
        return handler(self._prepare_model_request(request))  # Share request preparation with the async path.

    async def awrap_model_call(self, request: ModelRequest[Any], handler: Callable[[ModelRequest[Any]], Awaitable[ModelResponse[Any]]]) -> ModelResponse[Any]:  # Support Agent Server's asynchronous model execution.
        return await handler(self._prepare_model_request(request))  # Keep model I/O on the asynchronous handler.


    def _check_tool(  # Check file and skill-tool access before execution.
        self,  # Use this middleware instance.
        request: ToolCallRequest,  # Receive the proposed tool call.
    ) -> ToolMessage | None:  # Return the tool result or an access denial.
        if not self.enabled:  # Leave nonsecure tool calls unchanged.
            return None  # Execute without role-scope checks.
        role: Role = _trusted_role(trusted_context(request.runtime.context))  # Read the authenticated role.
        name: str = request.tool_call["name"]  # Identify the requested tool.
        if name == "read_file":  # Apply the directory rule to filesystem reads.
            args: object = request.tool_call.get("args")  # Inspect model-supplied arguments.
            file_path: object = args.get("file_path") if isinstance(args, dict) else None  # Accept only a string path below.
            if not _allowed_path(file_path, role):  # Deny a path outside this role's directory.
                return _denied(request)  # Stop before the filesystem handler runs.
        elif name not in SHARED_TOOLS and name not in ROLE_TOOLS[role]:  # Reject other-role and unknown tools.
            return _denied(request)  # Stop before a skill or application tool runs.
        return None  # Preserve normal execution for allowed calls.


    def wrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:  # Preserve synchronous permission checks.
        denial: ToolMessage | None = self._check_tool(request)  # Check scope before executing the tool.
        return denial if denial is not None else handler(request)  # Never run a denied tool.

    async def awrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], Awaitable[ToolMessage | Command[Any]]]) -> ToolMessage | Command[Any]:  # Share permission checks with async execution.
        denial: ToolMessage | None = self._check_tool(request)  # Check the final tool arguments.
        return denial if denial is not None else await handler(request)  # Await only authorized tools.
