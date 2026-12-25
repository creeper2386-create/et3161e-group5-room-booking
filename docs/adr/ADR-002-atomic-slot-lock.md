# ADR-002: Separate `RoomRequest` vs `RoomAllocation` with `active_slot_key` Unique Lock

- **Status**: Accepted
- **Date**: 2026-12-25
- **Context**: Under `KHĐTKT.QT.13` Online Appendix (`BR-09`), one request can span 1–3 days, and under `BR-07`, a single shift can be released via No-Show or swapped (`UC-13`) while other shifts stay valid. Simultaneously, `BR-04` and `NFR-02` require 0% double-bookings during concurrent officer approvals (`TC-07`).
- **Decision**: Keep `RoomRequest` (dossier) separate from `RoomAllocation` (per-shift slot lock) and add a nullable `UNIQUE` column `active_slot_key` formatted as `"{room_id}|{alloc_date}|{usage_shift}"` while `alloc_status ∈ {CONFIRMED, READY_FOR_HANDOVER, IN_USE}`. On `COMPLETED`, `NO_SHOW_RELEASED`, or `CANCELLED_REVOKED`, `active_slot_key` is set to `NULL`.
- **Consequences**: Both SQLite and PostgreSQL treat multiple `NULL` values as distinct, guaranteeing atomic concurrency safety without partial-index dialect lock-in while allowing immediate room reuse after No-Show or cancellation.
