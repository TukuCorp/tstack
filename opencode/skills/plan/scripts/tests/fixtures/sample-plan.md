---
title: "CSV export for monthly reports"
date: "2026-12-05"
status: "draft"
request: "Let finance download any monthly report as CSV from the report page"
plan_type: "multi-phase"
research_inputs:
  - "research/2026-12-01_csv-export.md"
---

# Plan: CSV export for monthly reports

## Objective
Finance staff can download any monthly report as a UTF-8 CSV from the report page, so they stop copying tables into Excel by hand before the 2027-01 close.

## Context Snapshot
- **Current state:** Reports render as HTML tables only (`app/reports/views.py`).
- **Desired state:** Each report page has a "Download CSV" link that streams the same rows as CSV.
- **Key repo surfaces:** `app/reports/views.py`, `app/reports/queries.py`, `app/reports/templates/report.html`, `tests/reports/`
- **Out of scope:** XLSX export, scheduled email delivery.

## System Sketch
Before: the view renders rows straight into a template. After: one query feeds both the HTML view and the CSV stream.

```mermaid
flowchart LR
  Q[queries.report_rows] --> V[views.report_page]
  Q --> C[views.report_csv]
  C --> W[csv_writer.stream_rows]
```

## Environment & Conventions
- **Stack:** Python 3.12, Django 5.1, uv (not pip)
- **Setup:** `uv sync`
- **Build / Run:** `uv run python manage.py runserver`
- **Test:** `uv run pytest` — single test: `uv run pytest tests/reports/test_csv.py::test_header_row` — checked by: `uv run pytest --collect-only -q` → 212 tests collected
- **Conventions & traps:** money is stored in integer cents; dates are UTC; snake_case module names; `ruff check .` must pass.
- **Repo map:**
  - `app/reports/` — report queries, views, templates
  - `tests/reports/` — pytest tests with the `report_db` fixture

## Research Inputs
- From `research/2026-12-01_csv-export.md`:
  - Excel opens UTF-8 CSV correctly only with a byte-order mark (BOM).
  - Reports top out at 40,000 rows, so streaming avoids a 30 MB response held in memory.

## Assumptions and Constraints
- **ASM-001:** Every report has a stable column order defined in `queries.REPORT_COLUMNS`.
- **ASM-002:** Delimiter for non-US users is unknown — **BINDING DEFAULT:** use a comma for everyone.
- **CON-001:** No new runtime dependencies; use the standard library `csv` module.
- **DEC-001:** Amounts are written as decimal dollars with 2 places (cents / 100), not raw cents.

## Phase Summary
| Phase | Goal | Dependencies | Primary outputs |
|---|---|---|---|
| PHASE-01 | Shared row query | None | `report_rows()` |
| PHASE-02 | CSV writer | None | `stream_rows()` |
| PHASE-03 | Download endpoint and link | PHASE-01, PHASE-02 | `/reports/<id>.csv` route |

## Detailed Phases

### PHASE-01 - Shared row query
**Goal**
Move the row-building logic out of the view so the HTML page and the CSV export read identical rows.

**Tasks**
- [ ] TASK-01-01: Write `tests/reports/test_queries.py` with the specs below; run `uv run pytest tests/reports/test_queries.py` and confirm it fails with `ImportError`.
- [ ] TASK-01-02: Add `report_rows()` to `app/reports/queries.py` and call it from `views.report_page`; confirm the tests pass.

**File Changes**
- `app/reports/queries.py` (modify): add `report_rows(report_id)`; leave `REPORT_COLUMNS` unchanged.
- `app/reports/views.py` (modify): replace the inline loop in `report_page` with `report_rows()`.
- `tests/reports/test_queries.py` (create): integration tests against the `report_db` fixture.

**Function Signatures**
- `report_rows(report_id: int) -> list[dict[str, object]]` — rows in `REPORT_COLUMNS` order, amounts in integer cents.

**Test Specs**
- **Level:** integration — the query runs against the real test database.
- `report_rows(7)` on the seeded `report_db` → 3 rows, first row `{"month": "2026-11", "amount_cents": 125000}`
- `report_rows(999)` (missing report) → raises `Report.DoesNotExist`

**Dependencies**
- None

**Exit Criteria**
- [ ] `uv run pytest tests/reports/test_queries.py` passes
- [ ] The report page renders the same table as before (compare `/reports/7` HTML before and after)

**Phase Risks**
- **RISK-01-01:** The view relies on ORM prefetching; keep `select_related("account")` inside `report_rows()`.

### PHASE-02 - CSV writer
**Goal**
Stream rows as CSV text with a BOM and dollar amounts.

**Tasks**
- [ ] TASK-02-01: Write `tests/reports/test_csv_writer.py` golden tests; confirm they fail.
- [ ] TASK-02-02: Implement `stream_rows()` in `app/reports/csv_writer.py`; confirm the tests pass.

**File Changes**
- `app/reports/csv_writer.py` (create): `stream_rows()` generator using `csv.writer`.
- `tests/reports/test_csv_writer.py` (create): golden tests with checked-in expected output.
- `tests/reports/fixtures/report7.csv` (create): expected CSV for report 7.

**Function Signatures**
- `stream_rows(rows: list[dict[str, object]], columns: list[str]) -> Iterator[str]` — yields the BOM plus header line first, then one CSV line per row.

**Test Specs**
- **Level:** golden — real rows from report 7, checked-in expected file.
- `stream_rows(rows_of_report_7, REPORT_COLUMNS)` joined → byte-identical to `tests/reports/fixtures/report7.csv`
- A row with `amount_cents=5` → amount column `0.05`
- A label containing a comma `Acme, Inc.` → written quoted as `"Acme, Inc."`

**Dependencies**
- None

**Exit Criteria**
- [ ] `uv run pytest tests/reports/test_csv_writer.py` passes

**Phase Risks**
- **RISK-02-01:** Line endings: `csv.writer` defaults to `\r\n`; keep it, Excel expects it.

### PHASE-03 - Download endpoint and link
**Goal**
Expose `/reports/<id>.csv` and link to it from the report page.

**Tasks**
- [ ] TASK-03-01: Write `tests/reports/test_csv_endpoint.py` end-to-end tests; confirm they fail with 404.
- [ ] TASK-03-02: Add `report_csv` view, URL route and the template link; confirm the tests pass.

**File Changes**
- `app/reports/views.py` (modify): add `report_csv(request, report_id)` returning `StreamingHttpResponse`.
- `app/reports/urls.py` (modify): add `path("<int:report_id>.csv", views.report_csv)`.
- `app/reports/templates/report.html` (modify): add the "Download CSV" link under the title.
- `tests/reports/test_csv_endpoint.py` (create): tests through the Django test client.

**Diagram**
```mermaid
sequenceDiagram
  Browser->>report_csv: GET /reports/7.csv
  report_csv->>report_rows: report_rows(7)
  report_csv-->>Browser: 200 text/csv (streamed)
```

**Function Signatures**
- `report_csv(request: HttpRequest, report_id: int) -> StreamingHttpResponse` — CSV stream with `Content-Disposition: attachment; filename="report-7.csv"`.

**Test Specs**
- **Level:** E2E — Django test client against the running app and test database, nothing mocked.
- `GET /reports/7.csv` as a finance user → 200, `Content-Type: text/csv; charset=utf-8`, body equals `tests/reports/fixtures/report7.csv`
- `GET /reports/7.csv` logged out → 302 to `/login/`
- `GET /reports/999.csv` → 404

**Dependencies**
- PHASE-01 (`report_rows`), PHASE-02 (`stream_rows`)

**Exit Criteria**
- [ ] `uv run pytest tests/reports` passes
- [ ] Opening the downloaded file in Excel shows `Acme, Inc.` in one cell

**Phase Risks**
- **RISK-03-01:** Permission check must match `report_page`; reuse its `@finance_required` decorator.

## Gotchas
- Amounts are integer cents in the database; divide by 100 only in `stream_rows()`, never in the query.
- Month labels are UTC; do not convert to local time.

## Verification Strategy
- **TEST-001:** `uv run pytest tests/reports` → all tests pass
- **TEST-002:** `ruff check .` → `All checks passed!`
- **MANUAL-001:** Download `/reports/7.csv` and open it in Excel; columns line up and `0.05` shows as `0.05`.

## Risks and Alternatives
- **RISK-001:** Large reports could time out behind the proxy; streaming keeps the first byte under 1 s.
- **ALT-001:** Generate XLSX with openpyxl — rejected, it adds a dependency (CON-001).

## Suggested Next Step
Execute PHASE-01 and PHASE-02 in either order; PHASE-03 starts when both exit criteria pass.
