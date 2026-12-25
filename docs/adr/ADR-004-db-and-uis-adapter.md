# ADR-004: 3NF SQLite Default + PostgreSQL-Ready Schema & UIS Adapter

- **Status**: Accepted
- **Date**: 2026-12-25
- **Context**: Group members need zero-setup local demos during the final defense, while production deployments require PostgreSQL and resilience against temporary UIS timeouts (Table 4.6 E2).
- **Decision**: Use SQLAlchemy 2.0 with portable 3NF DDL (`PK`, `FK`, `CHECK`, `UNIQUE`, Indexes), SQLite WAL mode as the local default, PostgreSQL 16 in `docker-compose.yml`, and `UisAdapter` reading a timestamped `uis_schedules` cache with `fallback_used` visibility.
- **Consequences**: Seamless local demo with a single command (`uvicorn app.main:app`), clean container parity, and non-intrusive UIS integration (`CS-03`).
