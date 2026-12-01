"""The secure graph's shared PII detectors and middleware rules."""  # Describe the module.

from functools import partial  # Configure a byte-preserving stream transformer.
from langchain.agents.middleware.pii import _PIIStreamTransformer  # Extend the pinned stream redaction bridge.
import re  # Match phone and citizenship number formats.
from collections.abc import Callable  # Type the optional detector.
from typing import Any, cast  # Type the copied serialized messages.

from langchain.agents.middleware import PIIMiddleware  # Redact agent input, output, and tool results.
from langchain.agents.middleware.pii import PIIMatch, detect_credit_card, detect_email  # Reuse validated built-ins.
from langchain_core.messages import BaseMessage, messages_from_dict, messages_to_dict  # Safely copy complete conversation messages.

PHONE_PATTERN: re.Pattern[str] = re.compile(r"(?<!\w)(?:\+84[\s.-]?|0)[35789](?:[\s.-]?\d){8}(?!\w)|(?<!\w)\+(?:\d[\s.-]?){8,14}\d(?!\w)")  # Match Vietnamese mobiles and international numbers.
IDENTITY_PATTERN: re.Pattern[str] = re.compile(r"(?<!\d)\d{4}[\s-]?\d{4}[\s-]?\d{4}(?!\d)")  # Match 12-digit citizenship IDs.


def _pattern_matches(content: str, pattern: re.Pattern[str], kind: str) -> list[PIIMatch]:  # Convert regex hits to LangChain matches.
    return [PIIMatch(type=kind, value=match.group(), start=match.start(), end=match.end()) for match in pattern.finditer(content)]  # Preserve exact character ranges.


def detect_phone_number(content: str) -> list[PIIMatch]:  # Detect common phone formats.
    return _pattern_matches(content, PHONE_PATTERN, "phone_number")  # Return normalized matches.


def detect_vietnamese_citizenship_id(content: str) -> list[PIIMatch]:  # Detect current Vietnamese citizenship IDs.
    matches: list[PIIMatch] = _pattern_matches(content, IDENTITY_PATTERN, "vietnamese_citizenship_id")  # Find 12-digit candidates.
    return [match for match in matches if re.search(r"\d[\s-]?$", content[: match["start"]]) is None and re.match(r"^[\s-]?\d", content[match["end"] :]) is None]  # Exclude partial matches inside longer numbers.


def redact_text(content: str) -> str:  # Scrub text used by graph-owned background reflection.
    detectors = (detect_email, detect_credit_card, detect_phone_number, detect_vietnamese_citizenship_id)  # Use the same rules as middleware.
    redacted: str = content  # Preserve the caller's original text.
    for detector in detectors:  # Redact every configured type.
        matches: list[PIIMatch] = detector(redacted)  # Locate values in the current text.
        for match in sorted(matches, key=lambda item: item["start"], reverse=True):  # Keep earlier offsets valid.
            redacted = redacted[: match["start"]] + f"[REDACTED_{match['type'].upper()}]" + redacted[match["end"] :]  # Replace the matched value.
    return redacted  # Supply safe text for secure graph input.


def _redact_value(value: object) -> object:  # Redact nested message text and tool arguments.
    if isinstance(value, str) and value.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):  # Image bytes are not text.
        return value  # Preserve validated attachment data.
    if isinstance(value, str):  # Apply detectors to any string field.
        return redact_text(value)  # Replace identifiers in this value.
    if isinstance(value, list):  # Preserve ordered message content blocks.
        return [_redact_value(item) for item in value]  # Scrub each nested value.
    if isinstance(value, dict):  # Preserve message and tool-call field names.
        return {key: _redact_value(item) for key, item in value.items()}  # Scrub every nested field.
    return value  # Keep numbers, booleans, and null values intact.


def redact_messages(messages: list[BaseMessage]) -> list[BaseMessage]:  # Copy and scrub completed secure messages.
    serialized: list[dict[str, object]] = messages_to_dict(messages)  # Include tool calls and artifacts.
    redacted: object = _redact_value(serialized)  # Remove identifiers from all string fields.
    return messages_from_dict(cast(list[dict[str, Any]], redacted))  # Rebuild ordinary LangChain message objects.


class ImageSafePIITransformer(_PIIStreamTransformer):  # Preserve images on native values and message streams.
    def _redact_value(self, value: Any) -> Any:  # Keep recursive text and tool redaction intact.
        if isinstance(value, str) and value.startswith(("data:image/jpeg;base64,", "data:image/png;base64,", "data:image/webp;base64,")):  # Do not treat encoded pixels as personal text.
            return value  # Return identical bytes.
        return super()._redact_value(value)  # Scrub every other value normally.


class RedactPIIMiddleware(PIIMiddleware):  # Name the project's configured redaction middleware.
    """Use LangChain's PII hooks with the project's four detector rules."""  # Preserve the built-in behavior.

    def __init__(self, *, enabled: bool, pii_type: str, detector: Callable[[str], list[PIIMatch]] | None) -> None:  # Bind this rule to one graph.
        self.enabled: bool = enabled  # Expose the graph-owned mode for checks and tests.
        super().__init__(pii_type=pii_type, strategy="redact", detector=detector, apply_to_input=enabled, apply_to_output=enabled, apply_to_tool_results=enabled)  # Disable all hooks and stream redaction together.
        if enabled:  # Replace only the pinned transformer implementation.
            self.transformers = (partial(ImageSafePIITransformer, rule=self._resolved_rule),)  # Preserve images while retaining all text protections.


def create_pii_middlewares(*, enabled: bool) -> list[RedactPIIMiddleware]:  # Configure all four rules for one graph.
    return [  # Apply the same strategy at every agent surface.
        RedactPIIMiddleware(enabled=enabled, pii_type="email", detector=None),  # Handle email addresses.
        RedactPIIMiddleware(enabled=enabled, pii_type="credit_card", detector=None),  # Handle valid card numbers.
        RedactPIIMiddleware(enabled=enabled, pii_type="phone_number", detector=detect_phone_number),  # Handle phone numbers.
        RedactPIIMiddleware(enabled=enabled, pii_type="vietnamese_citizenship_id", detector=detect_vietnamese_citizenship_id),  # Handle citizenship IDs.
    ]  # Finish secure graph rules.
