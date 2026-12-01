"""Check inline images without real provider calls or database writes."""  # Use synthetic pixels only.
import base64  # Build the native inline representation.
import io  # Generate tiny in-memory files.
from typing import Any  # Type parameterized payloads.
import pytest  # Assert invalid-image boundaries.
from PIL import Image  # Generate valid, deterministic fixtures.
from langchain_core.messages import HumanMessage  # Exercise the real message representation.
from agent._internal import images  # Test production image validation.
from agent._internal.observability import display_records  # Test saved history conversion.
from agent._internal.custom_middlewares.redact_pii.redact_pii import redact_messages, create_pii_middlewares  # Preserve encoded bytes through Secure mode.


def picture(format: str = "PNG", size: tuple[int, int] = (32, 32)) -> str:  # Reuse a simple red-square image.
    output: io.BytesIO = io.BytesIO()  # Avoid filesystem artifacts.
    Image.new("RGB", size, "red").save(output, format=format)  # Use actual image bytes.
    mime: str = {"PNG": "png", "JPEG": "jpeg", "WEBP": "webp"}[format]  # Match standard MIME names.
    return f"data:image/{mime};base64," + base64.b64encode(output.getvalue()).decode()  # Produce native content.


def prompt(url: str, text: str = "Describe the picture") -> HumanMessage:  # Build one ordinary multimodal user turn.
    return HumanMessage(id="synthetic-image-message", content=[{"type": "text", "text": text}, {"type": "image_url", "image_url": {"url": url}}])  # Preserve the supported provider shape.


@pytest.mark.parametrize("format", ["PNG", "JPEG", "WEBP"])  # Cover all advertised formats.
def test_valid_formats_and_saved_history(format: str) -> None:  # Keep reopening and model input consistent.
    url: str = picture(format)  # Generate the same minimal example.
    message: HumanMessage = prompt(url)  # Include text with the picture.
    images.validate_messages([message])  # Require content validation.
    assert display_records([message], True)[0]["images"] == [{"url": url}]  # Persist owned image data alongside visible text.
    assert images.count_tokens_approximately([message]) >= 1024  # Reserve a conservative image-token estimate.


@pytest.mark.parametrize("url", ["https://example.com/photo.png", "data:image/png;base64,%%%%", "data:image/svg+xml;base64,PHN2Zz4=", "data:image/png;base64,", "data:image/png;base64,YmFk"])  # Never fetch external URLs or accept arbitrary data.
def test_invalid_images_fail_safely(url: str) -> None:  # Do not echo untrusted payloads.
    with pytest.raises(ValueError) as failure:  # Require a safe actionable validation error.
        images.validate_messages([prompt(url)])  # Exercise production validation.
    assert url not in str(failure.value)  # Keep input bytes out of errors.


def test_forged_format_dimensions_and_animation() -> None:  # Verify decoded content rather than extensions.
    with pytest.raises(ValueError):  # A PNG does not become a JPEG by changing its declared MIME.
        images.validate_image(picture().replace("image/png", "image/jpeg"))  # Attempt a forged format.
    with pytest.raises(ValueError):  # Enforce provider-compatible dimensions.
        images.validate_image(picture(size=(8193, 1)))  # Use a compressible but overwide image.
    stream: io.BytesIO = io.BytesIO()  # Build an animated PNG despite its accepted MIME.
    Image.new("RGB", (8, 8), "red").save(stream, format="PNG", save_all=True, append_images=[Image.new("RGB", (8, 8), "blue")])  # Generate two frames.
    with pytest.raises(ValueError):  # Animated files are outside this feature.
        images.validate_image("data:image/png;base64," + base64.b64encode(stream.getvalue()).decode())  # Check actual frame count.


def test_count_size_and_complete_request_limits(monkeypatch: Any) -> None:  # Cover independent resource boundaries.
    message: HumanMessage = HumanMessage(content=[{"type": "image_url", "image_url": {"url": picture()}}] * 5)  # Five individually valid images exceed one message.
    with pytest.raises(ValueError, match="4 images"):  # Require the visible count limit.
        images.validate_messages([message])  # Apply the same rule in either graph.
    monkeypatch.setattr(images, "MAX_IMAGE_BYTES", 2)  # Exercise the byte boundary without a giant fixture.
    with pytest.raises(ValueError, match="5 MiB"):  # Reject bytes before provider use.
        images.validate_image(picture())  # Use a real PNG.
    monkeypatch.setattr(images, "MAX_REQUEST_BYTES", 10)  # Bound the complete serialized payload.
    with pytest.raises(ValueError, match="Start a new conversation"):  # Do not silently delete earlier images.
        images.validate_payload({"messages": ["some longer history"]})  # Include history in the limit.


def test_secure_redaction_and_provider_serialization_preserve_bytes() -> None:  # Cover all three byte-sensitive transformations.
    from agent._internal.model import get_answer_model  # Use the actual pinned provider adapter without network I/O.
    url: str = picture()  # Reuse the red square.
    message: HumanMessage = prompt(url, "Email me at person@example.com")  # Redact nearby text only.
    redacted: HumanMessage = redact_messages([message])[0]  # Use reflection's recursive redaction.
    assert redacted.content[1]["image_url"]["url"] == url  # Never modify encoded pixels.
    assert "person@example.com" not in redacted.content[0]["text"]  # Retain text protection.
    rule: Any = create_pii_middlewares(enabled=True)[0]  # Exercise the native stream transformer too.
    transformer: Any = rule.transformers[0]()  # Use the pinned transformer's actual configuration.
    assert transformer._redact_value({"images": [{"url": url}]}) == {"images": [{"url": url}]}  # Preserve saved images on values streams.
    payload: dict[str, Any] = get_answer_model()._get_request_payload([message])  # Inspect actual DeepSeek serialization.
    assert payload["messages"][0]["content"][1]["image_url"]["url"] == url  # Native provider receives real image content.


def test_reflection_never_receives_image_bytes() -> None:  # Keep automatic memory text-focused.
    from agent._internal.custom_middlewares.long_term_memory.long_term_memory import _messages_for_reflection  # Exercise production filtering.
    url: str = picture()  # Reuse synthetic pixels.
    filtered: list[Any] = _messages_for_reflection([prompt(url)])  # Prepare reflection input.
    assert url not in str(filtered) and "Image attached" in str(filtered)  # Keep context without binary retention in memory.


@pytest.mark.parametrize("content", [[{"type": []}], [{"type": "image_url", "image_url": {"url": picture(), "detail": []}}], [{"type": "image_url", "image_url": {"url": picture(), "unexpected": True}}]])  # Keep malformed native blocks safe.
def test_malformed_image_block_shapes(content: Any) -> None:  # Reject metadata bypasses without provider calls.
    with pytest.raises(ValueError):  # Return a normalized client failure instead of a TypeError.
        images.validate_messages([HumanMessage(content=content)])  # Apply the actual message validator.
