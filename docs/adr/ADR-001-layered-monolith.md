# ADR-001: Composite Layered Monolith Architecture

- **Status**: Accepted
- **Date**: 2026-12-25
- **Context**: Group 5 (4 members) is delivering a university classroom and computer lab reservation system (`KHĐTKT.QT.13`) with strong transactional integrity (`BR-04`), multi-role RBAC (`NFR-03`), notification dispatch (`UC-14`), and KPI reporting (`UC-19`). Lecture Ch. 6 recommends avoiding premature microservices overhead for a small university team.
- **Decision**: Adopt a **Composite Layered Monolith** in Python/FastAPI with four clean layers:
  1. `app/api/` — Presentation/REST API boundary & RBAC guards
  2. `app/services/` — Application workflow orchestration (`B1–B7`)
  3. `app/domain/` — Enums, exceptions, and `Strategy` business rule classes
  4. `app/repositories/` + `app/db/` — `Repository` abstraction over 3NF SQLAlchemy ORM
  Plus `app/integrations/` (`Adapter` for UIS, `Observer` for multi-channel notifications).
- **Consequences**: Easy local demo & testing, ACID transactions across `RoomRequest` / `RoomAllocation` / `AuditLog`, clear separation of concerns aligned with SOLID, and straightforward migration seams if notification delivery or UIS sync is extracted later.
