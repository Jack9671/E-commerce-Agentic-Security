from langchain.tools import ToolRuntime  # Receive runtime information injected by LangChain.
from langchain_core.tools import BaseTool  # Define class-based tools.


class AddNumbersTool(BaseTool):  # Define a tool with two model-provided parameters.
    name: str = "add_numbers"  # Set the registered tool name.
    description: str = "Return the sum of two integers."  # Describe the tool to the model.

    def _run(self, a: int, b: int) -> int:  # Accept two integers from the model.
        return a + b  # Return their sum.


class AddNumbersWithRuntimeTool(BaseTool):  # Define a tool with two model parameters and an injected runtime.
    name: str = "add_numbers_with_runtime"  # Set the registered tool name.
    description: str = "Return the sum and its tool call ID."  # Describe the tool to the model.

    def _run(self, a: int, b: int, runtime: ToolRuntime) -> str:  # Receive model inputs and the injected runtime.
        total: int = a + b  # Calculate the sum.
        return f"{total} (tool call: {runtime.tool_call_id})"  # Include the injected call ID.

# The model sees the name, description, and parameter schema, but not the injected runtime.
# a tool can be a complied graph such as create_agent()
