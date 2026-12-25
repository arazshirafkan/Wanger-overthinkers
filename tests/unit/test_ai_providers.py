"""Contract tests: every adapter behaves the same towards the gateway."""

import asyncio
import json

import httpx2
import pytest

from backend.infrastructure.ai.demo import DemoProvider
from backend.infrastructure.ai.openai_compatible import OpenAiCompatibleProvider
from backend.modules.ai import AiProvider, ChatMessage, ProviderError, TextDelta, Usage

MESSAGES = [ChatMessage("system", "be kind"), ChatMessage("user", "hello")]
GOOD = (
    'data: {"choices":[{"delta":{"role":"assistant"}}]}\n\n'
    'data: {"choices":[{"delta":{"content":"Hel"}}]}\n\n'
    'data: {"choices":[{"delta":{"content":"lo"}}]}\n\n'
    'data: {"choices":[],"usage":{"prompt_tokens":7,"completion_tokens":2}}\n\n'
    "data: [DONE]\n\n"
)


def collect(provider: AiProvider) -> list[TextDelta | Usage]:
    async def run() -> list[TextDelta | Usage]:
        return [event async for event in provider.stream(MESSAGES, 50, 0.2)]

    return asyncio.run(run())


def compatible(status: int, body: str, seen: list[httpx2.Request] | None = None) -> AiProvider:
    def answer(request: httpx2.Request) -> httpx2.Response:
        if seen is not None:
            seen.append(request)
        return httpx2.Response(status, text=body)

    client = httpx2.AsyncClient(transport=httpx2.MockTransport(answer))
    return OpenAiCompatibleProvider(
        client, base_url="http://localhost:11434/v1/", model="m", api_key="k"
    )


@pytest.mark.parametrize("provider", [DemoProvider(), compatible(200, GOOD)])
def test_text_then_usage(provider: AiProvider) -> None:
    events = collect(provider)
    assert "".join(e.text for e in events if isinstance(e, TextDelta)).strip()
    assert isinstance(events[-1], Usage)


def test_request_format() -> None:
    seen: list[httpx2.Request] = []
    events = collect(compatible(200, GOOD, seen))
    assert events == [TextDelta("Hel"), TextDelta("lo"), Usage(7, 2)]
    assert str(seen[0].url) == "http://localhost:11434/v1/chat/completions"
    assert seen[0].headers["authorization"] == "Bearer k"
    body = json.loads(seen[0].content)
    assert (body["model"], body["max_tokens"], body["stream"]) == ("m", 50, True)
    assert body["temperature"] == 0.2
    assert body["messages"][1] == {"role": "user", "content": "hello"}


@pytest.mark.parametrize(
    ("status", "body"),
    [
        (500, "private text"),
        (200, GOOD.replace("data: [DONE]", "")),
        (200, "data: private text\n\n"),
        (200, 'data: {"error":{"message":"private text"}}\n\n'),
        (200, "data: 5\n\n"),
    ],
)
def test_failures_are_uniform_and_do_not_quote_content(status: int, body: str) -> None:
    with pytest.raises(ProviderError) as error:
        collect(compatible(status, body))
    assert "private" not in str(error.value)
    assert error.value.__cause__ is None
