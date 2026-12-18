# ADR 0003: Consent-aware, evidence-aware memory

- Status: Accepted
- Date: 2026-12-18

## Context
Memory is central, but inferences can be wrong and sensitive information needs special protection.

## Decision
Memory records include provenance, timestamp, confidence, scope, sensitivity, consent basis, and lifecycle state. Distinguish user statements, repeated observations, and model hypotheses. Sensitive long-term memory requires explicit consent. Deletion is authoritative; never silently recreate deleted content. Any suppression mechanism must not retain deleted sensitive content.

## Consequences
More complex than chat summarization. Consent, correction, export, deletion, and tenant isolation require end-to-end tests. Behavioral inference remains uncertain, not a diagnosis.
