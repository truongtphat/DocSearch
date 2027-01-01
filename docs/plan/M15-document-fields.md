# M15 – Contract and invoice fields from PDFs, scans and Word files

**Goal:** read the important fields of contracts and of invoices that have no XML (number, dates, parties, tax codes, amounts, payment terms), show where on the page each one was found, and say honestly how sure DocSearch is. Rules and label patterns only: no AI, no network, no new dependency. A field that is not certain is shown for a person to confirm and is never counted as certain.
**Gate:** on synthetic layouts **held out** from rule writing: contract fields marked sure have precision ≥ 0.98 and all read fields recall ≥ 0.85; invoice header and total fields from text PDFs have precision ≥ 0.99 and recall ≥ 0.97, from scans precision of sure fields ≥ 0.98 and recall ≥ 0.90; document type precision ≥ 0.98; on the owner's hand-checked real contracts (outside the repo) sure fields have precision ≥ 0.95, with aggregate counts only in committed docs; every shown value has a page and a source passage; a confirmed or corrected value survives a re-index of an unchanged file; an invoice that has XML is never listed or summed twice; the M13 results for XML invoices are unchanged; contract and invoice filters, sorts and totals are identical in the CLI and the app (parity test); JSON output matches its documented schema; an agent app without text access gets no field values (canary leak test); a list query on 50,000 records has p95 < 0.2 s; indexing stays < 1.5 GB RAM; search recall does not drop; screenshots (VI + EN, light and dark); `scripts/check.ps1` passes.
**Status:** In progress

## Design (D-114)

**Why contracts first.** A count on the owner's sample folder (2026-12-23, first pages, simple keyword test) found about 36 contract-like PDFs, most of them scans, and 4 invoice-like ones. Contracts can be measured on real documents now. The real invoice measurement needs PDFs that also have XML, which the owner has not supplied yet (same input as M13-T15). The shared tasks come first, so the two tracks can also be swapped.

**Fields**

| Document | Fields |
| --- | --- |
| Contract (PDF, scan, .docx, .doc) | number, title, signing date, start date, end date, parties (role, name, tax code), value, currency, payment terms (the passage as written) |
| Invoice without XML (PDF, scan) | form, serial, number, issue date, seller and buyer (name, tax code), subtotal, VAT, total, currency, amount in words |

Invoice **line items are out of scope**: tables in scans are too unreliable to meet the targets. A missing field stays empty; nothing is computed to fill it.

**One pass after text and OCR.** A field pass reads the stored page text, decides the document type, and runs the field rules. It works on an existing index without indexing or OCR of everything again.
- Contracts are prose: the stored text is enough.
- Invoices need the layout (two columns, label left of value), so word boxes are read again for the pages of invoice candidates only: from the text layer, or by `ocr_words` for a scan. At most the first two pages and the last page. Boxes are used and dropped; word boxes of a page are not stored (BL-01 stays declined).
- The pass runs in the background indexer after OCR, can be paused, resumes after a stop, and re-runs for a file when its content or the rules version changes.

**Rules are plugins.** A `DocumentReader` protocol and registry (`fields/`), one reader per document type, built from small field finders. A new document type is added without editing core code.

**Certainty.** Each value has a level and a state:

| | Meaning |
| --- | --- |
| level `sure` | a labelled value in a valid format, good OCR on its words, no competing value, and any available check agrees (tax code check digit, subtotal + VAT = total, amount in words = total) |
| level `check` | everything else that was read |
| state `read` / `confirmed` / `corrected` / `rejected` | what a person did with it |

- The limits between the levels are chosen on the tuning layouts only and recorded as a decision.
- A person's answer is stored next to the read value, never over it, and can be undone. It is kept while the file's content hash is the same. If the content changes, it is shown again for checking.
- The M13 rule checks run on whatever fields exist. A rule whose inputs are missing gives no flag.

**Exact data wins.** An invoice PDF linked to an XML (M13-T07) gets no record of its own. If the XML arrives later, the PDF's record is hidden. The XML tables are not changed.

**Totals.** A total sums XML values, `sure` values and confirmed or corrected values. Records whose total still needs checking are counted beside it ("3 more need checking") and never added silently.

**App and CLI.** The Invoices tab gets a switch **Invoices | Contracts**; the four tabs of D-103 stay. PDF invoices appear in the same list with a source mark (XML / PDF / scan) and a "needs checking" filter. The detail pane lists each field with its level; choosing one opens the page with the passage marked; Confirm, Correct and Reject are there. CLI: `docsearch contracts list|show|export`, a `--source` filter for `invoices`, and `docsearch fields confirm|correct|reject|undo`. `invoices list --json` gets new keys, and `issue_date` and `total` may be null for PDF records, so its schema version goes up.

**Privacy.** Field values are document text: never logged, removed with their file and with **Delete index**, given to agent apps only with text access. Agent apps cannot confirm or correct.

**Not in M15:** line items, handwriting, stamps and signatures, foreign-language contracts (Vietnamese and Vietnamese–English only), linking contracts to invoices and reminders for end dates (M16).

## Tasks

### Shared

- [x] **M15-T01 · Field and record model**
  - **Files:** `src/docsearch/domain/document_fields.py`, tests
  - **Depends on:** M14-T22
  - **Do:** frozen dataclasses for a read field (name, value as written, typed value, page, character span, optional box as page fractions, level, reasons), a person's answer, and one record per file that serves every document type (so a new type needs no new class); enums for document type, level, state and source. Amounts `Decimal`; every field may be missing.
  - **Done when:** unit tests for validation, missing fields and the effective value (corrected over confirmed over read; rejected gives none); `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – frozen domain objects for read fields (value, raw passage, page, span or box, sure/check level with reasons), a person's answer kept beside the read value, and one generic record per file for every document type; error messages never contain document text → D-114

- [x] **M15-T02 · Synthetic contracts and look-alikes**
  - **Files:** `src/docsearch_testkit/field_truth.py`, `src/docsearch_testkit/contract_*.py`, `src/docsearch_testkit/look_alikes.py`, CLI entry, tests
  - **Depends on:** M15-T01
  - **Do:** seeded fictional contracts (PDF, .docx, scans through the existing profiles) with truth JSON, and look-alikes that are not contracts (minutes, quotes, payment requests, letters that mention one). Families are split into **tuning** and **held-out**. Tax codes fail the checksum. (The invoice layouts were split off into M15-T19.)
  - **Done when:** deterministic for a seed; at least 6 contract families, a third of them held out; text and truth agree in every file; a test fails if a rule or a rule test uses a held-out family; hygiene test passes; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – seeded generator of fictional contracts (5 tuning, 3 held-out families) and look-alikes (4 tuning, 2 held-out) as PDF, Word and scans with a fields sidecar each; text and truth checked in every file; guard test keeps held-out families out of rules → D-114

- [x] **M15-T03 · Field accuracy harness**
  - **Files:** `src/docsearch/accuracy/field_eval.py`, `src/docsearch/accuracy/field_report.py`, tests
  - **Depends on:** M15-T02
  - **Do:** precision and recall per field, level, document type and source (text, scan, Word), reusing the scoring of `einvoice_fields.py`; held-out results reported separately; a real-data mode that reads hand-checked truth from `DOCSEARCH_REAL_DATA` and writes to `reports/real/`; a tool that prepares the check sheet for the owner.
  - **Done when:** tests with known right, wrong, missing and invented values give the expected numbers; the real-data report shows counts and rates only; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – streaming evaluation of fields, sure fields and document types per group and source, counts-only report, and the owner's Excel check sheet (write and read, text cells, never overwritten); known right, wrong, missing and invented values give exact counts → D-114

- [x] **M15-T04 · Reader plugins and document type**
  - **Files:** `src/docsearch/fields/__init__.py`, `src/docsearch/fields/base.py`, `src/docsearch/fields/doc_type.py`, `pyproject.toml` (layer contract), `docs/architecture.md`, tests
  - **Depends on:** M15-T02
  - **Do:** a new infrastructure package `fields` (no imports from other infrastructure): the `DocumentReader` protocol and registry, a rules version, and a type decision from the title area and labels, tolerant of missing accents and OCR errors. When in doubt: no type, no record.
  - **Done when:** type precision ≥ 0.98 on the tuning families, look-alikes included; a fake reader can be registered without editing core code; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – package `fields` with the reader registry and the contract decision from title and supporting signs; tuning families precision and recall 1.00, also with letter and page noise; 32 of 70 real files called contracts, correctness to be checked on the owner's sheet → D-114

- [x] **M15-T05 · Value finders and certainty**
  - **Files:** `src/docsearch/fields/finders/`, `src/docsearch/fields/certainty.py`, `src/docsearch/text/` (shared parsers), tests
  - **Depends on:** M15-T04
  - **Do:** finders for labelled numbers, dates ("ngày 05 tháng 3 năm 2026", 05/03/2026), amounts with currency and Vietnamese separators, tax codes and party names; the level rules with reasons. Reuse `text/finance.py`, `text/tax_code.py` and the number-words reader; move shared parts down, never copy.
  - **Done when:** tests for each form, for OCR confusions (O/0, l/1, lost accents) that lower the level and never change a value silently, and for competing values; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – finders for dates, amounts, amounts in words, tax codes, numbers and parties with exact positions and doubts, and the sure/check rule; every tuning truth value found, no undoubted wrong value under OCR noise; on 32 real files dates in all, exactly two parties in 14 (weak point, unverified) → D-114

- [x] **M15-T06 · Tables for records, fields and answers**
  - **Files:** `src/docsearch/index/migrations/0013_document_fields.sql`, `src/docsearch/index/field_repository.py`, `docs/architecture.md` §4, tests
  - **Depends on:** M15-T01
  - **Do:** records (one per file, cascade), their fields, and people's answers keyed by content hash and field; sort and range keys as in 0011; filtered paging and totals per currency; a note of which files were read with which rules version. (The combined invoice list moved to M15-T13, where the invoice fields exist.)
  - **Done when:** migration test from version 12 with data kept; round trip exact; answers survive replacing a record with the same hash; EXPLAIN QUERY PLAN uses the indexes; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – migration 0013 with records, fields, parties, answers (kept by content hash with the value seen) and read notes; filtered lists and exact totals of settled values only; upgrade from version 12 keeps all data → D-114

- [x] **M15-T07 · Field pass in the background indexer**
  - **Files:** `src/docsearch/services/field_pass.py`, `src/docsearch/services/daemon*.py`, `src/docsearch/services/status.py`, tests
  - **Depends on:** M15-T05, M15-T06
  - **Do:** the pass described above, one file per transaction, streaming; queue by content hash and rules version; pause, stop and restart; a failure is recorded with a reason and never makes the file unsearchable; progress in the status; the manual `index` command runs it too.
  - **Done when:** tests: an existing index is filled without new OCR of contracts; stop and resume; changed, moved and removed files; a rules version change re-reads once; a reader that raises is recorded; memory stays bounded; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – third background step on stored text only, one file per transaction; pause, stop and resume; failed reads noted and still searchable; answers survive offline folders and moves; also run by the index command → D-114

### Contracts

- [x] **M15-T08 · Contract reader**
  - **Files:** `src/docsearch/fields/contracts/`, tests
  - **Depends on:** M15-T03, M15-T05
  - **Do:** number and title, signing date, parties (Bên A / Bên B and named roles), value and currency, start and end dates (also "12 tháng kể từ ngày ký", kept as written, not computed), the payment-terms passage; appendices are marked as such.
  - **Done when:** contract targets of the gate met on the tuning families for PDF, scan and Word; held-out numbers are reported but not used to change rules; `scripts/check.ps1` passes.
  - **Result:** 2026-12-23 – contract fields with page, passage and level; tuning families recall 1.00 (text, Word) and 0.96 (scans), no wrong sure value; held-out families, measured once: recall 0.15 (scans 0.10), 3 of 18 sure values wrong, 2 of 3 families not recognised, so M15-T20 was added → D-114, D-115

- [x] **M15-T21 · Gate set of contract layouts**
  - **Files:** `src/docsearch_testkit/contract_gate*.py`, `src/docsearch_testkit/contract_gen.py`, `tests/unit/testkit/`
  - **Depends on:** M15-T02
  - **Do:** at least 4 new contract families and 2 look-alikes, written by an agent that has not seen the reading rules, left out of the normal set, guarded like the held-out ones, and measured only in M15-T18 (D-115).
  - **Done when:** deterministic; text and truth agree in every file; the normal set is unchanged; the guard covers the set; nobody has measured it; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 5 contract families and 2 look-alikes, left out of the normal set (which is byte-identical), guarded, never measured; the orchestrator did not read them either → D-115

- [x] **M15-T20 · Wider contract layouts and rules**
  - **Files:** `src/docsearch_testkit/contract_*.py`, `src/docsearch/fields/`, tests
  - **Depends on:** M15-T08, M15-T21
  - **Do:** at least 6 more tuning families with varied titles, labels, numbering, party layouts and bilingual text, from general knowledge of Vietnamese contracts; wider rules for the type decision and every field. Then the owner's check sheet (D-115).
  - **Done when:** contract targets of the gate met on all tuning families for PDF, scan and Word; look-alikes still refused; the held-out figures are measured once afterwards and reported; the gate set is not measured; the sheet is ready for the owner; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – 11 more contract families and 3 look-alikes with wider rules; tuning families recall 1.00 (text, Word) and 0.94 (scans), no wrong sure value, look-alikes refused; held-out families, measured once afterwards: recall 0.21 (scans 0.10), 3 of 26 sure values wrong, 5 of 9 documents recognised, so the gate target is not in reach on unseen layouts yet; the owner's check sheet with 15 real contracts is made (git-ignored) → D-115

- [x] **M15-T09 · Contract service and command**
  - **Files:** `src/docsearch/services/contracts.py`, `src/docsearch/services/contract_export.py`, `src/docsearch/cli/commands/contracts_cmd.py`, `docs/cli-json.md`, tests
  - **Depends on:** M15-T07, M15-T08
  - **Do:** list (party, tax code, value range, signing and end date, needs checking), show and Excel export; JSON schema and the D-083 exit codes.
  - **Done when:** service and CLI tests; output matches the schema test; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – contracts list, show and Excel export through one service; totals hold settled values only; JSON documented and schema-tested; exit codes as D-083; impossible IDs and offsets are usage errors, also for invoices

- [x] **M15-T10 · Confirm, correct, reject, undo**
  - **Files:** `src/docsearch/services/field_answers.py`, `src/docsearch/cli/commands/fields_cmd.py`, tests
  - **Depends on:** M15-T06
  - **Do:** store a person's answer with its time; validate a corrected value by its type; undo; effective values used by lists, totals and exports.
  - **Done when:** tests: each action and its undo, survival of a re-index, a changed file asks again, originals untouched; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – confirm, correct, reject and undo through one service and the fields command; answers used at once by lists, totals and export, kept through a real re-index and newer rules, dropped when the content changes; party answers apply only to the value seen; the contract reader takes about a third of the time → D-114, D-116

- [x] **M15-T22 · Copies of a contract count once**
  - **Files:** `src/docsearch/index/`, `src/docsearch/services/contracts.py`, `src/docsearch/services/contract_export.py`, `src/docsearch/cli/commands/contracts_print.py`, `docs/cli-json.md`, tests
  - **Depends on:** M15-T09, M15-T10
  - **Do:** mark records with the same number, parties, value and currency, or the same content, as copies; every file stays a row with its number of copies; totals count a contract once (D-117).
  - **Done when:** copies tested in list, show, totals, export and JSON, also after an answer and its undo; upgrade from version 13 keeps records and answers; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – files with the same number, parties, value and currency, or the same content, are copies; every file stays a row with its number of copies and the totals count the contract once; upgrade tested with the real field pass → D-117

- [x] **M15-T11 · Contracts view models**
  - **Files:** `src/docsearch/gui/viewmodels/contract*.py`, `src/docsearch/gui/view_model_builders.py`, `src/docsearch/gui/i18n/`, tests
  - **Depends on:** M15-T09, M15-T10, M15-T22
  - **Do:** filters, list page, totals, copies, detail with the level and state of each field, Confirm / Correct / Reject / Undo, open and export, without Qt; VI and EN plain words. The page and the jump to the passage were split off into M15-T23 and M15-T24.
  - **Done when:** view-model tests; CLI = app parity test; every field, state, reason and error has a text in both languages; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – contracts view models without Qt: filters, list, totals, copies, detail with the state of each field, answers one at a time, open and export; rows, order, totals and export equal the command in a parity test; every text in VI and EN → D-114, D-117

- [x] **M15-T23 · Contracts page**
  - **Files:** `src/docsearch/gui/views/`, `src/docsearch/gui/object_names.py`, tests
  - **Depends on:** M15-T11
  - **Do:** the Invoices | Contracts switch in the Invoices tab; list, filters, totals and detail; answers by mouse and keyboard.
  - **Done when:** page tests; the M14 feature-map test passes with the new entries; screenshots (VI + EN, light and dark) reviewed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – Invoices | Contracts switch, contracts list with filters, totals, paging and export, the contract in full, answers by mouse and keyboard; two fix rounds; screenshots reviewed in VI and EN, light and dark → D-103, D-114, D-117

- [x] **M15-T25 · Tax code joined with the next line**
  - **Files:** `src/docsearch/fields/finders/codes.py`, `src/docsearch/fields/base.py`, tests
  - **Depends on:** M15-T20
  - **Do:** a tax code that is complete on its line is read from that line alone; the next line is added only when the line holds no complete code. Raise the rules version so stored fields are read again.
  - **Done when:** an address with a number below a 10- or 13-digit code changes nothing; a code cut at the line end is still read; tuning recall unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – a tax code complete on its line is no longer joined with a number on the next line; a code cut at the line end is still read; rules version 3, stored fields are read again once → D-114, D-116

- [x] **M15-T24 · Find the passage on the page**
  - **Files:** `src/docsearch/services/preview*.py`, `src/docsearch/services/passage*.py`, `src/docsearch/services/container.py`, tests
  - **Depends on:** M15-T23
  - **Do:** a service that renders the page of a read field with its passage marked, for text PDFs, scans and Word files, reusing the page preview; the stored position of the passage decides which one is meant when the same text stands on the page more than once; originals stay read-only. The page pane was split off into M15-T26.
  - **Done when:** the marked place is right on the synthetic contracts of each source; a passage that cannot be found, or cannot be told apart, gives the page without a mark; the search preview behaves as before; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – a service shows the page of a read value with its passage marked, for text PDFs, scans and Word files; 390 of 390 passages of the tuning contracts marked, none wrong; no mark when the page cannot say which one is meant; real OCR and the layout with Word itself still to be looked at in M15-T26 → D-061, D-067, D-114

- [x] **M15-T26 · Page pane beside the contract**
  - **Files:** `src/docsearch/gui/viewmodels/`, `src/docsearch/gui/views/`, `src/docsearch/gui/widgets/`, tests
  - **Depends on:** M15-T24
  - **Do:** choosing a field opens its page beside the detail with the passage marked; the drawing of a page is shared with the Search tab's preview.
  - **Done when:** page tests; a page without a mark says so in VI and EN; the Search preview looks and behaves as before; screenshots (VI + EN, light and dark) reviewed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – page pane beside the contract with the chosen value marked; 34/34 passages on clean OCR scans and 34/34 in Word's own layout; page drawing shared with the Search preview; full check OK, 8667 tests

### Invoices without XML

- [x] **M15-T12 · Word boxes with confidence**
  - **Files:** `src/docsearch/domain/preview.py`, `src/docsearch/ocr/tesseract_engine.py`, `src/docsearch/fields/layout.py`, tests
  - **Depends on:** M15-T05
  - **Do:** an optional confidence on a word box, filled from the TSV that is already read; a layout helper that groups boxes into lines and columns and finds the value beside or below a label.
  - **Done when:** the preview behaves as before; layout tests on one- and two-column pages and on a skewed scan; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – word boxes carry OCR confidence; layout helper finds the value beside or below a label on two-column, boxed, bilingual and skewed pages; 12 of 12 values right on 6 OCR scans of a fictional invoice; full check OK

- [x] **M15-T19 · Synthetic invoice layouts**
  - **Files:** `src/docsearch_testkit/invoice_layouts*.py`, CLI entry, tests
  - **Depends on:** M15-T02
  - **Do:** invoice PDFs and scans in real-world layouts (two columns, boxed, bilingual labels, label above value) from the M13 synthetic invoices, with the truth format of M15-T02 and the same tuning / held-out split; look-alikes (receipts, delivery notes, quotes). Split off M15-T02.
  - **Done when:** deterministic for a seed; at least 6 layout families, a third held out; text and truth agree in every PDF; the held-out guard covers them; hygiene test passes; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – 2026-12-24 – 8 tuning layouts with 5 wordings, 4 held-out, 4 gate, and look-alikes, as text PDFs and scans with their true values; contract set bytes unchanged; 1 fix round; full check OK

- [x] **M15-T13 · Invoice reader**
  - **Files:** `src/docsearch/fields/invoices/`, `src/docsearch/fields/base.py`, tests
  - **Depends on:** M15-T03, M15-T05, M15-T12, M15-T19
  - **Do:** recognise an invoice from its page text and read the invoice fields of the table from the word boxes, with levels, page, passage and box. Not registered in the product yet. (The field pass and the XML links were split off into M15-T27.)
  - **Done when:** invoice targets of the gate met on the tuning families for text and scan; look-alikes and contracts are not claimed; contract results unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – reads invoices without XML from text PDFs and scans, with certainty, page and place; not switched on yet (M15-T27). 12 tuning layouts: text recall 1.00, scans 0.92, no wrong sure value, look-alikes refused; contract results unchanged. Held-out layouts: 8 of 16 recognised, recall 0.16 (text) and 0.12 (scans), no wrong sure value, so the gate target is not in reach on unseen layouts yet; 3 fix rounds and a last fix by the orchestrator → D-118

- [x] **M15-T27 · Invoice records in the field pass**
  - **Files:** `src/docsearch/services/field_pass*.py`, `src/docsearch/services/container.py`, `src/docsearch/index/field_pass_queries.py`, `src/docsearch/services/passage.py`, tests
  - **Depends on:** M15-T07, M15-T13
  - **Do:** give the pass the word boxes of invoice candidates (text layer, or a second OCR of at most three pages, outside the write transaction, stoppable between pages); register the reader and raise the rules version; no read of a PDF linked to an XML, and a read as soon as the link is gone; the passage view uses the stored box. Split off M15-T13; the list went to M15-T28.
  - **Done when:** tests: a text and a scanned invoice get a record with boxes; a linked PDF gets none; the pass stops between OCR pages and resumes; a changed or missing file is left for later; contract results are unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-24 – invoices without XML are read by the background pass: word boxes of at most three pages (text layer or OCR), no transaction open meanwhile, stop after one page; PDFs linked to an XML are left out and read once the link is gone; a stored box is marked on the page; rules version 4; no fix round, small fixes by the orchestrator; the list went to M15-T28

- [x] **M15-T28 · One invoice list over XML and PDF, never counted twice**
  - **Files:** `src/docsearch/index/`, `src/docsearch/domain/`, `src/docsearch/services/invoice_list.py`, tests
  - **Depends on:** M15-T06, M15-T27
  - **Do:** list columns and parties for invoice records; a combined list, count and totals over XML and PDF records. A PDF is hidden when it is linked to an XML (in either arrival order) or is the same invoice as an XML in any folder. Copies among PDFs stay rows and count once (as D-117). Totals hold only invoices whose identity and amounts are settled. Nothing visible changes yet (M15-T14). Split off M15-T27; the checks went to M15-T29.
  - **Done when:** no-double-count tests in both arrival orders, for a PDF in another folder, for several matching PDFs and for a scan next to its text PDF; the XML rows and totals equal the M13 results; a list query on 50,000 records stays below 0.2 s (p95); `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – one list, count and totals over XML and PDF invoices; a PDF that is the same invoice as an XML is hidden, copies count once, uncertain amounts are only "to check"; 25,000 + 25,000 records: p95 0.07 s; XML rows and totals equal M13; 1 fix round and a last fix by the orchestrator; checks and late scans went to M15-T29 → D-119

- [x] **M15-T29 · Invoice checks on read fields, and links for late scans**
  - **Files:** `src/docsearch/invoices/checks/`, `src/docsearch/index/`, `src/docsearch/services/`, tests
  - **Depends on:** M15-T28
  - **Do:** the M13 checks on the fields that exist (a rule with a missing input gives no flag), stored with the record and renewed after an answer; the flag filter covers PDF records; invoices of a folder are linked again when a scan there got its text after the last linking. Split off M15-T28.
  - **Done when:** tests per check with missing inputs; flags follow an answer; a scan read after its XML is linked and hidden; the M13 flags are unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – tax code, total, date and words checks on invoices read from PDFs and scans, only on settled values, stored with the record and renewed after every answer; the flag filter covers them; a scan whose text arrives after its XML is linked; M13 flags unchanged; list p95 below 0.09 s; no fix round → D-119

- [x] **M15-T31 · Fresh held-out invoice layouts; the old ones become tuning layouts**
  - **Files:** `src/docsearch_testkit/invoice_*.py`, `tests/unit/testkit/`, skill `docsearch-test-data`
  - **Depends on:** M15-T19
  - **Do:** at least 6 new invoice layouts and 2 look-alikes, drawn by an agent that has not read the reading rules, varied like real invoices (place and wording of the title, one or two languages, tables or loose lines for the parties, totals blocks, several pages), guarded like the present ones. The present held-out layouts, whose errors were looked at by shape (D-118), move to the tuning split. The gate layouts are not opened.
  - **Done when:** deterministic for a seed; text and truth agree in every file; the guard covers the new files; the other files of the set are byte-identical; no reading result of the new set is looked at; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – 6 new unseen invoice layouts and 2 look-alikes, drawn by an agent that had not read the rules; the first unseen set is tuning material now, left out of the target until M15-T30; 78 other files byte-identical; no fix round → D-115

- [x] **M15-T32 · Realistic tuning layouts for invoices**
  - **Files:** `src/docsearch_testkit/invoice_*.py`, `tests/unit/testkit/`, skill `docsearch-test-data`
  - **Depends on:** M15-T31
  - **Do:** at least 12 tuning layouts and 3 look-alikes modelled on how common Vietnamese invoice programs print, covering what the present ones lack: labels without a colon, a label above its value, labels in a column, title and serial block side by side, bilingual labels on two lines, tables by rate, amounts with spaces, long names. Families of the first held-out set that no real invoice looks like are marked as such and stay out of the tuning target.
  - **Done when:** every feature of the brief's list is shown by at least two layouts; text and truth agree in every file; the other files are byte-identical; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – 12 realistic tuning layouts and 3 look-alikes; every layout shows the contents an invoice must have, no value before its label, no table line on a text; 3 unrealistic families of the first unseen set count for no target; 232 other files byte-identical; 1 fix round → D-115

- [x] **M15-T30 · Wider invoice reading rules**
  - **Files:** `src/docsearch/fields/invoices/`, `src/docsearch/fields/layout_labels.py`, tests
  - **Depends on:** M15-T13, M15-T32
  - **Do:** the reader recognises only 8 of 16 invoices of the first held-out set, so the gate would fail. Widen the recognition and the labels against the tuning set only (`NOT_LEARNED_YET` is emptied). Real invoice PDFs with their XML in the real-data folder, if the owner gives some, are measured by the orchestrator as counts.
  - **Done when:** the gate targets hold on the tuning set; the fresh held-out set is measured once afterwards by the orchestrator (counts only) and reported; no wrong sure value; look-alikes refused; contract results unchanged; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – wider rules; tuning set: text precision and recall 0.997, scans recall 0.92, no wrong sure value, look-alikes refused, contract results unchanged. Fresh unseen layouts, measured once: 24 of 24 recognised (before: half), look-alikes refused, text precision and recall 0.914, scans recall 0.80, so the gate target is not reached there yet; 15 of 22 wrong sure values are the currency, missing in the truth (seen on the 12 text cases), 7 form numbers unchecked (M15-T33); 1 fix round → D-120

- [x] **M15-T33 · Complete truth for the unseen and gate invoices**
  - **Files:** `src/docsearch_testkit/invoice_held_out*.py`, `invoice_gate*.py`, their tests
  - **Depends on:** M15-T30
  - **Do:** an agent that has not read the reading rules compares every page of the unseen and gate layouts with its truth and adds each printed field the truth lacks, by the convention of the tuning layouts (a currency mark after the total, a labelled form number, a form digit joined to the serial). No drawing changes. It also reports layouts no real invoice looks like. The orchestrator then measures the unseen set again, as counts; the gate set stays unmeasured until M15-T18.
  - **Done when:** a test checks that every printed form, serial, number and currency is in the truth; PDF bytes are identical; both results stand in D-120; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – 28 printed values added to the truth of the unseen invoices, none missing in the gate set; a date is required only where one is printed; documents byte-identical. Same rules measured again: text precision 1.000 and recall 0.909, scans precision 0.94 and recall 0.78, no wrong sure value; 3 of 4 gate invoices look unreal (M15-T35); no fix round → D-120

- [x] **M15-T35 · Realistic gate invoices**
  - **Files:** `src/docsearch_testkit/invoice_gate*.py`, `tests/unit/testkit/`, skill `docsearch-test-data`
  - **Depends on:** M15-T33
  - **Do:** an agent that has not read the reading rules replaces the 3 gate invoices no real invoice looks like (D-120) with realistic ones, each with a complete truth. The realistic gate invoice and the look-alike stay. The gate targets do not change, and nothing is measured before M15-T18.
  - **Done when:** every gate invoice prints the contents an invoice must have, with a test; the other documents are byte-identical; the orchestrator has not seen the layouts; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – 2026-12-25 – 3 unreal gate invoices replaced by realistic ones (one with two pages), required contents tested on every draw; first drafts were too close to existing layouts and were redrawn; other documents byte-identical; the reader was not run on the gate set, targets unchanged; one fix round → D-120

- [x] **M15-T14 · PDF invoices in the command line, JSON and export**
  - **Files:** `src/docsearch/services/invoice_list.py`, `invoice_records.py`, `invoice_export.py`, `src/docsearch/cli/commands/invoices_*.py`, `fields_cmd.py`, `docs/cli-json.md`, tests
  - **Depends on:** M15-T10, M15-T26, M15-T29
  - **Do:** the source filter and mark, "needs checking", totals as designed, show and answers for invoices read from PDFs, export with source and level columns; the JSON of `invoices` gets schema version 2.
  - **Done when:** results with source XML equal the M13 results; totals tests with unchecked records; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – `invoices list|show|export` cover XML invoices and invoices read from PDFs and scans, with `--source` and `--needs-checking`; amounts to check are marked and counted beside the totals, never added; `fields` answers them by `r12` or path; list JSON version 2; one fix round, and the parity test of the agent tool asks for XML invoices until M15-T15 → D-121

- [x] **M15-T34 · PDF invoices in the app: view model**
  - **Files:** `src/docsearch/gui/viewmodels/`, `src/docsearch/gui/i18n/`, `tests/gui/`, `tests/parity/`
  - **Depends on:** M15-T14
  - **Do:** the invoices view model reads the combined list with a source filter, "needs checking" and totals as in the command, shows a PDF record in full and answers its fields as for contracts. The screen still lists XML invoices only (split from the screen, M15-T36, as M15-T11 and M15-T23 were).
  - **Done when:** the parity test covers all sources; the screen is unchanged with the default filters; texts in both languages; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – the invoices view model reads the combined list, shows a PDF record in full and answers its fields with the shared answer flow; parity with the command for every source, before and after an answer; the screen still lists XML invoices only until M15-T36; one fix round (double click while an invoice loads); 13965 tests OK

- [x] **M15-T36 · PDF invoices in the app: screen**
  - **Files:** `src/docsearch/gui/views/`, `tests/gui/`, the screenshot skill
  - **Depends on:** M15-T34
  - **Do:** the Invoices list shows all sources with a source filter and mark, "needs checking" and the amounts left out of the totals; the detail of an invoice read from a PDF has its fields, the answers and the page beside it, as for contracts.
  - **Done when:** the default lists all sources, in parity with the command; keyboard and both languages work; screenshots reviewed; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – the Invoices tab lists XML, PDF and scan invoices with a source filter and answers PDF values beside their page, on a pane shared with contracts; totals hidden while a record is open (D-122); two fix rounds; 14079 tests OK

- [x] **M15-T15 · Agent tools**
  - **Files:** `src/docsearch/agent_tools/`, `docs/agent-tools.md`, tests
  - **Depends on:** M15-T09, M15-T14
  - **Do:** a read-only `get_contracts` tool and the source and level in `get_invoices`, behind the M12 access rules; without text access only file details, document type and counts of fields to check.
  - **Done when:** tool results equal the CLI JSON; the canary leak test covers every new field; no tool can confirm or correct; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – `get_contracts` and `get_invoices` over XML, PDF and scans equal the command's JSON; without text access only file details and counts, proven for all 25 field names; `document_id` now opens the right file (D-123); 14163 tests, one unrelated time limit missed, that part run again: OK (M15-T37)

- [x] **M15-T37 · Scan readers stop quickly when the indexer is gone**
  - **Files:** `src/docsearch/jobs/`, `tests/integration/test_worker_orphans.py`
  - **Depends on:** –
  - **Do:** find why a scan reader sometimes needs about 5 seconds, not a fraction of one, to stop after the indexer is killed (`test_busy_workers_take_no_more_pages_when_the_indexer_is_killed` failed once in a full check at its 5 second limit, and 2 of 6 runs alone were slow). To check first: the 5 second wait for a locked index. The forced end after 10 seconds works.
  - **Done when:** the cause is known from a measurement and fixed, or the limit of the test follows from the design, with the reason written down; 20 runs of the test pass; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – the cause is the readers' low priority while other programs use the whole processor, not a locked index; the test now counts pages taken after the indexer's end and catches a reader that goes on; first version: 15 of 15 runs, then one error in 3 busy runs (a second 5 s wait, fixed); final version: 5 of 5 busy and 3 of 3 normal runs; CHECK OK: 14164 tests before that last wait was raised, the affected part run again: OK

- [x] **M15-T16 · Real-document measurement and speed**
  - **Files:** `tests/accuracy/`, `tests/performance/`, `docs/decisions.md`, tests
  - **Depends on:** M15-T14, M15-T20, M15-T40, M15-T41, M15-T42
  - **First measurement (2026-12-27, rules version 6, 15 real files, 14 different; truth filled in by an AI agent from the documents and confirmed by the owner):** sure precision 0.969 (63 of 65, target 0.95 met); all read values precision 0.709, recall 0.521; text 18 of 18 values right, Word 38 of 60, scans 17 of 62 with 30 wrong or not in the document; one of 15 is not a contract but was read as one. After M15-T39 and T40 these files are no longer unseen, so the later figures say less about other contracts.
  - **Do:** run the harness on the owner's checked contracts, and on invoices with XML when supplied; measure the list query, the field pass per file and memory; record the certainty limits as a decision. If real numbers miss the target, add fix tasks; the target is not lowered silently.
  - **Done when:** aggregate results recorded here; speed and memory budgets met; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – one command scores the reader on the owner's checked contracts, another measures speed. Real contracts (counts only; the rules were improved from these files): sure values 91 of 91 right, all values 135 of 140 (scans 57 of 62, text 18 of 18, Word 60 of 60); the first run on unseen files stays the figure for other contracts: sure 63 of 65. 50,000 contracts on a quiet PC: list p95 0.078 s after M15-T42, totals 0.27 s, reading the fields 57 ms a file, peak memory 137 MiB; the budget was missed on a busy PC (0.24 s). No real invoice PDFs with XML were supplied, so they are not measured. D-129. CHECK OK: 14334 tests

- [x] **M15-T17 · Guides, README and pictures**
  - **Files:** `docs/user-guide*.md`, `docs/features.md`, `README.md`, `docs/img/gui/`, `requirements/DocSearch.md`
  - **Depends on:** M15-T15
  - **Do:** explain levels, confirming and what totals include (VI + EN); re-record the demo pictures on the showcase archive.
  - **Done when:** frames looked at; hygiene and docs tests pass; `scripts/check.ps1` passes.
  - **Result:** 2026-12-25 – both guides, the feature page, README and requirements describe contracts and invoices read from PDFs and scans, how sure a value is, the answers and what the totals include; all public pictures taken again and looked at, the Contracts picture is new and stops on a tax code; review corrected which PDF invoices enter a total; CHECK OK: 14168 tests before that text correction, guide and hygiene tests run again: OK; one screenshot test missed its time limit while another program used the whole processor, run again alone: OK

- [x] **M15-T38 · Party names without the representative**
  - **Files:** `src/docsearch/fields/`, `src/docsearch_testkit/` (tuning contracts only), tests
  - **Depends on:** –
  - **Do:** a line such as "Bên A (bên cho thuê): Công ty ..., do bà ..., Giám đốc, đại diện." gives a party name that takes in the representative, and it is marked sure (seen on the showcase lease, M15-T17). End the name before the representative, or mark it "to check" (as D-118 does for invoice names); add the wording to a tuning family; raise the rules version so stored fields are read again.
  - **Done when:** the showcase lease gives both company names alone or marked to check; no wrong sure name on the tuning families, recall not lower; held-out and gate layouts not opened; `scripts/check.ps1` passes.
  - **Result:** 2026-12-26 – both company names of the showcase lease are read alone and sure; no wrong sure party name on the tuning contracts; text recall 1.0 to 0.967 because the new wording made the set harder (one name lost to a line break, not read wrong), floor 0.95 kept; held-out and gate layouts not opened; D-124. Full check: 14185 tests, 6 failed while another project used the whole PC, all 6 passed when run again on the same code

- [x] **M15-T39 · Labels with a tab, bidder and investor headings, performance period**
  - **Files:** `src/docsearch/fields/`, `src/docsearch_testkit/` (tuning contracts only), tests
  - **Depends on:** –
  - **Do:** three causes explain every value missed in the 6 real Word contracts (first measurement of M15-T16, 2026-12-27): a tab or spaces between a label and its colon hide the tax code; a party heading such as "Nhà thầu (Bên bán):" or "Chủ đầu tư (Bên mua):" is not known; "Thời gian thực hiện hợp đồng: 180 ngày" is not read as a duration. Read all three; the role is the "Bên ..." in the brackets. Add the wordings to a tuning family; raise the rules version. Trying the three on the real files gave 60 of 60 Word values right instead of 38, but on scans the heading alone made sure values worse (9 right and 2 wrong became 5 and 6): on scans a party found this way must not make a wrong value sure.
  - **Done when:** the new wordings are read in text and Word tuning contracts; no wrong sure value on the tuning families, recall not lower; measured again on the real contracts by the orchestrator (counts only): Word at least 58 of 60 right, sure precision of all real files not lower than 0.969; held-out and gate layouts not opened; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – bidder and investor headings, labels with a tab, and terms in article headings are read; the wrapped end of an address or bank line is no party. Real contracts, the files the rules were written from (counts only): Word 60 of 60 right (38 before), text 18 of 18, scans 24 of 62 (17 before), sure values 83 of 83 right. Tuning recall text 0.985, Word 1.000, scans 0.932, no wrong sure value. Review also fixed a signature line read as a party and a signer read as a third party; one fix round; D-127. The slow tuning test of confidentiality has failed since M15-T38 and gets its own task (T41). Full check: 14237 tests, 2 of 66 parts failed on time limits while the PC was busy, both passed when run again on the same code

- [x] **M15-T40 · Parties and headings of scanned contracts**
  - **Files:** `src/docsearch/fields/`, `src/docsearch_testkit/` (tuning contracts only), tests
  - **Depends on:** M15-T39
  - **Do:** on the 7 real scans 17 values are right, 30 wrong or not in the document, 45 not right or missed (2026-12-27). Seen causes: the wrapped end of an address or of a bank branch is taken for a party name, and tax codes then go to the wrong party (the 2 wrong sure values); a long contract number is cut; titles and names lose accents; a contract guarantee letter is read as a contract; the date of the main contract or of an attached authorisation is taken. Fix what rules can fix; what stays doubtful is marked to check. The more careful OCR model was tried and does not help (13 right instead of 15 on the same 10 pages, 6.2 s a page instead of 3.4 s).
  - **Done when:** no address or bank line becomes a party on the tuning scans; a guarantee letter is refused (tuning look-alike); measured again on the real contracts (counts only) with fewer wrong values and no wrong sure value; held-out and gate layouts not opened; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – damaged contract scans are read: joined role words, split contract numbers, lost accents of fixed phrases, a tax code at the top of the next page, all marked to check; the signing date is the one after "Hôm nay"; a guarantee letter is no contract. Real contracts, the files the rules were written from (counts only): scans 57 of 62 right (24 before) with 2 wrong, both to check; text 18 of 18, Word 60 of 60, sure values 91 of 91 right. Slow tuning tests: all pass but confidentiality (T41). Review fixed eight defects directly, no fix round; D-128. CHECK OK: 14315 tests

- [x] **M15-T41 · A role in brackets that wraps onto the next line**
  - **Files:** `src/docsearch/fields/finders/`, tests
  - **Depends on:** M15-T39
  - **Do:** the slow tuning test of the family `confidentiality` has failed since M15-T38 (text recall 0.667, floor 0.80): the line "<name>, do ông ..., Giám đốc, đại diện (sau đây gọi là "Bên B")" wraps before or inside the bracket, and the party is missed. Read a bracket that ends on the next line. The daily check leaves slow tests out, so a task that changes reading rules must also run `tests/accuracy/test_contract_fields.py`; write that into the review checklist.
  - **Done when:** every test of `tests/accuracy/test_contract_fields.py` passes with its floors unchanged; no wrong sure value on the tuning families; real contracts not lower than after M15-T40 (counts only); held-out and gate layouts not opened; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – a role in brackets that goes on onto the next line gives its party, with name, role and tax code. All 30 tests of the slow contract accuracy file pass, confidentiality too, floors unchanged. Real contracts (counts only) as after T40: scans 57 of 62 right, text 18 of 18, Word 60 of 60, no wrong sure value. Review fixed one loss directly: a role whose bracket is never closed is still read; no fix round. The review checklist now names the slow accuracy tests. CHECK OK: 14330 tests

- [x] **M15-T42 · Fast contract list with a party filter or "needs checking"**
  - **Files:** `src/docsearch/index/field_filters.py`, `src/docsearch/index/migrations/`, `tests/performance/test_contract_speed.py`, tests
  - **Depends on:** –
  - **Do:** the first speed measurement of M15-T16 on 50,000 contracts misses the budget: p95 0.30 to 0.35 s instead of 0.2 s. The page is quick; the count behind it is not: about 0.31 s with a party filter, which looks up the parties once per contract, and 0.18 s with "needs checking", which has no index. Collect the matching contracts once, and add an index. Tried by the orchestrator: p95 0.08 s in three runs.
  - **Done when:** p95 < 0.2 s for 50,000 contracts with every sort and filter; the same rows, order and counts as before; an index of the version before opens with its records and answers kept; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – the matching contracts are collected once and "needs checking" has an index (migration 0017). 50,000 contracts, 60 queries, two runs: p95 0.09 and 0.10 s (0.30 and 0.35 s before, budget 0.2 s), totals 0.3 s, reading the fields 59 to 62 ms a file, peak memory 137 MiB; the invoice list stays at 0.05 to 0.06 s. Rows, order and counts as before; an index of version 16 keeps its records and answers and reads nothing again. No fix round. CHECK OK: 14333 tests

- [x] **M15-T43 · Realistic unseen contracts**
  - **Files:** `src/docsearch_testkit/contract_*.py`, `tests/unit/testkit/`, skill `docsearch-test-data`
  - **Depends on:** –
  - **Do:** as M15-T33 and M15-T35 did for invoices. An agent that has not read the reading rules checks every held-out and gate contract: is each printed field in its truth, and does a real contract look like this? It replaces unreal ones and completes the truth. It then draws at least 6 new held-out contract layouts and 2 look-alikes; the present held-out ones move to the tuning set. The gate layouts are not measured.
  - **Done when:** every contract prints what a contract must have, with a test; the tuning documents are byte-identical; the orchestrator has not seen the new layouts; the new held-out set is measured once (counts only); `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – 6 new unseen contracts and 2 look-alikes, written without knowing the rules; all 5 gate contracts lacked something a signed contract has and were replaced; the old unseen ones are tuning contracts, not learned yet. The truth of 105 party roles was brought to the convention of the tuning contracts. New unseen set, rules version 9: 35 of 42 recognised, look-alikes refused, text and Word recall 0.476, sure 89 of 114 right (0.781), scans recall 0.427; the gate set was not measured. New task M15-T46; D-130. CHECK OK: 14486 tests

- [x] **M15-T44 · Wider reading rules for contracts: header and parties**
  - **Files:** `src/docsearch/fields/contracts/`, `src/docsearch/fields/finders/`, tests
  - **Depends on:** M15-T43, M15-T46
  - **Do:** at the first gate measurement only 11 of 21 unseen contracts were recognised, recall was 0.21 and 3 of 26 sure values were wrong. On the 23 tuning contracts not learned yet the rules of version 9 give recall 0.496 and 53 of 343 sure values wrong, close to the unseen set. Widen recognition, number, signing date, and the role, name and tax code of the parties, sure values first: a wrong value must not be sure. Split in two on 2026-12-28; the values, payment terms and periods are M15-T47.
  - **Done when:** on every tuning contract, learned or not, these fields have sure precision ≥ 0.98 and recall ≥ 0.95; look-alikes refused; the learned families and the real contracts not lower than in M15-T16; `scripts/check.ps1` passes.
  - **Result:** 2026-12-29 – recognition, number, signing date and parties read on realistic layouts. On the 23 tuning contracts not learned before (text): 69 of 69 recognised, number and signing date all found, no wrong sure value in these fields, one firm under two roles missed; all fields 0.75 found (0.50 before). Look-alikes refused; learned families unchanged; real contracts 135 of 140, all sure values right; reading as fast as before. Rules version 10; D-131. CHECK OK: 14965 tests

- [x] **M15-T47 · Wider reading rules for contracts: value, payment terms and period**
  - **Files:** `src/docsearch/fields/contracts/`, tests, `src/docsearch_testkit/contract_gen.py`
  - **Depends on:** M15-T44
  - **Do:** 36 of the 53 wrong sure values are payment terms that take in the lines around them. Read the payment sentence alone, the value of a table or of a named sum, durations in words and digits and those until the duties are done, and dates in any usual form. Empty `NOT_LEARNED_YET`.
  - **Done when:** the gate targets hold on the whole tuning set; the held-out set is measured once afterwards and reported; no wrong sure value; look-alikes refused; the real contracts not lower than in M15-T16; `scripts/check.ps1` passes.
  - **Result:** 2027-01-01 – the payment sentence instead of the whole article, values of tables and named sums, durations in words and digits, and usual start and end dates are read; payment terms are always to check. Tuning contracts: recall 0.998 (text, Word) and 0.934 (scans), no wrong sure value, look-alikes refused. Real contracts 135 of 140, all 89 sure values right. Unseen contracts, measured once: recall 0.584 (text) and 0.599 (Word), 13 wrong sure values per source left, all party roles and names, so M15-T49 and M15-T50 were added. Rules version 11; 3 fix rounds; D-132. CHECK OK: 15200 tests

- [x] **M15-T46 · Realistic tuning contracts**
  - **Files:** `src/docsearch_testkit/contract_real_*.py`, `contract_gen.py`, `tests/unit/testkit/`, skill `docsearch-test-data`
  - **Depends on:** M15-T43
  - **Do:** as M15-T32 did for invoices. An agent that has read neither the reading rules nor the held-out and gate contracts writes at least 12 realistic tuning contracts and 3 look-alikes with a complete truth, of the kinds, headings, wordings and lengths Vietnamese companies use. The rules of M15-T44 are written from these.
  - **Done when:** every contract has the contents of a signed contract, tested on every draw; all other documents are byte-identical; `scripts/check.ps1` passes.
  - **Result:** 2026-12-28 – 18 contracts of nine kinds and 3 look-alikes, 39 pages in one draw, each feature in two or more contracts; dates, opening lines, party letters, wages and signers are tested on every draw; 420 other tuning files byte-identical. CHECK OK: 14855 tests

- [ ] **M15-T45 · Invoice values missed on unseen layouts**
  - **Files:** `src/docsearch/fields/invoices/`, `src/docsearch_testkit/invoice_*.py`, tests
  - **Depends on:** –
  - **Do:** at the first gate measurement the unseen invoices were all recognised with no wrong sure value, but recall was 0.909 for text (target 0.97) and 0.779 for scans (target 0.90). Move these layouts to the tuning set, find the missed values, widen the rules, and draw a fresh unseen set with an agent that has not read the rules.
  - **Done when:** the gate targets hold on the tuning set; the fresh set is measured once afterwards and reported; contract results unchanged; `scripts/check.ps1` passes.
  - **Result:** _–_

- [x] **M15-T48 · Faster test runs**
  - **Files:** `.claude/skills/docsearch-phase/`, `docsearch-skill-authoring/scripts/skill_lint.py`, `.claude/agents/docsearch-implementer.md`, `src/docsearch_testkit/pdf_bytes.py`, `tests/gui/conftest.py`, `tests/unit/fields/`
  - **Depends on:** –
  - **Do:** the owner asked for faster development; the full check took 25 minutes on a busy PC. Find what is slow and remove wasted work only: no test, assertion or check is dropped.
  - **Done when:** the same tests run; generated files are byte-identical; time before and after is reported; the full check passes.
  - **Result:** 2026-12-29 – the full check does the same tests in less time: 1,542 s before; 1,157 s with other programs running and 632 s on a quiet PC after. Leftover GUI windows are deleted after each test, the test-data PDF writer measures its font once (same bytes), tuning tests generate only what they read, and chunks are balanced by recorded run time. One history menu test that depended on an earlier test repaired. CHECK OK: 14973 tests

- [ ] **M15-T49 · Fresh unseen contracts; the present ones become tuning contracts**
  - **Files:** `src/docsearch_testkit/contract_held_out*.py`, `contract_gen.py`, their tests
  - **Depends on:** M15-T47
  - **Do:** the present unseen set has been measured with rules versions 9 and 11 and is used up. As in M15-T43: an agent that has not read the reading rules writes at least 6 new unseen contracts and 2 look-alikes, as varied as signed contracts are; the present ones move to the tuning set, in `NOT_LEARNED_YET`. The gate set is not touched.
  - **Done when:** the realism and held-out guard tests cover the new contracts; the orchestrator has not opened them; nothing is measured on them before M15-T50; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M15-T50 · Contract rules: parties, duration, value and payment terms on the moved contracts**
  - **Files:** `src/docsearch/fields/`, tests
  - **Depends on:** M15-T49
  - **Do:** on the unseen set of M15-T47 8 of 30 sure party roles and 5 of 30 sure party names were wrong, no duration was found and the value only in 6 of 18. Find the causes on the contracts M15-T49 moved to the tuning set; a wrong value must not be sure. Decide with the owner from the figures whether payment terms may be sure again (D-132).
  - **Done when:** the gate targets hold on the whole tuning set; the new unseen set is measured once afterwards and reported; no wrong sure value on the tuning set; look-alikes refused; the real contracts not lower; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M15-T18 · Gate: document fields**
  - **Files:** `docs/plan/M15-document-fields.md` (gate result)
  - **Depends on:** M15-T01 … M15-T17, M15-T19 … M15-T50
  - **Do:** run skill `docsearch-milestone-gate` against the gate above; the gate set of M15-T21 and the held-out layouts are measured here.
  - **Done when:** every gate criterion is measured and passes; results recorded below.
  - **First measurement (2026-12-28, rules version 9, held-out layouts, counts only): not passed.** Contracts: 11 of 21 recognised, look-alikes 0 of 14 read; text and Word each precision 0.897, recall 0.211, sure 23 of 26 right (0.885); scans precision 0.571, recall 0.098, no sure value. Targets: sure 0.98, recall 0.85. Invoices: 24 of 24 recognised, look-alikes 0 of 8 read; text precision 1.000 and recall 0.909 (targets 0.99, 0.97); scans recall 0.779 (target 0.90), sure 42 of 42 right. The gate set was not opened, as it can be measured only once. Fix tasks: M15-T43 to M15-T45; the targets stay.
  - **Result:** _–_

## Inputs from the owner

- [x] D-114 confirmed (2026-12-23).
- Check the fields of about 15 real contracts on an Excel sheet. M15-T03 builds the sheet tool; the sheet itself is made after M15-T20, when it can be filled in with what DocSearch read, so the owner mostly ticks right or wrong. Needed for M15-T16.
- Real invoice PDFs with their XML (same request as M13) – without them the invoice targets are proven on synthetic layouts only, and the gate result says so.
