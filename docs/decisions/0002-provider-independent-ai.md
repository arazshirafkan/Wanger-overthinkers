# ADR 0002: Provider-independent AI integration

- Status: Accepted
- Date: 2026-12-18

## Context
Initial versions use external AI providers; long-term plans include self-hosted models and Wanger infrastructure.

## Decision
Product modules call an internal AI gateway contract. Provider SDKs, credentials, request formats, and normalization stay behind adapters. Gateway owns routing, capability metadata, timeouts/retries, and usage accounting. Do not deploy it separately until justified.

## Consequences
Providers can be replaced without rewriting product logic. Adapters need contract tests and cost/latency monitoring. The contract must not hide meaningful model differences.
