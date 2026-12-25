"""Scripted guided reflection. Free, offline and deterministic; not a language model."""

import asyncio
from collections.abc import AsyncIterator, Sequence

from backend.modules.ai import Capabilities, ChatMessage, TextDelta, Usage

_STEPS = {
    "en": (
        "Let's slow this down. In one sentence, what is the thought that keeps coming back?",
        "Which part of that do you know for sure, and which part are you assuming?",
        "What else could explain it, even if it feels less likely?",
        "If a friend told you exactly this, what would you say to them?",
        "Which part of this can you influence, and which part has to stay uncertain for now?",
        "What is one small step, ten minutes or less, that you could take next?",
    ),
    "fa": (
        "بیایید کمی آهسته‌تر پیش برویم. فکری که مدام برمی‌گردد را در یک جمله بنویسید.",
        "کدام بخش آن را با اطمینان می‌دانید و کدام بخش را فرض کرده‌اید؟",
        "چه توضیح دیگری ممکن است وجود داشته باشد، حتی اگر کمتر محتمل به نظر برسد؟",
        "اگر دوستی دقیقاً همین را به شما می‌گفت، به او چه می‌گفتید؟",
        "روی کدام بخش می‌توانید اثر بگذارید و کدام بخش فعلاً باید نامعلوم بماند؟",
        "یک قدم کوچک، حداکثر ده دقیقه‌ای، که می‌توانید بعد از این بردارید چیست؟",
    ),
}


class DemoProvider:
    capabilities = Capabilities(provider="demo", model="guided-questions", is_language_model=False)

    async def stream(
        self, messages: Sequence[ChatMessage], max_output_tokens: int, temperature: float
    ) -> AsyncIterator[TextDelta | Usage]:
        last = messages[-1].content
        steps = _STEPS["fa" if any("\u0600" <= c <= "\u06ff" for c in last) else "en"]
        asked = sum(1 for m in messages if m.role == "assistant")
        for word in steps[asked % len(steps)].split(" "):
            yield TextDelta(word + " ")
            await asyncio.sleep(0)
        yield Usage(input_tokens=0, output_tokens=0)
