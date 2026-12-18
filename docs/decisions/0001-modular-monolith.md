# ADR 0001: Start with a modular monolith

- Status: Accepted
- Date: 2026-12-18

## Context
The project is early, budget is near zero, and the team is small. Independent services would add deployment, networking, observability, and security overhead before there is a need.

## Decision
Build the first backend as a modular monolith with explicit module boundaries, internal interfaces, dependency rules, and tests. Keep clients thin. A logical module does not automatically deserve its own service.

## Consequences
Lower initial cost and simpler local development. Boundaries must be enforced by tests and review. Extract a module only when scaling, isolation, availability, or team ownership justifies it.
