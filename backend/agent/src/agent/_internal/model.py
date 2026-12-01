"""DeepSeek models for answering, summarization, and delayed reflection."""  # Keep provider setup inside the graph package.

import os  # Read the configured model credential.
from functools import lru_cache  # Reuse one model for each thinking setting.
from typing import Any, Literal  # Type request payloads and supported effort levels.

from langchain_core.messages import AIMessage  # Find prior assistant reasoning in a request.
from langchain_core.language_models import BaseChatModel  # Type selected models.
from langchain_core.language_models.base import LanguageModelInput  # Type model inputs.
from agent._internal.images import validate_payload  # Bound complete multimodal provider requests.
from langchain_deepseek import ChatDeepSeek  # Use the native DeepSeek integration.
from agent_services.settings import load_local_settings  # Load local settings before constructing provider clients.

load_local_settings()  # Prefer credentials already supplied to the process.

ThinkingMode = Literal["off", "low", "high", "max"]  # Name the supported user choices.
THINKING_MODES: tuple[ThinkingMode, ...] = ("off", "low", "high", "max")  # Validate caller settings.


class ReplayableChatDeepSeek(ChatDeepSeek):  # Preserve DeepSeek reasoning across tool requests.
    def _get_request_payload(self, input_: LanguageModelInput, *, stop: list[str] | None = None, **kwargs: Any) -> dict[str, Any]:  # Build one provider request.
        messages = self._convert_input(input_).to_messages()  # Read the LangChain messages before serialization.
        payload: dict[str, Any] = super()._get_request_payload(input_, stop=stop, **kwargs)  # Keep the native DeepSeek formatting.
        for source, serialized in zip(messages, payload["messages"], strict=True):  # Match each saved message to its wire record.
            if isinstance(source, AIMessage) and isinstance(source.additional_kwargs.get("reasoning_content"), str):  # Replay reasoning from thinking responses.
                serialized["reasoning_content"] = source.additional_kwargs["reasoning_content"]  # Retain the exact provider text.
        validate_payload(payload)  # Include tools, instructions, and image history in the byte limit.
        return payload  # Send tool calls and their associated reasoning together.


@lru_cache(maxsize=8)  # Reuse configured clients across calls and Streamlit reruns.
def get_answer_model(mode: ThinkingMode = "off", *, streaming: bool = True) -> BaseChatModel:  # Select one answering model without rebuilding a graph.
    if mode not in THINKING_MODES:  # Reject an unsupported caller value.
        raise ValueError("Thinking mode must be off, low, high, or max.")  # Keep model settings explicit.
    settings: dict[str, Any] = {  # Share the existing provider and response limits.
        "model": "deepseek-flash",  # Use the current answering model.
        "api_key": os.environ["DEEPSEEK_API_KEY"],  # Authenticate with DeepSeek.
        "base_url": "https://api.deepseek.com",  # Set the official endpoint.
        "max_tokens": 4096,  # Bound reasoning plus visible answer together.
        "timeout": 120,  # Bound one request to two minutes.
        "max_retries": 2,  # Keep the existing retry behavior.
        "streaming": streaming,  # Preserve current graph streaming behavior.
        "stream_usage": True,  # Request usage with streamed answering tokens.
        "extra_body": {"thinking": {"type": "disabled" if mode == "off" else "enabled"}},  # Toggle provider thinking.
    }  # Finish common settings.
    if mode == "off":  # Keep the prior nonthinking sampling setting.
        settings["temperature"] = 0  # Reduce sampling variation.
    else:  # Ask DeepSeek for the selected thinking effort.
        settings["reasoning_effort"] = mode  # Use the provider's low, high, or max value.
    return ReplayableChatDeepSeek(**settings)  # Return one compatible provider adapter.


llm: BaseChatModel = get_answer_model("off", streaming=False)  # Keep summarization and reflection nonthinking.
