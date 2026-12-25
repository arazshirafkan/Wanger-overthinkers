# ADR 0008: Free by default, with a hard spending stop

- Status: Accepted (2026-12-25)
- Date: 2026-12-25

## Context
The owner requires that everything is free. Free tiers of hosted models often allow training on the input, which conflicts with this product's privacy promise.

## Decision
- The default provider is `demo`: scripted questions, offline, clearly labelled as not a language model.
- The real option is one adapter for OpenAI-style endpoints. It works with self-hosted servers such as Ollama, llama.cpp and vLLM, and with hosted ones.
- Every call reserves its worst-case cost first, under a lock. If that would exceed `AI_MONTHLY_BUDGET_USD` (default 0), no call is made. Unfinished calls keep the worst case on the books.
- A hosted provider must have prices configured. An unknown price is an error, not zero.
- Crisis replies and help lines never depend on the provider or the budget.
- Do not use a free hosted tier with real conversations unless its terms rule out training on them.

## Consequences
Quality depends on the operator's hardware. The spending stop trusts the configured prices, so also set a limit at any paid provider.

**Trial on 2026-12-25** with Ollama and `gemma3:4b` on 4 CPU cores, a handful of Persian messages, not an evaluation: chat, suggestions and usage accounting worked; first words after about 7 seconds. At the default temperature one Persian reply opened rudely and another confirmed the user's assumption as fact, so the adapter now uses 0.3. Suggestions were usable but partly wrong. A model this small is fine for trying things out; choose and evaluate a stronger one for Persian before real users.

**Second trial, same day,** with `gemma4:e4b`: Persian replies were clear and kept facts apart from guesses. With both safety checks a reply took 30 to 55 seconds on 4 CPU cores. It is now the documented model; measurements are in the [safety workflow](../safety/safety-workflow.md).

## Revisit when
There is income, or a budget the owner approves.
