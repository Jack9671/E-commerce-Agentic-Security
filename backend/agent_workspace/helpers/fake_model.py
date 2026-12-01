"""Deterministic model used only by isolated backend checks."""  # Never expose this helper through production configuration.

from collections.abc import Sequence  # Type the tool registry.
from typing import Any  # Type provider-compatible callback arguments.
import time  # Keep one test run active long enough to disconnect its client.
from langchain_core.language_models import BaseChatModel  # Exercise real LangChain agent execution.
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, ToolMessage  # Script minimal tool interactions.
from langchain_core.outputs import ChatGeneration, ChatResult  # Return native model results.


class FakeModel(BaseChatModel):  # Provide deterministic answers without external services.
    profile: dict[str, Any] = {"max_input_tokens": 131072}  # Support the existing fraction-based summarizer.

    @property  # Identify the test implementation in local traces.
    def _llm_type(self) -> str:  # Satisfy the native chat-model interface.
        return "project-a-test-model"  # Never claim a live provider response.

    def bind_tools(self, tools: Sequence[Any], *, tool_choice: Any = None, **kwargs: Any) -> "FakeModel":  # Accept middleware-managed tool disclosure.
        return self  # Let the scripted response choose tools explicitly.

    def _generate(self, messages: list[BaseMessage], stop: list[str] | None = None, run_manager: Any = None, **kwargs: Any) -> ChatResult:  # Execute a tiny repeatable refund scenario.
        last_human: int = max((index for index, message in enumerate(messages) if isinstance(message, HumanMessage)), default=-1)  # Find the current turn.
        content: Any = messages[last_human].content if last_human >= 0 else ""  # Inspect actual native multimodal input.
        text: str = "\n".join(block.get("text", "") for block in content if isinstance(block, dict) and block.get("type") == "text") if isinstance(content, list) else str(content)  # Read the synthetic instruction.
        if text == "Remember this completed turn":  # Exercise disconnect while accepted work is still executing.
            time.sleep(0.3)  # Run inside the chat model's existing worker thread.
        if text == "Slow response":  # Let browser checks stop or detach from accepted work.
            time.sleep(2)  # Remain well inside the bounded test deadline.
        tools: list[ToolMessage] = [message for message in messages[last_human + 1:] if isinstance(message, ToolMessage)]  # Inspect tool results from this turn only.
        calls: list[dict[str, Any]] = []  # Answer normally unless this scenario requests an action.
        if text.startswith("search documents ") and not tools:  # Exercise the real role-aware retrieval tool.
            calls = [{"name": "search_uploaded_document", "args": {"query": text.removeprefix("search documents ")}, "id": f"search-{len(messages)}"}]  # Keep document visibility enforcement in production code.
        if text.startswith(("refund ", "approve ")):  # Script the existing two skill flows.
            approve: bool = text.startswith("approve ")  # Choose the seller or customer skill.
            if not tools:  # First disclose the relevant skill by reading its instructions.
                path: str = "/seller/resolve-refund-complaint/SKILL.md" if approve else "/customer/submit-refund-complaint/SKILL.md"  # Use real packaged skill paths.
                calls = [{"name": "read_file", "args": {"file_path": path}, "id": f"call-{len(messages)}"}]  # Exercise role scope and skills disclosure.
            elif tools[-1].name == "read_file":  # Call the now-disclosed business tool.
                identifier: int = int(text.split()[1])  # Use a synthetic order or complaint identifier.
                name: str = "approve_customer_refund_complaint" if approve else "request_customer_refund"  # Preserve actual production tool names.
                arguments: dict[str, Any] = {"complaint_id": identifier} if approve else {"order_id": identifier, "description": "Damaged test item"}  # Exclude actor identity from model arguments.
                calls = [{"name": name, "args": arguments, "id": f"call-{len(messages)}"}]  # Exercise review and shared service policies.
        answer: str = str(tools[-1].content) if tools and text.startswith("search documents ") else "Completed test response."  # Keep source citations visible in deterministic browser checks.
        if isinstance(content, list) and not calls and not tools:  # Verify image data survives Secure stream and redaction.
            from agent._internal.images import image_attachments  # Decode real fixtures at the provider boundary too.
            answer = f"Received {len(image_attachments(content))} verified image attachments."  # Never echo binary data.
        if text == "Long response":  # Exercise wrapping and scrolling through the real native stream.
            answer = "A styling idea for everyday comfort. " * 90 + "\n\n" + "LongReference" * 35 + "\n\n```text\n" + "Wide code sample " * 30 + "\n```"  # Include ordinary prose, an unbroken reference, and a wide code block.
        response: AIMessage = AIMessage(content=answer if not calls else "", tool_calls=calls, usage_metadata={"input_tokens": 1, "output_tokens": 1, "total_tokens": 2})  # Supply known usage for real accounting checks.
        return ChatResult(generations=[ChatGeneration(message=response)])  # Return a native chat-model result.
