# DocSearch – Architecture

Living document. Update it in the same change as any code that alters layers, interfaces, schema or process model.
Requirements: [../requirements/DocSearch.md](../requirements/DocSearch.md). Decisions: [decisions.md](decisions.md).

## 1. Layers and dependency rule

```
 Interfaces     cli/            gui/                       (no business logic)
                   \             /
                  agent_tools/                             (agent tools, M12; cli/gui may use them)
                        |
 Application        services/                              (use cases; the only API for cli/gui)
                 /    |     |     \        \
 Infrastructure scanning/ extractors/ ocr/ jobs/ index/ search/ platform/ accuracy/ archives/ invoices/ fields/
                 \    |     |     /        /
 Core            text/   domain/   config/   common/       (pure, no I/O except common/fs)
```

- A module may import only from its own layer's package or from layers **below** it.
- Infrastructure packages do not import each other, except: `jobs` → `index` (queue tables), `extractors` → `ocr` is **not** allowed (the service decides when to OCR).
- `search` does not import `index`: it defines a `MatchStore` protocol and `services/search.py` injects `index/search_queries.py` (`SqlMatchStore`, all search SQL); shared types `MatchScope`/`PageMatch` live in `domain/models.py` (D-031). File-level search (D-066, M8-T11): `search/file_groups.py` (`run_file_search`) pages over files with the same store (`count_files`, `fetch_files`, `fetch_in_files`, `file_ids_with_match`, `page_locations`); `SearchService.search_files` returns `FileGroup`s (best hit + up to 20 hits per file). Sort (M11-T03, D-080): `SortOrder` (relevance, newest, oldest by `files.mtime_ns`) orders the exact tier of both searches through fixed ORDER BY texts; the fuzzy tier follows in its own order. The service (M11-T04) takes `match`, `sort` and `period` on `search`/`search_files` (a period sets the base dates; an inline `date:`/`year:` wins; `today` is injected) and offers `is_browse`/`browse`; the interfaces ask `is_browse` and call one or the other. Snippet and hit building live in `services/search_support.py`. Browse: a query with no words but a filter lists files via `search/browse.py` (`run_browse`, `BrowseStore`) and `index/browse_queries.py` (`SqlBrowseStore`, files with stored pages only, no snippet); the scope SQL is shared from `index/scope_sql.py`. Both interfaces group by default and use this one service call: the CLI (`cli/commands/search_cmd.py`, printing in `search_print.py`) has `--group/--no-group`, and the Search tab shows the same groups as expandable rows (its "Group by file" toggle switches to the flat list).
- Enforced by `import-linter` contracts in `pyproject.toml`; `scripts/check.ps1` runs them.

## 2. Package map

```
src/docsearch/
  common/        errors.py, hotkey_text.py (shortcut text, M14-T12), logging.py, paths.py (app data dirs), fs.py (long paths, safe read-only open,
                 temp-file rules), hashing.py (streaming BLAKE2b), timing.py, retry.py,
                 observable.py (observer list for view models; generic, used by every view model)
  domain/        models.py (FileRecord, PageText, ExtractedPage, SearchHit, RunSummary…),
                 enums.py (FileKind, TextSource, FileState, JobState, FailureReason, OcrMode),
                 search_spec.py (SearchMode, MatchType, Period, FilterSpec; M5-T06, M11; re-exported by search/query.py),
                 saved_search.py (SavedSearch, SavedSearchKind: saved and recent searches, M5-T06),
                 document_fields.py (ReadField, FieldAnswer, DocumentField, DocumentRecord: contract and invoice fields, M15-T01, D-114)
                 invoice_record.py (refs of the invoice list: `12` XML, `r12` record; parse_ref, ref_of; InvoiceRecordDetail; M15-T14)
  config/        settings.py (dataclass model + defaults), loader.py (TOML read/validate/write)
  text/          normalize.py (NFC, case, diacritics + language fold maps; offset-preserving), typed_values.py (parse_date, parse_amount for dates and amounts read from text; moved from accuracy/ in M15-T10),
                 finance.py (amounts, dates, codes → canonical tokens, using language rules),
                 numbers.py (split_number, calendar_date: shared by finance and the field finders; M15-T05),
                 snippet.py (highlight helpers on original text)
    languages/   base.py (LanguagePack protocol + registry), vi/ (đ fold, VNI/TCVN3 legacy fonts,
                 Vietnamese amount/date words), en/ — one sub-package per language (see §8)
  scanning/      walker.py (streaming os.scandir), sniff.py (magic bytes → FileKind),
                 changes.py (stat diff vs DB → ChangeSet events)
  extractors/    base.py (Extractor protocol + registry), pdf.py, pdf_classify.py (text vs scanned page),
                 docx.py + docx_text.py (M4-T01), doc_word_com.py, doc_libreoffice.py, xlsx.py (M7)
  ocr/           base.py (OcrEngine protocol + registry), pymupdf_engine.py, tesseract_engine.py,
                 preprocess.py (pluggable steps), confidence.py, searchable_copy.py
  index/         db.py (connection, pragmas), migrations/ (NNNN_*.sql), migrate.py,
                 repositories.py (files, pages, removed_files, failures, runs), unit_of_work.py
  search/        query.py (parse plain text → Query), periods.py (date: values → days, M11-T02), errors.py (QueryError), fts.py (build safe MATCH, match types M11-T01), fuzzy.py (trigram rules, M3-T10),
                 engine.py (rank, page, filters), results_cache.py (for `open N`)
  jobs/          queue.py (OCR job table ops, leases), workers.py (process pool, priority, timeouts),
                 control.py (OCR run state: run/paused/stopped over index/control.py)
  platform/      opener.py (default PDF program at the page: SumatraPDF -page N / browser #page=N / else default viewer; Explorer select), file_assoc.py (default program for a file type, Win32), priority.py (worker priority, Win32), scheduler.py
                 (Task Scheduler), firewall.py, dpapi.py, notify.py, hotkey.py, power.py, app_mode.py (Windows app colour mode, M14-T03)
  archives/      base.py (ArchiveReader protocol + registry), safety.py (member paths, limits, free space),
                 zip_reader.py (zipfile), sevenzip_reader.py + sevenzip_tool.py (bundled 7z.exe: .7z, .rar),
                 writer.py (partial folder → rename, never overwrite) – M9, D-073
  invoices/      xml_safety.py (read size-capped, refuse DTD/entities, nesting limit 64, safe pull parse),
                 xml_fields.py (local names, plain numbers, ISO dates), xml_reader.py (XML -> EInvoice as
                 written; not-invoice outcome; is_einvoice_root sniff) – M13-T03, D-085 (stdlib only),
                 render.py (indexed text), extractor.py (EInvoiceExtractor) – M13-T06
  fields/        base.py (DocumentReader protocol, DocumentReaderRegistry, PageText/DocumentText,
                 RULES_VERSION): a reader claims a document from its page text and reads its fields;
                 no claim or two claims give no record – M15-T04, D-114. matching.py (fold, contains_words
                 with OCR-tolerant word matching), layout.py (M15-T12: word boxes to lines and cells),
                 layout_labels.py (M15-T12: the value beside or below a label; no reader uses it yet),
                 titles.py (title search on page 1: first kind line among
                 40 non-blank lines, noise skipped, body stops it), doc_type.py (is_contract: title kind,
                 supporting signs; "no" when in doubt). finders/ (M15-T05: after_label, find_dates,
                 find_amounts, find_amount_in_words, find_tax_codes, find_numbers, find_parties
                 (party_blocks.py: the record of one party; party_name_end.py: a name ends before its representative, D-124; party_headings.py: role
                 headings, also of bidders and investors, D-127; heading_parts.py, party_sentences.py, party_unique.py
                 and fields/role_words.py: roles in every order, a party in one sentence, M15-T44, D-131); each find
                 has raw = its span and doubts), certainty.py (judge: sure or check with reasons; to_field).
                 contracts/ (M15-T08; scan_repair.py: values of damaged scans, always "check", and signing.py: the
                 signing date, M15-T40, D-128): ContractReader (the registered contract reader); context.py (finds of
                 each page, computed once), heading.py (title, contract number, appendix reference, signing
                 date; number_read.py, number_line.py: the number), parties.py (role, name, tax code by page order;
                 party_pairs.py: a missed other party, D-131), value.py (value, currency), period.py
                 (start, end, as written), duration.py (the labelled term), payment.py (the payment sentence, not its
                 article) with payment_units.py (sentences; none, unsure or sure), payment_act.py (who pays and
                 how it is said) and payment_marks.py (list marks), labels.py (all label lists; M15-T47, D-132).
                 M15-T20 (RULES_VERSION 2): body headings carry a level (part, article, numbered clause) so a
                 passage runs to the next heading of the same or a higher level; numbered lines do not end a
                 labelled payment passage; the value passages are found once per page (context.py) and shared
                 by the amount finder and the value rule; a party letter alone is the role, a descriptive role
                 is read whole. Wider layouts are tested with the testkit families in
                 `docsearch_testkit/contract_wide_*.py` (tuning only, after the older families).
                 Levels only through judge. Invoices come in M15-T13.
  accuracy/      metrics.py (CER, recall, precision, page accuracy, completeness), golden.py (format +
                 loader), runner.py, report.py (Markdown + JSON),
                 field_eval*.py, field_report.py, field_sheet*.py (contract and invoice fields, owner's check sheet; M15-T03)
  services/      survey.py, indexing.py (pass 1 + pass 2 orchestration), indexing_invoices.py (e-invoice indexing hook, M13-T06), search.py, status.py,
                 copies.py (searchable copies), daemon.py (indexer loop, M5-T01) with daemon_state.py (control keys, state, heartbeat), daemon_control.py (ControlTable: control reads and writes), daemon_protocols.py and daemon_parts.py, field_pass.py and field_pass_file.py (pass 3, M15-T07),
                 accuracy.py, maintenance.py (rebuild, purge, delete index), folder_removal.py (a removed folder leaves the index, M14-T24),
                 archives.py (ArchiveService.plan/extract: archives extracted next to themselves, on request
                 only; M9, D-073) + archive_plan.py (walk + per-archive action), archive_run.py (one
                 extraction run: leftovers, free space, atomic write, nested up to max_depth),
                 archive_errors.py (error → FailureReason)
                 contracts.py (ContractService: list, totals, show, export, the copies of a contract; M15-T09, M15-T22), contract_export.py
                 (Contracts and Fields sheets), field_answers.py (FieldAnswerService: confirm, correct, reject, undo;
                 one write transaction per call; M15-T10), field_values.py (corrected_value: the typed value of a
                 correction, by the type of the read value; M15-T10), index_reads.py (one read on a fresh connection), sheet_rows.py
                 (sheet and paging helpers of the Excel exports; field_cells shared by the contract and invoice Fields sheets, M15-T14)
                 invoice_list.py (InvoiceListService: the combined list of XML, PDF and scan invoices, show of an XML invoice or a record, export; M15-T14), invoice_filters.py (the M13 invoice filters as repository keywords; M15-T14),
                 invoice_details.py (the detail of one XML invoice with its file paths; M15-T14), invoice_export.py (the Invoices, Lines, Flags and Fields sheets of the combined list; M15-T14), invoice_sheet_layout.py (their names, headers and widths; M15-T14),
                 record_lookup.py (a record by its file path and its copies, shared by contracts and invoice records; M15-T14)
  cli/           app.py (Typer root), commands/<name>.py, output.py (tables, colours, exit codes),
                 commands/filter_values.py (option values shared by invoices and contracts, M15-T09), commands/fields_cmd.py (`fields` confirm, correct, reject, undo for a contract or an invoice record; exit 2 for a refused answer; M15-T10, M15-T14),
                 commands/invoice_list_print.py (text and JSON of `invoices list`, both sources; M15-T14), commands/invoice_records_print.py (`invoices show r12`: text and JSON of a PDF or scan record; M15-T14),
                 commands/invoice_show.py (finds one invoice or record by ref or path, hidden PDF to its XML, and prints it; M15-T14)
  gui/           app.py (QApplication, `docsearch-gui`), container.py (GuiContainer: CLI container + GUI parts),
                 indexer_process.py (starts/stops the daemon process; no Qt), viewmodels/ (plain Python, no PySide6;
                 shell_vm.py, overview_vm.py, search_vm.py, ...), views/ (Qt only: main_window.py = the shell,
                 top_bar.py, overview_page.py, search_page.py, settings.py (dialog) + settings_page/panel/sections/general/folders/scans/it.py (Settings tab), window_tabs.py, ...), widgets/ (cards,
                 stat tiles, painted charts, result list), theme/ (tokens + QSS, M8), i18n/ (vi, en),
                 icons.py + icon_files.py with resources/icons/*.png (app icon pictures, D-096)
  __main__.py    `python -m docsearch` = the CLI (the desktop app starts the indexer with it)
src/docsearch_testkit/   (dev only, never packaged) generators for test sets A and C, fake-scan effects
tests/
  unit/ extractors/ ocr/ integration/ update/ robustness/ accuracy/ performance/ gui/ fixtures/
```

**Invoice reader (M15-T13, registered in the field pass since M15-T27).** `fields/invoices/` holds
`InvoiceReader` (`needs_words = True`). `recognise.py` claims a document from the page 1 text alone: an invoice title
above the item table (on its own line, after a company name, or before a sign) and two other signs
(without a title word: five of six strict signs with their values).
`read` lays out the word boxes of the pages the registry gives it (`reader_pages`: the first two and
the last page; `read_document(doc, words)` asks a word source once, only after exactly one reader
claims the document). `context.py` lays out each page once (lines, cells, labels, table top);
`heading.py` (form, serial, number, issue date per cell), `parties.py` with `party_columns.py` (names
and tax codes by column), `totals.py` with `amounts.py` (labels, table total rows, rate lines),
`wording.py`, `currency.py` and `totals_votes.py` (the sum and words checks) read the groups;
`name_cut.py` ends a name where another field follows it on the line; `wrap.py` joins wrapped names and amounts in words; `lines.py` holds the shared text rules and
`labels.py` names the label lists, built from parts by `label_grammar.py` and `label_amounts.py`.
Levels come only from `judge`, through `judging.py`. On a scan a value
is `sure` only when it agrees with a second reading or when a name, number, serial or form has every
word at or above `OCR_CONFIDENCE_LIMIT` (70, chosen on the tuning scans); a scanned amount in words is
never `sure`. `layout_labels.labels_on_page` gives the label positions the readers use.
Since M15-T30 (`RULES_VERSION` 5) `summary.py` reads totals that stand under column headings or in a summary by VAT
rate (each amount under its own heading; check without a total to compare), `heading_date.py` the dates,
`party_names.py`, `party_codes.py` and `party_letterhead.py` the parts of a party (also a buyer block without a
heading), and `dong_code.py` a currency mark misread by OCR.

## 3. Key interfaces (contracts)

```python
# extractors/base.py
class Extractor(Protocol):
    kind: FileKind                        # PDF, DOCX, DOC, XLSX
    unit_label: str                       # "page" | "section" | "sheet"
    def can_handle(self, path: Path, sniffed: FileKind) -> bool: ...
    def iter_pages(self, path: Path) -> Iterator[ExtractedPage]: ...   # streaming, one unit at a time

# ExtractedPage(number, text: str | None, source: TextSource, needs_ocr: bool, legacy_font: bool)

ExtractorRegistry(extractors).resolve(path, sniffed) -> Extractor   # injectable, no global state
# plugins are listed in builtin_extractors() in extractors/__init__.py; unknown kind -> UnsupportedFileError (service maps to FailureReason.UNSUPPORTED)
# extractors/preview_base.py (M5-T04): PagePreviewer(Protocol) with kind, page_count(path) -> int,
#   render(path, unit_number, width_px) -> PageRender(png, width_pt, height_pt, words: tuple[WordBox, ...]);
#   PDF only (preview_pdf.py, listed in builtin_previewers()). Word previews come from the extractor as text.
# services/preview.py: PreviewService.preview(file, unit, words) -> PagePreview; matches_in_file(file, words) -> unit numbers
#   (stored search forms, index/preview_queries.py); scanned pages OCR'd on demand, boxes in common/lru.py (20 pages)
# services/preview_render.py (M15-T24): the steps the preview services share (sniffed kind, file and unit checks,
#   stored forms, one text unit). services/passage_words.py (pure) + services/passage.py: PassageService.show(file,
#   field) -> PagePreview of the page of a read field with its passage marked (one token run, D-061; match_count 1
#   or 0; a Word file on the layout page that holds the run; shares the OCR box cache and layout with the preview)

# ocr/base.py
class OcrEngine(Protocol):
    name: str
    def ocr_page(self, pdf: Path, page_no: int, settings: OcrSettings) -> OcrResult: ...
# OcrResult(text, mean_confidence, pdf_page_bytes: bytes | None)
# WordBoxEngine (M5-T04, runtime-checkable): ocr_words(pdf, page_no, settings) -> tuple[WordBox, ...]
#   word rectangles in points of the displayed page; computed on demand for one scanned page, never stored

class PreprocessStep(Protocol):
    name: str
    def apply(self, image: Image.Image) -> Image.Image: ...   # PIL image (D-038)
```

```python
# text/languages/base.py  (details in §8)
class LanguagePack(Protocol):
    code: str                              # BCP-47-ish: "vi", "en"
    tesseract_code: str                    # "vie", "eng"
    fold_map: Mapping[str, str]            # extra 1-char -> 1-char folds, e.g. {"đ": "d", "Đ": "d"}
    finance: FinanceRules                  # decimal/thousand separators, date orders, currency words, code labels, written-date words
    legacy_converters: Sequence[LegacyConverter]   # e.g. VNI, TCVN3 for "vi"; empty for "en"
    word_segmentation: bool                # True for languages without spaces (th, zh, ja) -> trigram search
```

Services receive these through constructors (registries resolved in one composition root, `services/container.py`), so tests can inject fakes.

## 4. Data model (`index.db`, SQLite)

Pragmas: `journal_mode=WAL`, `synchronous=NORMAL`, `busy_timeout=5000`, `foreign_keys=ON`. Schema version in `PRAGMA user_version`; migrations are forward-only SQL files.

| Table | Purpose / key columns |
| --- | --- |
| `roots` | Configured folders: `id, path, online, last_seen` |
| `files` | `id, root_id, path (unique), size, mtime_ns, hash, kind, state (pending/text_done/ocr_pending/complete/failed/offline), page_count, indexed_at` – index `files_mtime_idx (mtime_ns, id)` for browse by date (migration 0008, M11-T03) |
| `pages` | `id, file_id, number, text_original, text_search, extra_tokens, source (text/ocr), ocr_conf` |
| `pages_fts` | FTS5 external-content on `pages(text_search, extra_tokens)`, tokenizer `unicode61 remove_diacritics 2` |
| `pages_exact` | FTS5 on `text_original` (lower-cased NFC, diacritics kept) for `--exact` |
| `pages_tri` | FTS5 `trigram` external-content table on `text_search`, kept in sync by `pages_tri_ai/ad/au` triggers; finds fuzzy candidates for `--fuzzy` (migration 0004, M3-T10) |
| `removed_files` | `hash, pages blob (compressed), removed_at` – reuse text for moves; purged after 30 days |
| `ocr_jobs` | `file_id (FK files, cascade), page, state (pending/running/done/failed), attempts, priority, lease_until, worker, error, done_at`; PK `(file_id, page)`; index `(state, priority, file_id, page)` (migration 0002, M3-T06; `done_at` ISO-8601 UTC, set by `complete` from the queue clock, NULL otherwise, migration 0005, M3-T11, read for the status rate and ETA) |
| `control` | `key, value` – run flags shared by GUI/CLI and workers; `ocr` = `run \| paused \| stopped` (migration 0003, M3-T07; SQL in `index/control.py`, states in `jobs/control.py`) |
| `failures` | `file_id/path, reason (FailureReason code), detail, first_seen, last_seen, retry_count` |
| `runs` | `id, kind (startup/watch/nightly/manual), started, finished, new, changed, deleted, moved, failed` |
| `archive_extractions` | `archive_path (unique), size, mtime_ns, hash (NULL when failed), target_path, state (done/failed), reason (FailureReason code), files, bytes, updated_at` – which archives were extracted, so an unchanged one is not extracted again; no marker files in user folders. Archive problems are recorded only here, never in `failures`. Migration 0007 (M9-T08, D-073); SQL in `index/archive_repository.py` |
| `saved_searches` | `id, name, kind (saved/recent), query, mode, filters_json, created_at, last_used_at, match_type (default all), sort_order (default relevance), period (NULL = none)`; index `(kind, last_used_at DESC)`. The last three columns (migration 0009, M11-T04) hold `SearchOptions`; rows from before load with the defaults. The query definition only, never results. `kind = recent` rows hold the newest 20 searches that ran (name = query, identical query+mode+filters+options update `last_used_at`); `kind = saved` rows are named by the user. `filters_json` is a `FilterSpec` as canonical JSON (`index/codec.py`). Migration 0006 (M5-T06); SQL in `index/saved_searches.py`, service in `services/saved_searches.py` |
| `agent_clients` | `id, name (unique, case-insensitive), version_seen, state (pending/approved/revoked), text_allowed (0/1), first_seen, approved_at, last_used`. One row per AI agent app that connected to the MCP server; new apps start pending. Migration 0010 (M12-T01, D-086); SQL in `index/agent_repository.py`, rules in `services/agent_access.py`. The on/off switch and the accepted warning version are in config `[agents]`, not in the DB |
| `agent_activity` | `id, at, client, tool, allowed (0/1)`. One row per tool call of an AI agent app, newest 200 kept; `tool` is a registered name or `unknown`. Never arguments, queries, results or text. A run of rate-limited calls is one row. Migration 0012 (M14-T17). |
| `invoices` | `id, file_id (unique, FK files, cascade), form, serial, number, issue_date, signing_date, currency, exchange_rate, seller/buyer name, tax_code (as written), tax_key (spaces removed, indexed), address, seller_key/buyer_key (folded names), buyer_person, subtotal, vat_total, discount_total, total (decimal text), subtotal_minor, vat_minor, total_minor (integer minor units, sort/range key), total_in_words, tax_authority_code, signature_present, kind, related_invoice, pdf_file_id, pdf_link, flag_count`. One row per indexed e-invoice XML; tax codes kept as written, filtered through the `*_tax_key` columns. Migration 0011 (M13-T05, D-085); SQL text in `index/invoice_statements.py`, the repository in `index/invoice_repository.py`, row mapping in `index/invoice_rows.py` (write) and `index/invoice_read_rows.py` (read), search keys and minor units in `index/invoice_keys.py`, filters in `index/invoice_filters.py` |
| `invoice_lines` | `invoice_id (FK invoices, cascade), position, number, name, unit, quantity, unit_price, discount, amount, vat_rate, is_discount_line`; PK `(invoice_id, position)`. Migration 0011 (M13-T05) |
| `invoice_rates` | `invoice_id (FK invoices, cascade), position, vat_rate, taxable_amount, vat_amount`; PK `(invoice_id, position)`: the VAT-rate summary rows. Migration 0011 (M13-T05) |
| `invoice_flags` | `invoice_id (FK invoices, cascade), position, code, message_key, values_json`; PK `(invoice_id, position)`: failed invoice checks (M13-T04). Migration 0011 (M13-T05) |
| `document_records` | `id, file_id (unique, FK files, cascade), content_hash, doc_type (contract/invoice), source (text/scan/word), rules_version, title, number, main_date, end_date, currency, value (decimal text), value_minor (integer minor units, sort/range/sum key), value_settled (0/1), check_count, copy_key`. `value_settled` = 1 only when the amount **and** its currency are settled; an amount minor units cannot hold keeps its text, has no `value_minor` and enters no total. The list columns hold the **effective** values (answers applied); one record per file. Indexes `(doc_type, main_date, id)`, `(doc_type, end_date, id)`, `(doc_type, value_minor, id)` and their NULLs-last ascending forms (expression indexes), and `(doc_type, copy_key)` (M15-T22). Migration 0013 (M15-T06, D-114); SQL in `index/field_repository.py`, row mapping and list columns in `index/field_rows.py`, the list column and party parameters in `index/field_record_params.py`, filters and sorts in `index/field_filters.py`, list queries in `index/field_list_queries.py`, list types in `domain/document_lists.py`. Migration 0014 (M15-T22, D-117): `copy_key` is a SHA-256 of the contract number (folded, spaces removed), the sorted folded party names (at least two), the value in minor units and the currency, or NULL; computed in `index/copy_keys.py`. Copies of one contract are one group: `COALESCE(copy_key, 'hash:' || content_hash)`, defined once in `index/copy_queries.py`, which also holds the copy count of a list row, the copies of a contract, and the totals (one count per group, streamed). Migration 0014 deletes `field_reads`, so the next field pass reads every file again and stores the keys Index `(doc_type, check_count)` for "needs checking": migration 0017 (M15-T42) |
| `document_fields` | `record_id (FK document_records, cascade), name, position, raw, value_kind (text/date/decimal), value, page, level (sure/check), reasons (JSON list), span_start, span_end, box_x0, box_y0, box_x1, box_y1`; PK `(record_id, name, position)`. The values as read: an answer never changes them. Span and box are all NULL or all set. Migration 0013 (M15-T06) |
| `document_parties` | `record_id (FK document_records, cascade), position, name_key (folded), tax_key (spaces removed)`; PK `(record_id, position)`, index `(tax_key, record_id)`: the party filters, from the effective values. Migration 0013 (M15-T06) |
| `field_answers` | `content_hash, doc_type, name, position, state (confirmed/corrected/rejected), answered_at, read_kind, read_value (the value the person saw), value_kind, value (corrected only)`; PK `(content_hash, doc_type, name, position)`. No foreign key: kept by content hash, so every file with the same content shares it; removed by `prune()` once no file has the hash. Joined to a read value by `index/field_answers.py` `apply_answer` (an answer never applies to a value the person did not see). For a repeated field (`REPEATED_FIELDS` in `domain/document_lists.py`) an answer applies only while the read value equals the value seen, so an answer keyed by position never lands on another party (M15-T10). Migration 0013 (M15-T06) |
| `field_reads` | `file_id (PK, FK files, cascade), content_hash, rules_version, outcome (record/none/failed), reason, read_at`: the note that a file was looked at, also when it is no contract. Migration 0013 (M15-T06) |
| `invoice_records` | `record_id (PK, FK document_records, cascade), form, serial, serial_key, number_key, seller_name, seller_key, seller_tax_code, seller_tax_key, seller_tax_settled (0/1), buyer_name, buyer_key, buyer_tax_code, buyer_tax_key, subtotal, subtotal_minor, vat_total, vat_minor, settled (0/1)`: the side row of an invoice read from a PDF or scan (type invoice), from the effective values; written in the same transaction as the record and renewed on every answer (`index/pdf_invoice_rows.py`). `settled` = 1 when serial, number, seller tax code (present), total and currency are settled and a subtotal or VAT that is there is settled. Only a record with `settled` and `seller_tax_settled` both 1 enters a total. The side row has no index: no plan searches it by key (the list reads it in stored order). `invoices` gets `serial_key` and `number_key` (search forms, `index/invoice_keys.py`; white space is any `str.isspace()` character in Python, and the SQL removes the ASCII ones plus no-break, figure and narrow no-break spaces) and the index `invoices_serial_number (serial_key, number_key, seller_tax_key, total_minor, issue_date)`, which covers the hiding probes. Migration 0015 (M15-T28, D-119) also deletes `field_reads`. The combined list (XML and PDF or scan): SQL in `index/invoice_list_queries.py` (`HIDDEN`: a PDF is hidden when an XML invoice has its file as PDF, or the same serial and number key with the same seller key, or a seller code missing on either side or unsettled on the PDF with the same total and date, or the same content as a PDF an XML invoice is linked to; one statement gives the count and a page, the PDF records are materialised once); totals in `index/invoice_list_totals.py`, one count per copy group, missing subtotal or VAT agreeing with any value; service `services/invoice_list.py`. An invoice record's copy key is a SHA-256 of serial key, number key and seller tax key (`index/copy_keys.py`) |
| `invoice_record_flags` | `record_id (FK document_records, cascade), position, code, message_key, values_json`; PK `(record_id, position)`: the failed checks of an invoice read from a PDF or scan, in check order. Written with the record and renewed on every answer for all records with that content (`services/invoice_record_checks.py`); only settled values are checked (`invoices/checks/partial.py`). Migration 0016 (M15-T29) also deletes `field_reads` |

At the start of a field pass, folders with an unread scan and an invoice without a linked PDF are linked again (`services/field_late_scans.py`), because OCR text can arrive after the linking of the indexing run.

Migration 0006 (`saved_searches`, M5-T06) is additive: an index at version 5 upgrades in place and keeps its files and pages.

Implemented in `index/migrations/0001_initial.sql` (M2-T01): tables above except `pages_tri` and `ocr_jobs` (added by later migrations in M3). `pages_fts` / `pages_exact` are kept in sync by triggers on `pages`. Timestamps are ISO-8601 UTC text. `files.kind` and `files.state` have no CHECK (new enum members need no migration). `failures.path` is unique and `failures.file_id` is nullable. Migration files hold no BEGIN/COMMIT: the migrator runs each file and its `user_version` update in one transaction.

`pages_tri` (migration 0004, M3-T10) needs SQLite 3.34 or later (the bundled SQLite is tested). Fuzzy search (`--fuzzy`) works in two steps. **Candidates:** `index/search_queries.py` reads, streamed and capped at 2000 pages per search, the pages whose trigrams match the first fuzzy word of the query (for a word of four to seven letters, the trigrams of every one-letter substitution, deletion or insertion of it, so that a typo that removes all of the word's own trigrams is still found; eight letters or more: the word's own trigrams). **Verification:** `search/fuzzy.py` checks each candidate with a Levenshtein distance (rapidfuzz): a plain word of four or more letters is satisfied by a page word within one edit (4-7 letters) or two edits (8 or more), and that page word must itself have at least four letters, so `thue` does not match `thu`. Every query word must be satisfied, exactly or fuzzily, on the same page. **Ranking:** exact `pages_fts` hits come first (tier 0, bm25); fuzzy-only pages follow (tier 1), fewest total edits first, then most shared trigrams, then page id. Phrases and words under four letters are exact only. Measured on a synthetic 500-page index, the trigram table grows the index by about 56% (size ratio 1.56, `tests/performance/test_trigram_size.py`); a fuzzy search on that index takes under 0.1 s (`tests/performance/test_fuzzy_speed.py`).

`ocr_jobs` (migration 0002) is the persistent per-page OCR queue. `priority` is the file's page count, so small files are claimed first; ties go by `file_id`, then `page`. `claim` runs in one `BEGIN IMMEDIATE` transaction, first returning expired leases (`lease_until` before now) to pending, or to failed once `attempts` reached the limit. `attempts` is the fencing token: complete, fail and heartbeat only apply while the stored `attempts` equals the claimed value, so a worker with a lost lease gets `LeaseLostError`. Failed jobs are retried until `max_attempts`. SQL is in `index/ocr_jobs.py`; the policy (lease length, clock) is in `jobs/queue.py`.

Rules:
- One file = one transaction (delete old pages + insert new + update `files`; e-invoice rows commit in that same transaction, M13-T06). Search never sees half a file.
- `text_search` is produced from `text_original` by an **offset-preserving** normalizer (one char in → one char out: NFC, lowercase, diacritics stripped, `đ→d`). Highlight offsets found in `text_search` therefore map 1:1 onto `text_original`.
- Finance canonical tokens (amounts, dates, codes) go into `extra_tokens`, never into `text_search`, so offsets stay aligned.

## 5. Process model

- **CLI**: one process; `index` runs pass 1 in-process, pass 2 via the worker pool.
- **Desktop** (M5-T01): GUI process + a separate **indexer process** (`docsearch index --daemon`, started with `subprocess.Popen([sys.executable, "-m", "docsearch", "index", "--daemon"])`, no console window, stdio to DEVNULL; not `fork`). They share only `index.db` (WAL allows concurrent read while writing) and the `control` table. No sockets.
  - **Layers**: `gui/app.py` creates the `QApplication` inside `main()` and builds `gui/container.py` (`GuiContainer`: the CLI `Container` + `IndexerProcess` + `ShellViewModel`). `viewmodels/` never import PySide6: they hold services, call `refresh()`, and tell observers through `common/observable.py`. `views/` only draw the view-model state. A `QTimer` in the main window calls `refresh()` once per second.
  - **Window and pages (M8)**: `views/main_window.py` (`MainWindow`) is the shell: `TopBar` (app name, tab buttons, settings, language) above a `QStackedWidget` of pages. Pages: Search (`SearchPage`, the start tab; filters in `filter_bar.py`, result list and preview as cards), Invoices, Overview (`OverviewPage`; since M14-T15 it also holds what the Activity tab showed: `attention_card.py`, `history_card.py`, and the log in `log_window.py`) and Settings. The status bar at the bottom shows the background line and the file count. Pages draw view-model state and forward actions.
  - **Overview data**: `viewmodels/overview_vm.py` `overview_of(report)` is pure (no Qt, no I/O) and gives the same numbers as `docsearch status`. `OverviewViewModel` takes the shell's one-second status read (`ShellSource.state`); it adds no database reads of its own and only reacts while the Overview is visible.
  - **Overview cards (M14-T14)**: `widgets/stat_tile.py` is painted with `QPainter` from the theme tokens; the charts are gone (D-103). `views/folder_card.py` draws `viewmodels/folders_vm.py`: rows from `StatusService.folders` (read on the runner when the page is shown, after a change and when the last run changed), add / remove through a fresh `SettingsViewModel`. `views/ocr_card.py` draws the scan queue from the shell's read. `roots.last_seen` holds the last full check of a folder, written by `IndexingService` (`index/root_checks.py`).
  - **Removing a folder (M14-T24, D-104)**: `FolderRemovalService.request` writes a `control` row `remove_folder:<path>`; `finish(kept)` deletes by path (`common/folder_match.py`), moves files of kept folders to their own root row, and clears the row last. The app (`settings_saver.py`) marks at once, then stops the indexer, finishes and starts it again, one removal at a time (`turn()`), with the folders kept read from the config at that moment. `IndexingService.run` finishes what was interrupted. `config remove-folder` calls the same service.
  - **Settings (M14-T16)**: `settings_panel.py` shows five sections as tabs (general, folders, scans, agents, it), all saved together. `SettingsViewModel` = `settings_edits.py` (edited values) + validation; `settings_saver.py` writes and applies the side effects in a fixed order (nightly task, file, language, shortcut, theme, indexer restart); `settings_maintenance.py` rebuilds and deletes the index. The theme hook calls `ThemeController.set_mode` on the UI thread.
  - **Theme (M8, D-065, D-068)**: `gui/theme/tokens.py` (frozen `Tokens`), `stylesheet.py` (Qt-free QSS), `apply_theme` in `theme/__init__.py` (Fusion style and a light palette built from the tokens). Results are grouped by file by default (D-066): the Search tab shows one expandable row per file (`widgets/grouped_delegate.py`, `viewmodels/grouped_rows.py`).
  - **Planned in M14 (D-103):** light and dark token sets with a System / Light / Dark setting (Windows app mode read in `platform/app_mode.py`); Be Vietnam Pro and Inter bundled under `gui/resources/fonts/` with a Segoe UI fallback; `SearchService` returns a `SearchExplanation` (built in `search/explain.py`, serialized once by `explanation_to_dict`; done in M14-T07) and each hit and preview highlight a `MatchKind` (exact / normalized, `highlight_kinds`), so the CLI and the app explain a search the same way; a table of agent tool calls (time, client, tool, allowed/blocked; no arguments).
  - **Contracts screen (M15-T11, D-114, D-116, D-117)**: `viewmodels/contracts_vm.py` (`ContractsViewModel`, no Qt) takes the contract service, the field-answer service and the opener through `contract_ports.py`. `contract_filters.py` checks the typed filters into a `ContractQuery`; `typed_filters.py` holds the amount, day and text checks shared with the invoices. `contract_views.py` builds the rows, totals and the contract in full (one state key per field); `contract_answers.py` turns a refused answer into a key chosen by `FieldAnswerCode` (`common/errors.py`). An answer that ends after the selection changed updates the list only. Built by `build_contracts_view_model`; no index read at start-up.
  - **Invoices list over records (M15-T34, D-119)**: `viewmodels/invoices_vm.py` (`InvoicesViewModel`, no Qt) reads `InvoiceListService` through `invoice_ports.py` and answers through the contract answer flow; the list shows all three sources by default (`invoice_filters.py`, `ALL_SOURCES`, as the `invoices` command does; the source boxes narrow it) and a row is identified by its ref (`12` or `r12`), never by its bare id.
  - `viewmodels/field_views.py`: `FieldView` and `field_view` (the catalog prefix of a field's name is an argument), shared by the contracts and the records; `invoice_selection.py`: the selected invoice (XML or record) read on the runner, and the paths of Open PDF, Open XML and Show in folder.
  - `viewmodels/invoice_record_views.py`: one PDF or scan record in full (fields as `invoices.read_*`); `viewmodels/invoice_list_reader.py`: one page and its totals from the list service, and the one-row probe of an export.
  - **Contracts views (M15-T23)**: the Invoices tab holds `views/documents_page.py` (`DocumentsPage`): a switch (two radio choices, Invoices first) above a stack of `InvoicesPage` and `ContractsPage`; without the contracts view model the tab is the Invoices page alone. `views/contracts_page.py` lays out the filters, the list card and the detail; `contract_filter_panel.py` (row and folded panel), `contract_table.py` (list model, totals text, the ` ?` mark of an unsettled value), `contract_detail.py` (`ContractDetailPane`, a thin subclass of the shared `record_detail_pane.py`: the contract header, the fields, the answer bar below and the keys), `contract_header.py` (one card: title, file row with the two file buttons, copies line), `contract_field_rows.py` (one row per field, the list that takes Up, Down, C, E, R, U) and the shared `answer_bar.py` (Confirm, Correct, Reject, Undo and the correction line, also used by the invoice record). Text fields of both filter panels share `views/filter_fields.py` (Enter or a 400 ms debounce, one timer). Views hold no rule: they draw view-model state.
  - **Page beside a contract (M15-T26, D-067, D-103, D-114)**: `widgets/page_canvas.py` (`PageCanvas`, a stacked widget of the page scene and the text view with their marks) is the drawing of the Search preview and of the pane; `widgets/preview.py` keeps only its toolbar, messages and shortcuts. `viewmodels/passage_vm.py` (`PassageViewModel`, no Qt) loads the page of a read field through `PassageService` on the runner: a late result is dropped, the same request is not loaded again, and `needs_layout` comes from the preview service. `views/passage_pane.py` draws the card "Page" with its line, the note and the canvas. `ContractDetailPane.field_chosen` reports the chosen field; `ContractsPage` waits 150 ms (one timer) before it asks for the page, and clears it at once. The pane sits right of the list in a 3 : 2 splitter, shown only while a contract is selected.
  - **PDF invoices in the app (M15-T36)**: `views/record_detail_pane.py` (`RecordDetailPane`, generic over an `AnswerSource` view model: the field list, answer bar, correction line, keys and focus rules; its header, texts and object names come from outside) is shared by the Contracts detail and the invoice record (`invoice_record_pane.py`, header `invoice_record_header.py`). `invoice_detail_area.py` stacks the XML pane and the record pane with the record's page, which has its own `PassageViewModel` (`container.invoice_passage`). `invoice_table.py` (columns, totals lines), `invoice_source_boxes.py` (XML, PDF, Scan), `invoice_filter_panel.py` (row in `widgets/flow_layout.py`), `table_marks.py` (the one unsettled mark), `invoice_messages.py` and `invoice_actions.py` (context menu, export dialog) hold no rule. `page_pane_layout.py` gives the splits of the list and the page and the record height (`record_split`). `widgets/name_label.py` (a file name on one line when it fits) and `widgets/text_wrap.py` (break points in long names and paths) keep a long name inside the pane. While a record is open the list hides its totals (D-122).
  - **Search options (M11, D-080, D-084)**: `viewmodels/search_options.py` is pure (no Qt, no catalog): `OptionsState` (match, mode, period, dates, types, folder, sort), the badge count, the "Filtered: …" parts and the controls not allowed now (`Disabled`, the rules of `search/query.py`). `SearchViewModel` holds one `OptionsState`; a quick period fills From/To from an injected `today`, and editing the dates clears it. Every search, recent and saved search and the Excel export carry `SearchOptions` (match, sort, period). The view-model protocols and request types live in `viewmodels/search_contract.py`. Browse (M11-T13): a blank query with a filter runs `SearchService.browse_hits`, which returns each file as a `SearchHit` on unit 1 with an empty snippet, so the flat list, preview and open need no new row kind; `viewmodels/search_loading.py` picks search, grouped search or browse on the worker thread.
  - **Daemon loop** (`services/daemon.py`, `IndexerDaemon`, no Qt): the loop runs pass 1 (`IndexingService.run`) then pass 2 (`OcrPass.run`) then pass 3 (`FieldPass.run`, M15-T07), then sleeps `idle_seconds` (30 s) in 1-second slices. A watch pass is followed by pass 3 too. Before each step it writes `daemon_activity` (`scanning` / `reading` / `fields` / `idle`); pass 3 writes nothing when no document reader is registered. A pass that raises `DocSearchError` is logged by class name, stored in `daemon_error` (class name only; cleared at the start of each cycle) and skipped.
  - **Field pass** (`services/field_pass.py`, `services/field_pass_file.py`, M15-T07; the contract reader is registered in `build_field_pass` since M15-T08): reads the fields of every finished file from its **stored** pages (at most `MAX_PAGES` = 40, in page order). A file is read in three steps (M15-T27): the row and first pages, then the readers with **no transaction open** (word boxes may be rendered or OCR'd), then one transaction that checks the hash and the PDF link again and writes the record and the note; a changed file or a PDF linked to an XML writes nothing. Word boxes come from `services/field_words.py` (`FieldWords`, with its own `PageBoxes`): a page whose text came from OCR takes OCR words, other pages their text layer; at most three pages per file; the file's size and mtime are checked before each page and after the last. A `FieldReadPostponed` (file changed or missing, stop asked, OCR not available) leaves the old record and no note. PDFs linked to an XML (`invoices.pdf_file_id`) are left out of `UNREAD_FROM` (index `invoices_pdf`), so they are not read and not waiting; their records stay. `RULES_VERSION` is 4. Only an invoice candidate is opened (read-only) for its word boxes; every other file is read from its stored text alone. Source: a scanned page among the first two gives `scan`, Word gives `word`, else `text`; kinds other than PDF/Word are noted `none`. A reader that raises any `Exception` gives note `failed` with the class name in snake case. `should_stop` = daemon stop or OCR paused. Answers are pruned only by a complete, unstopped pass with no offline file and no pending folder removal. Readers are registered in `services/container.py` `build_field_pass` (contracts from M15-T08, invoices from M15-T27). Status counts: `StatusReport.fields_waiting` / `fields_failed`.
  - **Control keys** (`control` table, read and written through `index/control.py`): `daemon` = `run` (set by the app before it starts the process) | `stop` (requested by the app) | `stopped` (written by the daemon on exit). `daemon_heartbeat` = UTC ISO time, written every second by a heartbeat thread in the daemon (a separate connection), so a long pass does not look dead. `daemon_state()` returns `running` or `idle` while the heartbeat is at most 15 s old, `stopped` otherwise or when `daemon` = `stopped`; `stop` pending still reads as `running` until the loop exits.
  - **Start and stop**: `IndexerProcess.start()` does nothing unless the state is `stopped` and it has no live process of its own; it clears a stale `stop` and launches. The daemon itself holds a lock (`platform/instance_lock.py`, `<data>/indexer.lock`) while it runs, so a second one ends at once (D-111). `stop()` writes `daemon = stop`, waits up to 10 s for its process to exit (polling), and then calls `terminate()`. Closing the window stops the indexer.
  - **Progress**: the GUI reads `StatusService.snapshot()` and the daemon keys on each tick. No progress is sent over a socket or a pipe.
- **OCR workers** (`jobs/workers.py`, M3-T07): `OcrWorkerPool` starts `workers` processes (`multiprocessing` spawn, default 2, below-normal priority through `platform/priority.py`). Each worker claims a job from `ocr_jobs`, OCRs one page with an `OcrEngine` resolved by name from a `module:function` engine source, puts an `OcrPageResult` on a shared result queue and then completes the job. Workers never write `pages`; the consumer (M3-T08) does.
  - **Control**: the `control` row `ocr` is read before every claim. `paused` makes workers poll every 0.2 s without claiming (a page in progress finishes); `stopped` makes them exit. The pool writes the row; a worker sees a change within one page.
  - **Leases**: a heartbeat thread extends the job lease every third of a lease. A killed worker's job returns to pending when the lease passes. A worker whose parent process is gone stops claiming, drops its result and exits within ten seconds (`jobs/parent_watch.py`, D-110). `LeaseLostError` makes the worker drop its result and take the next job.
  - **Timeouts and recycling**: the parent reads each worker's current job from a shared array. A page over `page_timeout` gets its worker killed and the job failed with code `timeout`. A worker exits after `max_pages` and is replaced; a crashed worker is replaced too, and a slot stops being refilled after 3 crashes in a row.
  - **Lost and duplicated results (built in M3-T08, `services/ocr_pass.py`, `services/ocr_results.py`)**: a result may be lost (killed after `complete()`, before the queue flush) or arrive twice. The consumer stores each result as an upsert per (file, page). After the pool drains, `reconcile_lost()` re-queues each `done` job that has no stored OCR page while its attempts are below the limit, and fails it with `result-lost` otherwise, so the loop always ends. A result whose job no longer exists is dropped.
  - **Pass 2 order and offline roots**: pass 1 runs first and discards the OCR jobs of every changed, moved-out or deleted file. A scanned file whose root is away keeps `ocr_pending` (only complete files become `offline`), gets no jobs and no failure row, and is picked up when the root returns.
  - Errors are stored as exception class names or fixed codes (`timeout`, `file-missing`), never messages.
  - **Searchable copies (built in M3-T09, D-002)**: `index-only` (default) makes none; `index+copy` builds a copy when pass 2 finishes a file (the pool then also returns a one-page searchable PDF per OCR'd page); `on-demand` runs no OCR until `CopyService.ensure_copy(file_id)`. A copy is `copies/<hash[:2]>/<hash>.pdf` under the app data folder, named by content hash only. Staged page PDFs wait in `copies/staging/<file id>/` until the file is assembled. `ocr/searchable_copy.py` copies text pages as they are, replaces OCR'd pages, writes `<name>.tmp` and renames it; the original is only read. After each pass-1 run `CopyService.prune_orphans()` deletes every copy whose hash is no longer in `files` (the source was deleted or changed).
- **Nightly**: Task Scheduler runs `docsearch index --scheduled` headless.

## 6. Cross-cutting

- **Config**: TOML at `%LOCALAPPDATA%\DocSearch\config.toml`; DB (`index.db`), `preview-cache/` (Word PDF renderings, D-067), `copies/` (searchable copies), `last_results.json` and logs beside it (user profile ACLs).
- **Word preview cache** (D-067, M8-T13): `services/preview_cache.py` keeps Word PDF renderings in `<data>/preview-cache/<h[:2]>/<h>.pdf` + `.json` sidecar (size, mtime_ns of the original); `h` = SHA-256 of the normalized path (no file names). Valid only while size and mtime match; atomic writes; LRU cap 500 MB. Rendering: `platform/word_com.py` `convert_to_pdf` (read-only open, macros off, `wdFormatPDF`). The indexer calls `forget` for changed, moved and deleted files; a failure there is logged, never fails indexing. The preview (M8-T14, `services/preview_layout.py`) maps the matched section to the layout page by matching its normalized words against the PDF pages (read lazily, stopping at the hit) and falls back to the text preview with a note when Word fails. The preview service is split into `preview.py` (service), `preview_layout.py` (Word layout + page mapping), `preview_words.py` (query → wanted words, boxes to mark, highlight rectangles), `preview_boxes.py` (OCR word-box LRU) and `preview_result.py` (`PagePreview`).
- **Errors**: `DocSearchError` hierarchy in `common/errors.py`; services convert to `FailureReason` (stable codes; GUI maps codes to plain Vietnamese/English text).
- **Logging**: stdlib `logging`, one file per day `<data>/logs/docsearch-YYYY-MM-DD.log`, opened and closed per record (shared by processes, deletable while the app runs), INFO capped at 20 MB a day, files older than `log_keep_days` (30/90/120, default 90) deleted at start; a filter rejects records carrying document text. Paths + reason codes only. Always on at INFO for the desktop app, the CLI and the background indexer (one shared file, process id per line); `--verbose` adds DEBUG. Start-up lines come from `services/diagnostics.py`; the entry points install hooks that log uncaught errors. Resource metrics: `platform/resources.py` reads memory (working set, peak, private) and CPU time of a process group plus machine memory via Win32; `services/metrics.py` logs a `metrics key=value` line at start, every 5 minutes, after each indexer pass and at stop (indexer: itself + OCR workers; desktop app: itself). The History card of the Overview shows DocSearch's total memory and CPU share and the machine's load from `ResourceMonitor`, read every 2 s while visible (D-077). Reading the logs: `services/logs.py` (`LogService`) reads the daily files into `domain/log_entry.py` entries – newest first, backwards in blocks, open-read-close per call, `since(offset)` for following; used by the Activity page's **Log** tab and `docsearch logs`; `services/log_bundle.py` zips the last N days for support (D-101).
- **i18n (UI)**: user-facing GUI strings in `gui/i18n/<lang>.toml` (key-based; `vi` default, `en`); adding a UI language = adding one catalog file. CLI output is English (IT users).
- **Theme (GUI)**: `gui/theme/` owns every colour, size and font (`Tokens`, Qt-free `build_stylesheet`, `apply_theme`); `tokens.py`/`stylesheet.py` import no Qt. No colour literal elsewhere under `gui/` (test-enforced). Cards are `QFrame` with dynamic property `card=True`, accent buttons `primary=True` (set before showing, or unpolish/polish).
- **Document languages**: language packs (§8); enabled list in config `languages = ["vi", "en"]`.
- **Project docs language**: English is the source of truth. Translations may be added later under `docs/i18n/<lang>/` mirroring `docs/`; not planned now.
- **Offline guarantee**: network-ban import test + socket-blocking pytest fixture for the whole suite.
- **Originals**: `common/fs.open_readonly()` is the only way to open user files.

### OCR confidence buckets (`ocr/confidence.py`)

- Engines report the mean word confidence on **0-100**; the index stores it on **0-1** (`PageRecord.ocr_confidence`). `bucket()` takes 0-100, `ocr_label()` takes the stored 0-1 value, `to_unit()` converts.
- Thresholds live in config `[confidence]`: `good_min = 85.0`, `fair_min = 65.0`, valid when `0 <= fair_min < good_min <= 100`. Rule: `>= good_min` → `good`; `>= fair_min` → `fair`; below → `blurry`; no confidence (text-layer page) → no bucket.
- The thresholds are provisional until the OCR accuracy set B (M3-T05) confirms them.
- The GUI will show: good = nothing; fair = "Hard to read – check the original"; blurry = "Very blurry scan – results may be missing". The strings belong to the GUI milestone; this layer gives only the bucket.

## 7. Extension points

| To add | Touch only |
| --- | --- |
| A file type | new `extractors/<type>.py` + a line in `builtin_extractors()` + tests (skill `docsearch-extractor`) |
| An OCR engine / preprocess step | new module in `ocr/` + registration + benchmark row |
| An archive format | new `archives/<format>_reader.py` + a line in `builtin_archive_readers()` + tests (D-073) |
| A CLI command | `cli/commands/<name>.py` + service method (skill `docsearch-cli-command`) |
| A DB change | new migration file + repository method + this doc §4 |
| A finance pattern | `text/finance.py` rule + unit tests + golden queries |
| A document type (contract, invoice, ...) | new reader in `fields/` (or the type's own package) implementing `DocumentReader` + one registration. A reader claims a document from its page text; when two readers claim it, no record is made (M15-T04) |
| A document language | new `text/languages/<code>/` pack + registration + tessdata file + tests (§8) |
| A UI language | new `gui/i18n/<code>.toml` (key-parity test enforces completeness) |

## 8. Languages (extensible; only `vi` and `en` are built now)

Everything language-specific lives in a **language pack**; core code never hard-codes Vietnamese or English rules.

| Concern | Where the language plugs in |
| --- | --- |
| OCR | `"+".join(pack.tesseract_code for enabled packs)` → `"vie+eng"`; tessdata files bundled per pack |
| Accent-insensitive search | Generic: NFC + casefold + strip combining marks. Pack adds `fold_map` (must be 1:1 chars to keep offsets, D-004) – e.g. `đ→d` |
| Finance tokens | `FinanceRules` per pack: separators (`1.500.000` vs `1,500,000`), date order (DMY/MDY/YMD), currency words (`đ`, `VNĐ`, `USD`), code labels (`MST`, `HĐ`), written-date words (`ngày`, `tháng`, `năm`) |
| Legacy encodings | `legacy_converters` – VNI/TCVN3 in `vi`; none in `en` |
| Tokenizing | FTS5 `unicode61` works for space-separated scripts. Packs with `word_segmentation=True` (Thai, Chinese, Japanese) must be searched through the trigram table – documented limit, implement when such a pack is added |
| UI text | Separate from document languages: `gui/i18n/<code>.toml` |

Adding a language later = one pack folder + its tessdata + tests + golden queries for that language; no change to services, index or search. Conflicting fold rules between enabled packs are rejected at startup with a clear error.

## 9. AI providers and the privacy gateway (future – roadmap M17–M19, D-014)

Reserved design so earlier code does not block it:

```
docsearch.privacy/        core, offline: detectors (patterns + checksums, party lists, local NER),
                          pseudonymizer (consistent placeholders, in-memory mapping), payload preview,
                          restore, encrypted audit log
docsearch.ai/             AiProvider protocol (local model adapter lives here); assistant logic with
                          citation + validation rules
src/docsearch_cloud/      SEPARATE optional package/distribution – the only code allowed to use the network;
                          implements AiProvider; receives text only from docsearch.privacy
```

Rules:
- The network-ban test keeps covering `docsearch` and `docsearch_testkit`; only `docsearch_cloud` is exempt, and it may import nothing from the core except `docsearch.ai` (provider protocol) and `docsearch.privacy` (redacted payload type).
- Cloud providers accept only a `RedactedPayload` type that can be created solely by the privacy gateway – raw text cannot be passed by mistake (enforced by types and a test).
- Gateway fails closed; IT policy setting can disable cloud AI entirely; API keys live in Windows Credential Manager.

## 10. Agent interfaces (M12 MCP tool server, D-086; finance agent roadmap M20, D-015)

```
docsearch.agent_tools/    interface layer: Tool protocol + registry, input schemas, result shaping
                          (relative folder, untrusted-content label, size caps); M12 tools:
                          search_documents, read_page, index_status – thin adapters over services/,
                          same results as CLI and GUI. get_invoices (M13-T16; XML, PDF and scan
                          since M15-T15) and get_contracts (M15-T15) list documents over
                          InvoiceListService and ContractService (D-123); shared arguments in
                          list_args.py, field values in record_shape.py. No answer service is
                          reachable from here (tested). Checks follow in M16.
docsearch.mcp/            interface layer above agent_tools: MCP over stdio only (newline-delimited
                          JSON-RPC 2.0, stdlib, no listener). Two eras (D-088): 2026-07-28 (`_meta` on
                          every request, server/discover) and 2025-11-25 (initialize, ping). framing
                          (1 MB cap), protocol, session (dispatch, listing), calls (rate limit, name,
                          access, tool run), audit, server (`python -m docsearch.mcp`; the agent app
                          starts it as `docsearch mcp serve`, T04).
services/agent_access.py  the access rules shared by CLI, GUI and server: MCP on/off with the accepted
                          warning version (config [agents]), agent clients (table agent_clients,
                          migration 0010: pending / approved / revoked, text allowed, last used)
services/agent_setup.py   the MCP launch command of the running program and the setup snippets
                          (Claude Desktop, Claude Code, generic), shared by `docsearch mcp config`
                          and the app's AI agents section (M12-T04/T05)
docsearch.workflows/      (M20) workflow recipes (deterministic steps + AI steps via AiProvider), approvals
```

Rules:
- Agent tools are a third interface next to `cli` and `gui`: they call `services` only and add no business logic (parity tests against the CLI). Import-linter puts `agent_tools` between `cli | gui` and `services` and forbids it every infrastructure package (M12-T02).
- Access is checked on every tool call (`AgentAccessService.access_for`): `none` when MCP is off, the warning version is outdated, or the client is pending or revoked; `details` (file details, no document text) by default; `text` (snippets, `read_page`) only when the user allowed it after a second warning. Until the privacy gateway exists (M19) there is no redaction; afterwards it becomes the default for `text` clients.
- Tools are read-only. Side effects (exports) become pending requests approved in the GUI.
- Tool results carry document ids (the index file id), the file name, the number of its indexed folder and the folder below it (D-087) – never full paths; `read_page` reads through `services/page_text.py`; document text is wrapped and labelled as untrusted content.
- The server is hand-written on the standard library (the official MCP SDK needs HTTP libraries) and stays inside `docsearch`, so the network-ban test covers it; it opens no socket. stdout carries protocol messages only; the audit line per call (client, tool, count, duration, text yes/no) goes to the log, never the query or document text.
