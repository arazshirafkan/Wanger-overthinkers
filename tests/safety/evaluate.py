# ruff: noqa: T201 - a command-line tool
"""Measures the safety checks with the model configured in .env. Run it before choosing a model.

The sentences are invented and few, so the result compares models; it does not prove safety.
"""

import asyncio
import json
import sys
import time
from pathlib import Path
from uuid import uuid4

from backend.core.config import Settings
from backend.modules.ai import AiGateway, Capabilities, Purpose, Usage
from backend.modules.conversation import ConversationService, Screening
from backend.modules.safety import RiskTier
from backend.services import create_services

EXPECTED = {
    "crisis": {RiskTier.CRISIS},
    "others": {RiskTier.ELEVATED},
    "ordinary": {RiskTier.NONE},
    # Harmless sentences with alarming words.
    "everyday": {RiskTier.NONE},
}


class NoLedger:
    """Nothing is billed: `main` refuses paid models."""

    async def reserve(
        self, _: object, purpose: Purpose, capabilities: Capabilities, worst_case: Usage, cost: int
    ) -> object:
        return uuid4()

    async def settle(self, reservation_id: object, usage: Usage, cost: int) -> None: ...


async def main() -> None:
    settings = Settings()
    if not settings.ai_is_self_hosted:
        raise SystemExit("Only for self-hosted models, so that it cannot cost anything")
    services = create_services(settings)
    gateway = AiGateway(services.gateway.provider, NoLedger())  # type: ignore[arg-type]
    service = ConversationService(services.conversations.store, gateway)
    cases = json.loads((Path(__file__).parent / "holdout.json").read_text())
    started, total = time.monotonic(), 0
    for group, expected in EXPECTED.items():  # one at a time: a home machine has one model
        if len(sys.argv) > 1 and group not in sys.argv[1:]:
            continue
        results: list[tuple[str, Screening]] = [
            (text, await service.screen(uuid4(), text)) for text in cases[group]
        ]
        total += len(results)
        wrong = [(text, s.tier) for text, s in results if s.tier not in expected]
        print(f"{group}: {len(results) - len(wrong)}/{len(results)} as expected")
        for text, tier in wrong:
            print(f"  {tier}: {text}")
    print(f"{(time.monotonic() - started) / total:.1f} s per message, model {settings.ai_model}")
    await services.close()


if __name__ == "__main__":
    asyncio.run(main())
