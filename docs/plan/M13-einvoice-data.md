# M13 – E-invoice data and the Invoices view

**Goal:** turn the Vietnamese e-invoices in the user's folders into exact finance data, with no OCR and no guessing. DocSearch reads the official XML of each e-invoice (hóa đơn điện tử: seller, buyer, tax codes, form and serial, number, date, line items, VAT per rate, totals), links it to its PDF, checks it by rules (tax code checksum, line and VAT arithmetic, rates, dates, amount in words), and shows the invoices in a new **Invoices** tab and a `docsearch invoices` command with filters, totals and an Excel export. Field extraction from PDFs and scans comes next (M15) and is measured against this exact data. Owner choice (D-085). Renumbered from M12 to M13 by D-086 before any task started; invoices are also offered to AI agents through the M12 tool server (M13-T16).
**Gate:** on the synthetic e-invoice set every field of every invoice is read exactly (field precision and recall 1.0, amounts compared as decimals) and every broken invoice carries exactly the expected flags (no missed flag, no false flag); unsafe or malformed XML is refused with a reason code and nothing is silently skipped; on the owner's real XML folder (outside the repo) every XML file is either read or recorded with a reason, and the aggregate counts are reported (no paths or values in committed docs); the owner spot-checks 20 real invoices against their PDFs with no field wrong; every invoice filter, sort and total is identical in the CLI and the app (parity test); the `invoices --json` output matches its documented schema; indexing XML stays within the M2 budgets and an invoice list query on 50,000 invoices has p95 < 0.2 s; existing search recall does not drop; screenshots of the Invoices tab (VI + EN); the Log tab, `docsearch logs` and Save logs for support work and match (parity test, D-101), with screenshots (VI + EN); `scripts/check.ps1` passes.
**Status:** Not started

## Design (D-085)

**Source:** the e-invoice XML defined by Decree 123/2020/NĐ-CP and Circular 78/2021/TT-BTC (`HDon` → `DLHDon` → `TTChung` / `NDHDon` (`NBan`, `NMua`, `DSHHDVu`, `TToan`), `MCCQT`, `DSCKS`; with or without the `TDiep` envelope). Values are copied, never computed: if the XML has a total, the stored total is that value. Amounts are `Decimal` (stored as canonical decimal text plus an integer column in minor units for sorting and ranges), never `float`.

**Safety:** the XML is untrusted input. Parsed with the standard library only (no new dependency); any `DOCTYPE` or entity declaration is refused before parsing; size cap (5 MB) and depth cap; no network, no external resources. A refused file is a failure with a reason code, never a crash.

**What is indexed:**
- An `.xml` file whose root (or the `DLieu` inside a `TDiep` envelope) is an e-invoice becomes a new file kind `einvoice`: one searchable unit (a readable rendering of parties, number, items and totals, with finance tokens), plus the invoice rows in the same transaction.
- Any other XML is not indexed and not a failure; the survey counts it as "other XML".
- Digital signatures (`DSCKS`) are recorded as present or absent; they are **not** verified (needs a crypto library and certificate chains; later, if the owner asks).

**Checks** (a registry of rule plugins; each gives a code, a plain message key and the values involved; nothing is corrected automatically):

| Code | Rule |
| --- | --- |
| `tax_code` | seller / buyer tax code has a valid form (10 digits, 10-3 branch form, or 12-digit personal ID) and a correct check digit |
| `line_amount` | quantity × unit price = line amount (rounding to the currency's unit) |
| `rate_sum` | per VAT rate: sum of lines = taxable base in `THTTLTSuat`; VAT = base × rate (± 1 unit) |
| `total` | subtotal + VAT − discount = total |
| `vat_rate` | rate is one of 0%, 5%, 8%, 10%, KCT, KKKNT, or "KHAC:x%" |
| `date` | issue date not in the future, not before 2018-01-01; signing date not before the issue date |
| `words` | the amount in words (`TgTTTBChu`) says the same number as the total (a new Vietnamese number-words reader in `text/languages/vi/`) |
| `currency` | a foreign-currency invoice has an exchange rate |

**App and CLI** – a new **Invoices** tab (filters: seller, buyer, tax code, amount from/to, period with the M11 quick periods, flagged only; sort by date, total or seller; totals row: count, subtotal, VAT, total per currency; detail with fields, lines, flags and the linked PDF; open PDF or XML; Excel export with Invoices, Lines and Flags sheets). `docsearch invoices list|show|export` with the same filters, `--json` (schema in `docs/cli-json.md`) and the D-083 exit codes. CLI = app.

**Real data:** the owner has many e-invoice XML files. Tests on them use the `real_data` marker and write to `reports/real/` (git-ignored). Committed docs hold only counts and rates.

## Tasks

- [x] **M13-T01 · Invoice domain model and tax code rules**
  - **Files:** `src/docsearch/domain/invoice.py`, `src/docsearch/text/tax_code.py`, tests
  - **Depends on:** M12-T11
  - **Do:** frozen dataclasses `EInvoice` (form, serial, number, issue date, signing date, currency, exchange rate, seller, buyer, lines, rate summaries, subtotal, VAT, discount, total, total in words, tax authority code, signature present, related invoice for adjustments/replacements), `Party`, `InvoiceLine`, `RateSummary`; amounts as `Decimal`; `TaxCode` parsing (10, 10-3, 12-digit personal) and check digit.
  - **Done when:** unit tests for every form, spaces and dashes, wrong lengths, the check digit (valid codes are computed in the test at runtime, never written in the repo – the hygiene scan refuses valid codes); `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – frozen e-invoice domain objects (EInvoice, Party, InvoiceLine, RateSummary, InvoiceKind; Decimal amounts, values as written) and the tax code parser with the official check digit (company, branch 10-3 or 13 digits, 12-digit personal ID); valid codes only built at runtime in tests

- [x] **M13-T02 · Synthetic e-invoice set**
  - **Files:** `src/docsearch_testkit/einvoice_gen.py` (+ CLI entry `docsearch_testkit einvoices`), tests
  - **Depends on:** M13-T01
  - **Do:** generate e-invoice XML in the official layout with truth JSON sidecars and a matching PDF for each (skill `docsearch-test-data`): with and without `TDiep`, namespaces, several VAT rates in one invoice, KCT/KKKNT, discount lines, foreign currency, adjustment and replacement invoices, personal-ID buyer; "broken" variants with a known list of expected flags per check; hostile and bad files (DOCTYPE/entities, truncated, wrong encoding, huge, not an invoice). Fictional parties; tax codes fail the checksum except where a test needs a valid one (computed at runtime, never written to disk in the repo).
  - **Done when:** the generator is deterministic for a seed; tests check the XML against the truth for every variant and that each broken variant breaks exactly its rule; `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – seeded generator of fictional e-invoice XML in the official layout (12 good, 10 broken each breaking one rule, 10 hostile/bad) with truth sidecars and a PDF per invoice; 'einvoices' testkit command; test-only Vietnamese number speller; shared PDF byte helpers; discount reduces the taxable base before VAT

- [x] **M13-T03 · Safe e-invoice XML reader**
  - **Files:** `src/docsearch/invoices/__init__.py`, `src/docsearch/invoices/xml_safety.py`, `src/docsearch/invoices/xml_reader.py`, `pyproject.toml` (layer contract for the new `invoices` package), `docs/architecture.md`, tests
  - **Depends on:** M13-T02
  - **Do:** a new infrastructure package `invoices` (no imports from other infrastructure). Refuse DOCTYPE/entities, enforce size and depth caps; detect an e-invoice root; map every field to `EInvoice` exactly as written (no computing, no rounding); a missing required field or a bad number is a typed error (new `FailureReason` codes `einvoice_invalid`, `xml_unsafe`).
  - **Done when:** on the synthetic set every field of every good invoice equals its truth; every hostile and bad file gives its expected error; non-invoice XML is reported as "not an invoice"; property test: random byte damage never raises anything but the typed errors; `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – new infrastructure package invoices: safe XML reading (5 MB cap, DOCTYPE/ENTITY refused in any encoding, depth 64, pull parser) and exact mapping to EInvoice by local names, with or without TDiep; new failure reasons xml_unsafe and einvoice_invalid (EN + VI texts); fuzz test with random byte damage raises only the typed errors

- [x] **M13-T04 · Invoice checks**
  - **Files:** `src/docsearch/invoices/checks/` (one module per rule + `base.py` registry), `src/docsearch/text/languages/vi/number_words.py`, tests
  - **Depends on:** M13-T03
  - **Do:** an `InvoiceCheck` protocol and registry; the eight rules of the table above, each returning `Flag(code, message key, values)`; a Vietnamese number-words reader (`text/languages/vi/number_words.py`: "Một triệu hai trăm nghìn đồng chẵn" → 1200000; mươi/mười, linh/lẻ, lăm/nhăm, tư, mốt, nghìn/ngàn, tỷ/tỉ, with or without accents) for the `words` rule.
  - **Done when:** number-words tests (every irregular form, 0 to 999 999 999 999, round trip against a test-only number speller); on the synthetic set every broken variant has exactly its expected flags and the good invoices have none; a new check can be added without editing core code (test registers a fake check); `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – check registry with the eight rules (tax_code, line_amount, rate_sum, total, vat_rate, date, words, currency) returning flags, never correcting; Vietnamese number-words reader; synthetic broken invoices get exactly their flags, good ones none → D-098

- [x] **M13-T05 · Invoice tables**
  - **Files:** `src/docsearch/index/migrations/0011_invoices.sql`, `src/docsearch/index/invoice_repository.py`, `docs/architecture.md` §4, tests
  - **Depends on:** M13-T01
  - **Do:** tables `invoices` (one per e-invoice file, FK `files` with cascade; amounts as decimal text + minor-unit integers; linked PDF `file_id` and link reason), `invoice_lines`, `invoice_flags`; indexes for seller tax code, issue date and total; repository methods to replace a file's invoice in the caller's transaction, delete with the file, and page through filtered lists.
  - **Done when:** migration test from version 10 (existing data kept; version 10 since M12); round-trip of an invoice with lines and flags, decimals exact; EXPLAIN QUERY PLAN uses the indexes for tax code, date range and amount range; `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – migration 0011: invoices, invoice_lines, invoice_rates, invoice_flags (decimal text + minor-unit integers, tax codes as written plus a space-free key); InvoiceRepository: replace/delete/get in the caller's transaction, filtered paging, count and per-currency totals; indexes for tax code, date and total checked with EXPLAIN QUERY PLAN

- [x] **M13-T06 · Index e-invoices**
  - **Files:** `src/docsearch/domain/enums.py` (`FileKind.EINVOICE`), `src/docsearch/scanning/sniff.py`, `src/docsearch/extractors/einvoice.py` (plugin), `src/docsearch/services/indexing*.py`, `src/docsearch/services/survey*.py`, tests
  - **Depends on:** M13-T03, M13-T04, M13-T05
  - **Do:** sniff e-invoice XML; an extractor plugin that yields one readable searchable unit; the indexing service stores the parsed invoice and its flags in the same transaction as the page (one file = one transaction); changed, moved and deleted XML update the invoice; failures carry the new reason codes; the survey counts e-invoices and other XML.
  - **Done when:** integration test on the synthetic set: every good invoice indexed and searchable by number, seller and tax code; every bad file in failures with its reason; zero silent skips; editing and deleting an XML updates the tables; existing golden lists unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-16 – 2026-12-16 – e-invoice XML is sniffed (EINVOICE / OTHER_XML), indexed as one searchable unit and its invoice, lines, rates and flags stored in the same transaction as the page; edits, moves and deletes keep the invoice tables right; hostile or broken XML fails with xml_unsafe / einvoice_invalid; other XML is recorded with no pages and no failure; *.xml joins the default include list (old default upgraded); the survey counts both XML kinds

- [x] **M13-T07 · Link each e-invoice to its PDF**
  - **Files:** `src/docsearch/services/invoice_links.py`, `src/docsearch/index/invoice_repository.py`, tests
  - **Depends on:** M13-T06
  - **Do:** find the PDF of an invoice: same folder and same file stem first; otherwise a PDF in the same folder whose text holds the serial + number and the seller tax code; exactly one candidate → link with its reason; none or several → no link (shown as "no PDF found" / "several PDFs"); links refresh when either file changes.
  - **Done when:** tests for stem match, text match, ambiguous, missing, and re-link after a PDF is added, renamed or deleted; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – 2026-12-17 – each indexed e-invoice is linked to its PDF at the end of every indexing run: same folder and stem first (.pdf in any letter case), else the one PDF in the folder whose indexed text holds serial, number (also zero-padded to 7 and 8 digits) and seller tax code; none -> 'none', several -> 'several' (no link). The folders where a PDF or e-invoice was added, changed, moved or deleted are relinked, one transaction per folder; a stem PDF is never claimed by text. Files: invoice_links.py, invoice_link_queries.py, PdfLink enum, indexing.py/indexing_events.py hooks. Terms are quoted in services (index may not import search).

- [x] **M13-T08 · Invoice service and Excel export**
  - **Files:** `src/docsearch/domain/invoice_query.py`, `src/docsearch/services/invoices.py`, `src/docsearch/services/export*.py`, tests
  - **Depends on:** M13-T07
  - **Do:** `InvoiceQuery` (seller, buyer, tax code, amount from/to, period or From/To on the issue date, flagged only, currency, sort, paging); `InvoiceService.list/show/totals/export_xlsx`; totals per currency; the export writes Invoices, Lines and Flags sheets (values as numbers and dates, not text).
  - **Done when:** service tests for each filter, sort, paging and totals on the synthetic set; export test reads the workbook back; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – InvoiceService (list with filters, sort and paging; totals per currency; show; show by path) and a three-sheet Excel export (Invoices, Lines, Flags; numbers and dates typed); shared workbook save moved into export.py (write_workbook, behaviour unchanged). Files: domain/invoice_query.py, services/{invoices,invoice_export,export,container}.py, tests.

- [x] **M13-T09 · `docsearch invoices` command**
  - **Files:** `src/docsearch/cli/commands/invoices_cmd.py` (+ printing module), `docs/cli-json.md`, tests
  - **Depends on:** M13-T08
  - **Do:** `invoices list` (filters as options, totals line), `invoices show N` (fields, lines, flags, linked PDF), `invoices export FILE`; `--json` with a documented schema; exit codes 0 / 5 / 2 (D-083). Skill `docsearch-cli-command`.
  - **Done when:** CLI tests for every option and bad value; the JSON schema test reads the field list from `docs/cli-json.md`; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – docsearch invoices list/show/export over InvoiceService, text and --json, exit 5 on no match; filters in invoices_filters.py, printing in invoices_print.py; test fixtures moved to tests/support/. No deviations.

- [x] **M13-T10 · Invoices tab view model**
  - **Files:** `src/docsearch/gui/viewmodels/invoices_vm.py`, `src/docsearch/gui/i18n/*.toml`, tests
  - **Depends on:** M13-T08
  - **Do:** filters, list paging, totals, selected invoice detail, flags with plain messages, open PDF / XML / folder, export; texts in VI and EN. No widgets.
  - **Done when:** view-model tests for each filter, totals, detail, flags, open and export; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – InvoicesViewModel (filters, paging, totals, detail, flag sentences VI/EN, open, export) split over six small modules; amount helpers moved to text/amounts.py. Brief fix: vat_rate variants follow the check code.

- [x] **M13-T11 · Invoices tab**
  - **Files:** `src/docsearch/gui/views/invoices_page.py` (+ widgets), `src/docsearch/gui/views/shell_window.py`, `.claude/skills/docsearch-gui-screenshot/` (new pictures), tests
  - **Depends on:** M13-T10
  - **Do:** a fourth tab: filter row (amount and period in a folded panel like Search), list with flag badges, totals row, detail pane (fields, lines, flags, linked PDF with Open); fits 1280 px; keyboard reachable.
  - **Done when:** widget tests; screenshots `<lang>-invoices.png` and `<lang>-invoices-detail.png` reviewed in VI and EN; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – 2026-12-17 – Invoices tab: filter row with folded panel, list with flag badges and totals, detail pane (fields, lines, flags, PDF link), export; fits 1280 px; container split (config_io, index_access); pictures VI/EN reviewed.

- [x] **M13-T12 · CLI = app parity for invoices**
  - **Files:** tests (parity suite)
  - **Depends on:** M13-T09, M13-T10
  - **Do:** every filter, sort, period and the totals give the same invoices in `docsearch invoices list --json` and the view model on the synthetic set.
  - **Done when:** the parity suite passes for every combination listed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – parity suite tests/parity/test_invoices_parity.py: every filter, sort, period (counted from a frozen today), paging and the empty result give the same invoices and totals in docsearch invoices list --json and the view model; no mismatch found.

- [x] **M13-T13 · Field accuracy, real data and speed**
  - **Files:** `src/docsearch/accuracy/` (field metrics and report section), `tests/accuracy/test_einvoice_fields.py`, `tests/performance/test_invoice_speed.py`, `docs/dev-guide.md`
  - **Depends on:** M13-T06
  - **Do:** per-field precision and recall and a flag table in the accuracy report; synthetic run; a `real_data` run that reads every XML in the owner's folder and reports counts only (read, not an invoice, failed by reason, flagged by rule) to `reports/real/`; a spot-check sheet listing 20 random real invoices for the owner (in `reports/real/`, never committed); performance: index 5,000 generated e-invoices, list query p95 on 50,000 invoices.
  - **Done when:** synthetic field precision and recall 1.0 and flags exact; the real run completes with zero silent skips; budgets met; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – field precision/recall 1.0 and flag table exact on the synthetic set (file table sums to file count); counts-only real-data survey and 20-invoice spot-check sheet to reports/real/ (not run here: no owner data); speed: 5,032 e-invoices indexed in 141 s, list p95 0.107 s on 50,000 invoices.

- [x] **M13-T14 · Docs**
  - **Files:** `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`, `requirements/DocSearch.md`, `docs/dev-guide.md`
  - **Depends on:** M13-T11, M13-T09
  - **Do:** user guide EN + VI: the Invoices tab, what each flag means and what to do, that signatures are not verified, the PDF link, the export; README features and commands.
  - **Done when:** every flag code and command appears in both guides; guide pictures refreshed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – e-invoice sections in the EN and VI user guides (tab, flag table, PDF link, signatures not verified, commands, agent tool), features and README; guide pictures guide-invoices(-en).png; Vietnamese marked for owner review.

- [ ] **M13-T15 · Gate: e-invoice data**
  - **Files:** `docs/plan/M13-einvoice-data.md` (gate result)
  - **Depends on:** M13-T01 … M13-T14, M13-T16 … M13-T24
  - **Do:** run skill `docsearch-milestone-gate` against the gate above.
  - **Done when:** every gate criterion is measured and passes; results recorded below.
  - **Result:** _–_

- [x] **M13-T16 · Invoice agent tool**
  - **Files:** `src/docsearch/agent_tools/invoices_tool.py`, its registration, `docs/agent-tools.md`, tests
  - **Depends on:** M13-T08 (and the M12 tool server)
  - **Do:** an MCP tool `get_invoices` (the `invoices list` filters; added by D-086) over the invoice service, behind the same access rules as every agent tool (M12): for a client that may only see file details, invoice rows give document id, file name, form, serial, number, date, currency and the flags; party names, tax codes, amounts and lines are document content and are returned only to a client allowed to see document text. Results are labelled as document content.
  - **Done when:** tool results equal `invoices list --json` for the same filters (parity test); the canary leak test of M12-T08 covers the new tool; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – get_invoices agent tool: details clients get file name, form, serial, number, date, currency, flags only; text clients also get parties, tax codes, amounts and totals labelled as document content; equals invoices list --json (parity); canary leak test covers it; page is 1-based like search.

- [x] **M13-T17 · Retry pages that failed because OCR was missing**
  - **Files:** `src/docsearch/jobs/`, `src/docsearch/index/` (OCR job repository), `src/docsearch/services/` (OCR pass, status), tests
  - **Depends on:** – (added by D-097)
  - **Do:** keep "OCR not available" (`OcrUnavailableError`: engine or language data missing) apart from page-specific OCR failures. When OCR is not available, do not use up a page's attempts; report "OCR not available" in the status. When the OCR pass starts and the engine is available, put every page that failed only because OCR was not available back in the queue with its attempts reset; its file leaves the problem list once it completes. Page-specific failures are not retried automatically.
  - **Done when:** a test with a fake engine that is first unavailable and then available ends with every page done and no `ocr_failed` file, with no Retry click; a page that fails for a page-specific reason stays failed; `docsearch status` shows the "not available" reason while it lasts; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – OCR-not-available is kept apart from page failures: probe before the pool, no attempts used while unavailable, failed-for-missing-OCR pages requeued automatically when OCR works, reason shown in status (text and --json); probe/requeue step in services/ocr_ready.py.

- [x] **M13-T18 · `docsearch retry` command**
  - **Files:** `src/docsearch/cli/commands/retry_cmd.py`, its registration, `docs/features.md`, `docs/user-guide.md`, `docs/user-guide.vi.md`, tests
  - **Depends on:** – (added by D-097)
  - **Do:** skill `docsearch-cli-command`. `docsearch retry PATH` re-queues one failed file and `docsearch retry --all` every failed file, through the same service calls as the Problems tab (`StatusService.retry` / `retry_all`). Prints how many files were queued; `--json` gives `{"queued": N}`. A path that is not in the problem list is a usage error with a plain message. No document text, no other paths.
  - **Done when:** CLI = app parity test (same files queued for the same index); exit codes and JSON tested; the command is in both user guides and `docs/features.md`; `scripts/check.ps1` passes.
  - **Result:** 2026-12-17 – docsearch retry PATH|--all re-queues failed files through StatusService (same as the Problems tab); prints count or --json {"queued": N}; unknown path is a usage error (exit 2); CLI = app parity test; in features, user guides EN/VI and dev guide.

- [x] **M13-T19 · Log reader service**
  - **Files:** `src/docsearch/domain/log_entry.py`, `src/docsearch/services/logs.py`, tests
  - **Depends on:** – (added by D-101)
  - **Do:** `LogEntry` (frozen: time, pid, program, level, logger, message, extra lines). `LogService(log_dir)`: `days()` lists the days that have a file (newest first, from `common/logging.py` names); `tail(day, limit, min_level, contains)` reads the newest entries backwards in blocks and returns them with the end offset; `since(day, offset, …)` returns only entries written after the offset. Traceback lines join their entry; an unparsable line is a plain message; the program of a pid comes from its start-up line (else "?"). Open, read and close per call; a missing, locked or deleted file gives no entries, never an error.
  - **Done when:** tests for parsing, multi-line tracebacks, a 25 MB file read within the limit without loading it whole, level and contains filters, `since` after appends, a missing/deleted/locked file, a bad line, a line in Vietnamese (UTF-8); `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – LogEntry and LogService (days, tail read backwards in 64 KB blocks, since after an offset) over the daily log files; tracebacks join their entry; program of a pid from its start-up line; missing, locked or deleted file gives no entries; 25 MB file read within the limit.

- [x] **M13-T20 · `docsearch logs` command**
  - **Files:** `src/docsearch/cli/commands/logs_cmd.py`, its registration, `docs/cli-json.md`, tests
  - **Depends on:** M13-T19
  - **Do:** skill `docsearch-cli-command`. `docsearch logs` prints the newest entries of today: `--day YYYY-MM-DD`, `--level all|warning|error`, `--lines N` (default 200), `--contains TEXT`, `--follow` (until Ctrl+C), `--folder` (prints the log folder only), `--json` (schema in `docs/cli-json.md`). The command itself logs only its name (D-077).
  - **Done when:** tests for each option, exit codes and the JSON schema; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – docsearch logs: --day, --level, --lines, --contains, --follow, --folder, --json (schema in cli-json.md, compared in a test); exit 0/2/5; thin layer over LogService.

- [x] **M13-T21 · Log tab view model**
  - **Files:** `src/docsearch/gui/viewmodels/log_vm.py`, tests
  - **Depends on:** M13-T19
  - **Do:** day list, level and contains filters, rows (time, program, level, message) and the selected entry's detail; **Follow** loads new entries through `since` every 2 s, only while visible, off the UI thread (`viewmodels/background.py`); a cap on rows kept (default 5,000, oldest dropped); texts from the catalog.
  - **Done when:** tests with a fake service for filters, follow on/off, hidden stops refresh, row cap and day change; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – LogViewModel (day list, level and contains filters, rows, detail, copy text, Follow via tick(visible=) every 2 s only while shown, row cap 5,000); split into log_vm/log_rows/log_ports; [log] texts in EN and VI incl. Save-for-support texts.

- [x] **M13-T22 · Log tab on the Activity page**
  - **Files:** `src/docsearch/gui/views/log_view.py`, `src/docsearch/gui/views/activity_page.py`, `src/docsearch/gui/i18n/` (en, vi), tests
  - **Depends on:** M13-T21
  - **Do:** a third tab **Log**: toolbar (day, level, contains, Follow, Copy, Open log folder, Save logs for support…), table with warnings and errors coloured from the theme, detail pane below. Open log folder goes through the existing open service.
  - **Done when:** GUI smoke test (tab opens on a synthetic log, filters change the rows, follow shows an appended line); screenshots in EN and VI with `docsearch-gui-screenshot` looked at; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – third tab Log on the Activity page: day, level, contains, Follow (2 s, only while shown), Copy, Open folder (selects the log file in Explorer), coloured rows, detail pane; Save-for-support button hidden until T23; screenshots EN/VI (activity-log) looked at; screenshot tool writes a synthetic log.

- [x] **M13-T23 · Save logs for support**
  - **Files:** `src/docsearch/services/log_bundle.py`, a small dialog in `src/docsearch/gui/views/`, tests
  - **Depends on:** M13-T19, M13-T22
  - **Do:** `LogBundleService.save(target, days=7)` zips DocSearch's own daily log files of the last N days (written to a temp name, then renamed); the dialog asks for the days (1/7/30) and the place, shows the warning that logs hold file and folder names, and says where the zip went. Nothing else is written; nothing is sent.
  - **Done when:** tests: the zip holds exactly the right days' DocSearch log files (no other files of the folder), an empty folder gives a clear message, a target that cannot be written is an error with a reason code; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – LogBundleService zips DocSearch's own daily logs of the last 1/7/30 days (temp name then rename; reason codes no_logs, target_exists, cannot_write, bad_days); dialog behind Save logs for support… with the warning shown first; wired to the Log tab.

- [x] **M13-T24 · Logs: CLI = app parity and docs**
  - **Files:** `tests/parity/` (logs), `docs/features.md`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`, `docs/architecture.md`, `docs/changelog.md`, `docs/img/gui/`
  - **Depends on:** M13-T20, M13-T22, M13-T23
  - **Do:** parity test (same entries for the same day and filters in CLI and view model); document the Log tab, the command and Save logs for support (Vietnamese texts to the owner for review); re-record the README demo if the Activity page changed visibly.
  - **Done when:** parity test passes; docs updated; `scripts/check.ps1` passes.
  - **Result:** 2026-12-18 – parity test: docsearch logs --json = LogViewModel for every level, filter, line count, older day and an empty day; Log tab, logs command and Save logs for support documented in both guides, features and README; guide pictures guide-log(-en).png; Vietnamese marked for owner review.

- [x] **M13-T25 · No console window for helper programs (bug fix)**
  - **Files:** `src/docsearch/common/subprocess_flags.py`, `src/docsearch/ocr/tesseract_engine.py`, `src/docsearch/ocr/preprocess.py`, `src/docsearch/platform/acl.py`, the four modules named in step 4, tests
  - **Depends on:** – (added by D-102; owner chose the fix only; stored OCR boxes are backlog item BL-01 in `backlog.md`; owner reported a terminal window opening when a scanned PDF is clicked; run when the owner says)
  - **Do:** (1) **Confirm the cause first** and write it in the progress file: find which call starts `tesseract.exe` on a click (preview word boxes: `services/preview_boxes.py`; also check the open path in `gui/actions.py` and `platform/opener.py`). If another call opens the window, fix that one instead and say so. (2) Add `common/subprocess_flags.py` with `NO_WINDOW` (`getattr(subprocess, "CREATE_NO_WINDOW", 0)`, 0 off Windows) so the value lives once. (3) Pass `creationflags=NO_WINDOW` in `ocr/tesseract_engine.py::_run`, `ocr/preprocess.py::_run_osd` and `platform/acl.py::_run_icacls`. (4) Point the four modules that define their own copy (`archives/sevenzip_tool.py`, `gui/indexer_process.py`, `platform/office_convert.py`, `platform/scheduler.py`) at the shared constant; same behaviour. (5) `ocr/preprocess.py` is over 300 lines: split it in a separate step (D-100: same public names re-exported, same logic, existing tests unedited), then do the fix.
  - **Done when:** tests with a fake `subprocess.run` check that the Tesseract, orientation and icacls calls pass the flag; a repo guard test (AST scan of `src/`) fails when a `subprocess.run/Popen/call/check_output` call has no `creationflags` (documented exceptions for GUI programs started on purpose, e.g. the PDF viewer); no existing test edited; `scripts/check.ps1` passes. Manual check on Windows: click a scanned PDF in the installed app, no terminal window appears.
  - **Result:** 2026-12-17 – no console window for Tesseract (OCR and orientation check) and icacls; one shared NO_WINDOW constant replaces four private copies; guard test for every subprocess call; ocr/preprocess.py split (skew moved to ocr/skew.py, public names kept); files in changelog; D-102

## Gate result (2026-12-18) – not closed: two criteria need the owner

Every task except the gate (T15) is done. Measured here, on synthetic data:

| Criterion | Result |
| --- | --- |
| Field precision and recall 1.0; flags exact (synthetic set) | Pass (`tests/accuracy/test_einvoice_fields.py`) |
| Unsafe or malformed XML refused with a reason, no silent skip | Pass (file table sums to the file count) |
| Every invoice filter, sort, period and total identical in CLI and app | Pass (`tests/parity/test_invoices_parity.py`) |
| `invoices --json` matches `docs/cli-json.md` | Pass (schema test) |
| Indexing 5,032 e-invoices | 141 s (budget 600 s) – pass |
| Invoice list query p95 on 50,000 invoices | 0.107 s (budget < 0.2 s) – pass |
| Search recall does not drop | Pass (golden accuracy tests unchanged) |
| Screenshots of the Invoices tab (VI + EN) | Pass (`<lang>-invoices*.png`, looked at) |
| Log tab, `docsearch logs`, Save logs for support, parity, screenshots (VI + EN) | Pass (`tests/parity/test_logs_parity.py`, `<lang>-activity-log.png`) |
| `scripts/check.ps1` | CHECK OK (T24) |
| Real XML folder: every file read or recorded with a reason; counts reported | **Not measured** – no e-invoice XML folder under `DOCSEARCH_REAL_DATA` (the survey code and the `real_data` test are ready and skip cleanly) |
| Owner spot-checks 20 real invoices against their PDFs | **Not done** – needs the owner and the real folder (the sheet is written to `reports/real/` by the same run) |

The gate stays open until the owner supplies the XML folder (D-085). Then: run
`pytest -m real_data tests/accuracy/test_einvoice_fields.py`, give the owner `reports/real/einvoice_spotcheck.md`, record the counts here, tick T15 and push (`commit_tool.py push M13`).

Retrospective: new `usage_error` and amount helpers live in CLI modules and are copied in `agent_tools/` (move down a layer); `ocr_pass.py` is 340 lines and `tests/integration/agents/_agent_index.py` 423 (split); `write_workbook` leaves an openpyxl ResourceWarning when saving fails; `common/logging._file_day` should be public. No new skill needed: the briefs and the commit/plan tools covered every step.
