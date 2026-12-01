from collections.abc import Callable, Sequence  # Type handlers and the middleware's tools.
from typing import Any, Literal  # Type state updates and the two application roles.

from langchain.agents.middleware import AgentMiddleware, AgentState, ModelRequest, ModelResponse  # Use the agent middleware API.
from langchain_core.tools import BaseTool  # Type tools registered by this middleware.
from langchain_core.messages import BaseMessage, ToolMessage  # Type model and tool messages.
from langchain.tools.tool_node import ToolCallRequest  # Type a pending tool call.
from langgraph.runtime import Runtime  # Access execution context in node hooks.
from langgraph.types import Command  # Allow tool handlers to return graph commands.
from .tools import AddNumbersTool, AddNumbersWithRuntimeTool  # Import the two class-based tools.

class CustomAgentState(AgentState):  # Extend the built-in base AgentState class, which only contain 3 key-value pairs ("messages", "jump_to", and "structured_response")
    #you can delete the 1 custom key-value pairs here and add your own key-value pairs to the state schema for the custom middleware that you want to implement.
    role: Literal["customer", "seller"]  # example custom key-value pair.


class CustomMiddlewareTemplate(AgentMiddleware[CustomAgentState]):  # Group related hooks in one middleware.
    state_schema = CustomAgentState  # Use this exact attribute name to register the custom state fields.
    tools: Sequence[BaseTool] = (AddNumbersTool(), AddNumbersWithRuntimeTool())  # Register one instance of each tool.
    def before_agent(self, state: CustomAgentState, runtime: Runtime) -> dict[str, Any] | None:  # Run once before the agent starts.
        print(f"[1] Agent started for role: {state['role']}")  # Show the role in agent state.
        return None  # No state update.

    def before_model(self, state: CustomAgentState, runtime: Runtime) -> dict[str, Any] | None:  # Run before every model call.
        print("[2] Before model call")  # Record model preparation.
        return None  # No state update.

    def wrap_model_call(self, request: ModelRequest, handler: Callable[[ModelRequest], ModelResponse]) -> ModelResponse:  # Wrap each model call.
        print("[3] Model execution started")  # Record model dispatch.
        response: ModelResponse = handler(request)  # Execute the model.
        print("[3] Model execution finished")  # Record model completion.
        return response  # Return the model result.

    def after_model(self, state: CustomAgentState, runtime: Runtime) -> dict[str, Any] | None:  # Run after every model response.
        message: BaseMessage = state["messages"][-1]  # Read the latest response from state.
        print(f"[4] Model response type: {message.type}")  # Inspect the model response.
        return None  # No state update.

    def wrap_tool_call(self, request: ToolCallRequest, handler: Callable[[ToolCallRequest], ToolMessage | Command[Any]]) -> ToolMessage | Command[Any]:  # Wrap each tool call.
        name: str = request.tool_call["name"]  # Read the requested tool name.
        args: dict[str, Any] = request.tool_call["args"]  # Read the tool parameters.
        print(f"[5] Requested tool: {name}; a={args['a']}, b={args['b']}")  # Show the inputs shared by both example tools.
        result: ToolMessage | Command[Any] = handler(request)  # Execute the tool.
        print("[5] Tool execution completed")  # Record tool completion.
        return result  # Return the tool outcome.

    def after_agent(self, state: CustomAgentState, runtime: Runtime) -> dict[str, Any] | None:  # Run once after the agent finishes.
        print("[6] Agent completed")  # Record normal completion.
        return None  # No state update.

## note that the 2 hooks before_model and after_model have optional decorator @hook_config(can_jump_to=["end"]),
# which terminates the agent loop (llm --> tool --> llm --> tool -->...) if your own defined action budget reaches threshold for an invocation.
