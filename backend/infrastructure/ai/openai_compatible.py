"""Any server with an OpenAI-style chat endpoint: Ollama, llama.cpp, vLLM, or hosted ones."""

import json
from collections.abc import AsyncIterator, Sequence

import httpx2

from backend.modules.ai import Capabilities, ChatMessage, ProviderError, TextDelta, Usage


class OpenAiCompatibleProvider:
    def __init__(
        self,
        client: httpx2.AsyncClient,
        *,
        base_url: str,
        model: str,
        api_key: str | None,
        reasoning_effort: str | None = None,
    ) -> None:
        self.capabilities = Capabilities("openai_compatible", model, is_language_model=True)
        self._client = client
        # Not every server knows this parameter, so it is sent only when configured.
        self._extra = {"reasoning_effort": reasoning_effort} if reasoning_effort else {}
        self._url = f"{base_url.rstrip('/')}/chat/completions"
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}

    async def stream(
        self, messages: Sequence[ChatMessage], max_output_tokens: int, temperature: float
    ) -> AsyncIterator[TextDelta | Usage]:
        body = {
            "model": self.capabilities.model,
            "messages": [{"role": m.role, "content": m.content} for m in messages],
            "max_tokens": max_output_tokens,
            "temperature": temperature,
            "stream": True,
            "stream_options": {"include_usage": True},
            **self._extra,
        }
        finished = False
        try:
            async with self._client.stream(
                "POST", self._url, json=body, headers=self._headers
            ) as response:
                if response.status_code != 200:
                    raise ProviderError(f"HTTP {response.status_code}")
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if data == "[DONE]":
                        finished = True
                        break
                    chunk = json.loads(data)
                    if "error" in chunk:
                        raise ProviderError("The provider reported an error")
                    for choice in chunk.get("choices") or []:
                        if text := (choice.get("delta") or {}).get("content"):
                            yield TextDelta(text)
                    if usage := chunk.get("usage"):
                        yield Usage(usage["prompt_tokens"], usage["completion_tokens"])
        except (httpx2.HTTPError, ValueError, KeyError, TypeError, AttributeError) as error:
            # `from None`: the original error can quote the response, i.e. private content.
            raise ProviderError(type(error).__name__) from None
        if not finished:
            raise ProviderError("The reply was cut off")
