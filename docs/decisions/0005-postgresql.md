# ADR 0005: PostgreSQL as the only data store

- Status: Proposed (implemented in M1; awaiting owner review)
- Date: 2026-12-25

## Context
Consent, provenance, isolation, and authoritative deletion need transactions and constraints. The architecture allows one relational database and no extra stores without a reason.

## Options
1. **PostgreSQL:** strong constraints, row-level security, full-text and vector search (`pgvector`) in the same store, available from many hosts.
2. **SQLite:** cheapest, but no row-level security and awkward for several processes.
3. **MySQL:** capable, but without built-in row-level security.

## Decision
PostgreSQL 17 through SQLAlchemy 2 and psycopg 3. Alembic owns every schema change. CI checks that migrations match the models and can be rolled back.

Keep embeddings, if they are ever needed, in PostgreSQL, so one transaction deletes a memory and everything derived from it. No Redis until a measured need appears.

M2 adds row-level security on private tables as a second barrier behind application authorization. The application must then use a database role that does not own the tables.

## Consequences
Local development needs PostgreSQL (`make database`). The standard schema and tooling keep hosting portable.

## Revisit when
Measured load, isolation, or residency requirements exceed one database.
