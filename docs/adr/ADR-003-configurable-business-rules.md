# ADR-003: Configurable Business Rule Strategies (`BR-01..BR-10`)

- **Status**: Accepted
- **Date**: 2026-12-25
- **Context**: Administrative thresholds in `KHĐTKT.QT.13` (3 working days lead time, December cutoff, `-15/+20` min Check-in window, 365-day retention) may be revised by university policy.
- **Decision**: Isolate each rule into a stateless Strategy class in `app/domain/rules.py` parameterized by `RuleConfig` loaded from the `system_configs` database table (editable by `SYSTEM_ADMIN` via `UC-03`).
- **Consequences**: Zero code changes or redeployment when deadlines change, and deterministic, fast, DB-free unit testing using Boundary Value Analysis (BVA).
