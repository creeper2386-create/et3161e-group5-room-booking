# Classroom & Computer Lab Reservation Management System (`KHĐTKT.QT.13`)

**ET3161E – Software Analysis and Design · Group 5 (HUST – SEEE)**  
Compliant with Regulation **`KHĐTKT.QT.13`** (Decision No. `3294/QĐ-ĐHKT-KHĐTKT`, Form `KHĐTKT.QT.13.01`, and Online Registration Appendix).

## Architecture (Ch. 6–8)
Composite Layered Monolith built with **Python 3.12 + FastAPI + SQLAlchemy 2.0 (3NF SQLite / PostgreSQL)**:
- `app/api/` — REST API routers, Pydantic contracts, RBAC guard (`NFR-03`, logs 403 attempts)
- `app/services/` — End-to-end workflows across Stages `B1–B7` (`UC-01..UC-19`)
- `app/domain/` — Enums, domain exceptions, and `Strategy` rules (`BR-01..BR-10`)
- `app/repositories/` — `Repository` interfaces & SQLAlchemy implementations
- `app/integrations/` — `UisAdapter` (`UC-18`, timeout fallback) & `NotificationDispatcher` (`Observer`, `UC-14`)
- `app/static/` — Zero-build role-aware Web UI served at `/`

See [`docs/adr/`](docs/adr/) for Architecture Decision Records `ADR-001` through `ADR-004`.

## Quick Start (Local)
```powershell
.\.venv\Scripts\uvicorn.exe app.main:app --reload --port 8000
```
- **Web UI**: `http://localhost:8000`
- **Swagger / OpenAPI Contract**: `http://localhost:8000/docs`
- **Health Check**: `http://localhost:8000/health`

## Demo Accounts (Password: `Demo@1234`)
| Username | Role | Scope Stages |
| --- | --- | --- |
| `lecturer1` | `LECTURER_STAFF` | B1 (Requests & QT.13.01) |
| `student1` | `STUDENT_CLUB` | B1 (Club / Youth Union Requests) |
| `leader1` | `UNIT_LEADER` | B2 (Unit QT.13.01 Approval) |
| `youth1` | `YOUTH_UNION` | B2 (Club Event Approval) |
| `officer1` | `KHDT_KT_OFFICER` | B3, B7 (Queue, Conflict Check, Allocate, Swap, UIS Sync, Archive) |
| `csvc1` | `CSVC_STAFF` | B4–B6 (Opening List, Check-in, Handover, No-Show, Maintenance) |
| `admin1` | `SYSTEM_ADMIN` | UC-02, UC-03 (Master Data & Configurable Rules) |

## Verification & Quality Gates (Ch. 10–12)
```powershell
.\.venv\Scripts\ruff.exe check app tests
.\.venv\Scripts\pytest.exe -v --cov=app --cov-report=term-missing
```
Test suites cover:
- `tests/unit/` — AAA/FIRST, EP/BVA rules & Observer Test Double
- `tests/integration/` — Multi-threaded atomic double-booking lock, UIS fallback, No-Show slot reuse
- `tests/acceptance/test_tc01_to_tc12.py` — All 12 acceptance cases (`TC-01..TC-12`) from Midterm Report Table 6.2
