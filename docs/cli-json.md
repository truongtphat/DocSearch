# DocSearch command-line JSON

This page is the contract for scripts and AI agents that call `docsearch` with `--json`.
It lists every key that `docsearch search --json`, `docsearch status --json`,
`docsearch invoices ... --json`, `docsearch contracts ... --json` and `docsearch logs --json` print,
with its type and meaning. The test suite checks the real output against these tables, so the
page and the program agree.

## Versioning

- Every search, status and field-answer object carries `schema_version` (currently `1`).
- The output of `invoices list` has its own version, `schema_version` `2` (it was `1` before the
  combined list of PDF and scan records). Version 2 changed the types of some invoice keys, which are now
  nullable because a PDF or scan record may lack them; the rows gained `ref`, `source`, `settled`,
  `to_check` and `copies`, the query gained `sources` and `needs_checking`, the totals gained
  `to_check` and `copies`, and the object gained `without_currency`. The other invoice objects
  carry no version.
- `schema_version` grows only for a breaking change: a key is renamed, removed or changes type or meaning.
- New keys may be added at any time without a bump. Consumers must ignore unknown keys.
- Output is one JSON document on stdout. Messages and errors go to stderr.

## Document text

No document text is printed except the `snippet` field of a hit (text around the match, with
accents). Use `--no-snippets` to print none: every `snippet` is then `null` and every
`highlights` list is empty. File names, folders, dates and OCR confidence are always printed.
A browse (`search` with no words) never prints document text. The values of contracts and of
invoices read from PDFs and scans (parties, numbers, amounts, `as_written`) are text taken from
the documents. The contract and invoice commands print them on purpose: `docsearch contracts show`
(every field of the contract), `docsearch contracts list` (the row values: number, title, parties,
value and dates), `docsearch invoices list` and `show` (party and item names). A contract's text is
never logged. `docsearch fields` prints the value in use after an answer: the corrected text, or the
value as read when the answer is confirmed or undone.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | OK: the command ran and found something (search) or finished (other commands). |
| 1 | Failure: for example the index cannot be read, or the Excel file cannot be written (`invoices export`). |
| 2 | Bad query or option: for example an unknown `--match` value, an empty query with no filter, or `--exact` with `--fuzzy`. For `invoices` and `contracts`: a bad amount or date, a range whose start is after its end, an amount of 10**15 or more or with more than two decimals, an unknown invoice or contract, an export file that exists without `--overwrite`, or a refused `fields` answer (a bad value, a value read again, nothing to undo, an unknown contract or field). A refused answer prints nothing on stdout and one plain line on stderr. For `logs`: a bad `--day`, `--lines` below 1 or an unknown `--level`. |
| 3 | Configuration error: the settings file is invalid. |
| 4 | All source folders are offline. |
| 5 | Nothing found (search, `invoices list`, `contracts list` and `logs`): the search ran, but no page, file, invoice, contract or log entry matched. The JSON on stdout is still complete. |

Exit code 5 is raised after the output is printed, so a script can read the JSON and still
check the code. A page past the end of the results with matches above 0 still exits 0.

### Search: pages view

Printed by `docsearch search --no-group --json`. One entry per matching page in `hits`.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `view` | string | Always `pages`. |
| `query` | object | What was asked and the filters used; see the Query section. |
| `total` | integer | Number of matching pages over all pages of results. |
| `page` | integer | Result page shown, starting at 1. |
| `page_size` | integer | Entries per page. |
| `elapsed_seconds` | number | Seconds the search took. |
| `searched_files` | integer | Files in the index that are not failures. |
| `searched_pages` | integer | Pages stored in the index. |
| `hits` | array | Matching pages. Each item has the keys of the Hit section and also `number`, the position of the hit across all pages (starting at 1). |

### Search: files view

Printed by `docsearch search --json` (the default, grouped by file). One entry per file in `files`.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `view` | string | Always `files`. |
| `query` | object | What was asked and the filters used; see the Query section. |
| `total_files` | integer | Number of files with a match, over all pages of results. |
| `total_hits` | integer | Number of matching pages, over all pages of results. |
| `page` | integer | Result page shown, starting at 1. |
| `page_size` | integer | Files per page. |
| `elapsed_seconds` | number | Seconds the search took. |
| `searched_files` | integer | Files in the index that are not failures. |
| `searched_pages` | integer | Pages stored in the index. |
| `files` | array | Matching files on this page. Each item has the keys of the File entry section. |

### Search: browse view

Printed by `docsearch search --json` when there are no words but a filter (for example
`--type pdf` or `year:2024`). Lists files only, never text.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `view` | string | Always `browse`. |
| `query` | object | What was asked and the filters used; `match` is `all`. See the Query section. |
| `browse` | boolean | Always `true`. Kept for compatibility. |
| `total_files` | integer | Number of files that match the filters, over all pages. |
| `page` | integer | Result page shown, starting at 1. |
| `page_size` | integer | Files per page. |
| `elapsed_seconds` | number | Seconds the browse took. |
| `searched_files` | integer | Files in the index that are not failures. |
| `searched_pages` | integer | Pages stored in the index. |
| `sort` | string | Order used: `newest` or `oldest`. Kept for compatibility; also in `query.sort`. |
| `files` | array | Files on this page. Each item has the keys of the Browse file section. |

### Query

The `query` object of every search view. `text` is the query as typed; it is empty for a browse. `explanation` is the same in every search view (see the table).

| Field | Type | Meaning |
| --- | --- | --- |
| `text` | string | The words as typed on the command line. |
| `mode` | string | `normal`, `exact` (accents must match) or `fuzzy` (also finds OCR typos). |
| `match` | string | How the words combine: `phrase` (the default: the words together, in order), `all`, `any`, `prefix` or `contains`. `all` for a browse. |
| `sort` | string | `relevance`, `newest` or `oldest`. For a browse: the effective order, `newest` or `oldest`. |
| `folder` | string or null | Only files in this folder and below, or `null` for every folder. |
| `kinds` | array | File types searched, for example `["pdf"]`. An empty array means every type. |
| `modified_from` | string or null | First modified day used (`YYYY-MM-DD`), or `null`. |
| `modified_to` | string or null | Last modified day used (`YYYY-MM-DD`), or `null`. |
| `snippets` | boolean | `false` when `--no-snippets` was given. |
| `explanation` | object or null | What the search looked for, as typed: `words` (as typed, accents kept), `unaccented` (accent-less forms, only where they differ), `amounts`, `dates`, `codes` (each as typed), and `ocr_variants` (words also searched with OCR-typo tolerance, empty unless `--fuzzy`). Each is an array of strings, empty when unused. `null` for a browse. Filter words such as `type:pdf` are not in it. |

### Hit

One matching page, as the items of `hits` in the pages view. The files view has the same
keys inside each file's `hits` list.

| Field | Type | Meaning |
| --- | --- | --- |
| `path` | string | Full path of the file. |
| `file_name` | string | File name with its extension. |
| `folder` | string | Folder that holds the file. |
| `modified` | string | Local modified day of the file (`YYYY-MM-DD`). |
| `kind` | string | File type: `pdf`, `docx`, `doc`, `xlsx` or `einvoice` (an e-invoice XML file). |
| `unit_label` | string | What the number counts: `page`, `section` or `sheet`. |
| `unit_number` | integer | Number of the matching page, section or sheet, starting at 1. |
| `snippet` | string or null | Text around the match with accents; `null` with `--no-snippets`. |
| `highlights` | array | Pairs `[start, end]` of the matched words inside `snippet`; empty with `--no-snippets`. |
| `highlight_kinds` | array | One entry per item of `highlights`, in the same order: `exact` when the page word is the word typed (accents and case as typed, case ignored), `normalized` when it matched only after removing accents or through a finance token or OCR-typo variant. Empty when there are no highlights. |
| `source` | string | `text` when the words came from the file itself, `ocr` when they came from OCR. |
| `ocr_confidence` | number or null | Mean OCR confidence from 0 to 1; `null` for text taken from the file. |
| `score` | number | Ranking score; higher is better. |

### File entry

One matching file, as the items of `files` in the files view.

| Field | Type | Meaning |
| --- | --- | --- |
| `number` | integer | Position of the file across all pages of results, starting at 1. |
| `path` | string | Full path of the file. |
| `file_name` | string | File name with its extension. |
| `folder` | string | Folder that holds the file. |
| `modified` | string | Local modified day of the file (`YYYY-MM-DD`). |
| `kind` | string | File type: `pdf`, `docx`, `doc`, `xlsx` or `einvoice` (an e-invoice XML file). |
| `hit_count` | integer | Number of matching pages or sections in the file. |
| `units` | array | Numbers of all matching pages or sections, ascending. |
| `best_unit` | integer | Number of the best-ranked matching page or section. |
| `hits` | array | The best matching units of the file (up to 20), each with the keys of the Hit section. |

### Browse file

One file, as the items of `files` in the browse view.

| Field | Type | Meaning |
| --- | --- | --- |
| `number` | integer | Position of the file across all pages of results, starting at 1. |
| `path` | string | Full path of the file. |
| `file_name` | string | File name with its extension. |
| `folder` | string | Folder that holds the file. |
| `kind` | string | File type: `pdf`, `docx`, `doc`, `xlsx` or `einvoice` (an e-invoice XML file). |
| `modified` | string | Local modified day of the file (`YYYY-MM-DD`). |
| `page_count` | integer or null | Pages of the file, or `null` when not known. |

### Status

Printed by `docsearch status --json`. Without an index, `indexed` is `false` and the counts are zero.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `indexed` | boolean | `true` when an index exists. |
| `files_by_state` | object | Number of files per indexing state. Keys are state names; they are not listed here. |
| `files_by_kind` | object | Number of files per file type. Keys are type names; they are not listed here. |
| `pages` | integer | Pages stored in the index. |
| `ocr` | object | OCR progress; see the Status: ocr section. |
| `last_run` | object or null | Summary of the last indexing run, or `null` when none has run. Its inner keys are not listed here. |
| `failures_by_reason` | object | Number of failed files per reason. Keys are reason codes; they are not listed here. |

### Status: ocr

The `ocr` object of the status output.

| Field | Type | Meaning |
| --- | --- | --- |
| `done` | integer | Pages read by OCR so far. |
| `total` | integer | Pages waiting for OCR or read by it. |
| `running` | integer | Pages being read now. |
| `failed` | integer | Pages OCR could not read. |
| `paused` | boolean | `true` when OCR is paused. |
| `pages_per_minute` | number or null | Recent OCR speed, or `null` when not known yet. |
| `eta_seconds` | number or null | Estimated seconds left, or `null` when not known. |
| `unavailable` | string or null | Reason code while OCR cannot run (Tesseract or its language data missing); `null` otherwise. Pages wait until it clears. |

## Invoices

Printed by `docsearch invoices list|show|export --json`. Amounts are **strings**, never JSON
numbers: they are exact decimals as written in the e-invoice (`"1358023.00"`), and a JSON number
would be read as a float by many tools and lose cents. Dates are `YYYY-MM-DD`. The `sort` value
is the `--sort` spelling: `date-desc`, `date-asc`, `total-desc`, `total-asc` or `seller`.

### Invoices: list

Printed by `docsearch invoices list --json`. `invoices` holds one Invoice row per invoice of this
page, `totals` one Invoice totals object per currency of all matching invoices.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `query` | object | The filters, sort and paging as used; see Invoice query. |
| `total` | integer | Number of matching invoices over all pages. |
| `offset` | integer | Rows skipped before this page. |
| `invoices` | array | Rows on this page, XML invoices and PDF or scan records. Each item has the keys of Invoice row. |
| `totals` | array | Count and sums per currency of all matching invoices. Each item has the keys of Invoice totals. |
| `without_currency` | integer | PDF and scan records of all matching rows that have a total and no currency; they are in no `totals` item. |

### Invoice query

The `query` object of the list. Filters the command did not get are `null` (or `false`).

| Field | Type | Meaning |
| --- | --- | --- |
| `seller` | string or null | Part of the seller name; accents and case are ignored. |
| `buyer` | string or null | Part of the buyer name; accents and case are ignored. |
| `tax_code` | string or null | Seller or buyer tax code; spaces are ignored. |
| `total_min` | string or null | Lowest total, inclusive. |
| `total_max` | string or null | Highest total, inclusive. |
| `period` | string or null | Quick period on the issue date, for example `this-month`. |
| `date_from` | string or null | First issue date, inclusive. |
| `date_to` | string or null | Last issue date, inclusive. |
| `flagged_only` | boolean | Only invoices with at least one failed check. |
| `currency` | string or null | Currency code, for example `VND`. |
| `sort` | string | Order used: `date-desc`, `date-asc`, `total-desc`, `total-asc` or `seller`. |
| `limit` | integer | Rows per page. |
| `offset` | integer | Rows skipped. |
| `sources` | array | The sources listed, in the order `xml`, `pdf`, `scan`; every source when the command gave none. |
| `needs_checking` | boolean | Only PDF and scan records with a field still to check (XML invoices are left out). |

### Invoice row

One row of a list, as the items of `invoices`: an XML invoice (`source` `xml`) or a record read
from a PDF or a scan (`pdf` or `scan`). `id` is unique only together with `source`; `ref` is the
form to give to `invoices show`: the bare `id` for an XML invoice, `r` and `id` for a record. The
same keys start the Invoice detail. `fields` takes the `r` ref of a record or its path; a bare
number there names a contract only, and values read from an XML invoice cannot be answered. Amounts are exact decimals as strings.
For a record, `file` and `pdf` are the PDF or scan, and `form`, `serial`, `number`, `issue_date`,
`seller`, `seller_tax_code`, `buyer`, `buyer_tax_code`, `currency`, `subtotal`, `vat` and `total`
are `null` when the value was not read. A record's amounts are left out of the totals while
`settled` is `false`.

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | Invoice ID for `xml`, record ID for `pdf` and `scan`. |
| `ref` | string | The ref: `12` for an XML invoice, `r12` for a record. Use it with `invoices show`. |
| `source` | string | `xml`, `pdf` or `scan`. |
| `settled` | boolean | `true` when the amounts may enter a total. Always `true` for `xml`. |
| `to_check` | integer | Fields of the record still to check; `0` for `xml`. |
| `copies` | integer | Other records of the same copy group; `0` for `xml`. |
| `file` | string or null | Path of the e-invoice XML file, or of the PDF or scan for a record. |
| `form` | string or null | Invoice form number. |
| `serial` | string or null | Invoice serial. |
| `number` | string or null | Invoice number, as text (leading zeros kept). |
| `issue_date` | string or null | Issue date (`YYYY-MM-DD`). |
| `seller` | string or null | Seller name. |
| `seller_tax_code` | string or null | Seller tax code as written. |
| `buyer` | string or null | Buyer name. |
| `buyer_tax_code` | string or null | Buyer tax code as written. |
| `currency` | string or null | Currency code, for example `VND`. |
| `subtotal` | string or null | Total before VAT (exact decimal). |
| `vat` | string or null | Total VAT (exact decimal). |
| `total` | string or null | Total payable (exact decimal). |
| `flags` | array | Codes of the failed checks, for example `total`; empty when none. |
| `pdf` | string or null | Path of the linked PDF; for a record, the same as `file`; `null` when no single PDF is linked. |

### Invoice totals

One currency of the totals of a list. Sums of missing amounts count as zero. Only settled amounts
are summed: each XML invoice once, each group of PDF or scan copies once.

| Field | Type | Meaning |
| --- | --- | --- |
| `currency` | string | Currency code. |
| `count` | integer | Number of invoices in this currency. |
| `subtotal` | string | Sum of the totals before VAT (exact decimal). |
| `vat` | string | Sum of the VAT (exact decimal). |
| `total` | string | Sum of the totals payable (exact decimal). |
| `to_check` | integer | Groups of PDF or scan records whose amount is not settled; they are not added. |
| `copies` | integer | Records left out of the sums because another record of their copy group is counted. |

### Invoice detail

Printed by `docsearch invoices show REF_OR_PATH --json` for an XML invoice. The keys from `id` to
`pdf` have the meaning of Invoice row; the others are listed here too:

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | Invoice ID. |
| `ref` | string | The ref of the invoice: its ID. |
| `source` | string | Always `xml`. |
| `settled` | boolean | Always `true` for an XML invoice. |
| `to_check` | integer | Always `0` for an XML invoice. |
| `copies` | integer | Always `0` for an XML invoice. |
| `file` | string | Path of the e-invoice XML file. |
| `form` | string | Invoice form number. |
| `serial` | string | Invoice serial. |
| `number` | string | Invoice number, as text. |
| `issue_date` | string | Issue date (`YYYY-MM-DD`). |
| `seller` | string | Seller name. |
| `seller_tax_code` | string or null | Seller tax code as written. |
| `buyer` | string | Buyer name. |
| `buyer_tax_code` | string or null | Buyer tax code as written. |
| `currency` | string | Currency code. |
| `subtotal` | string or null | Total before VAT (exact decimal). |
| `vat` | string or null | Total VAT (exact decimal). |
| `total` | string | Total payable (exact decimal). |
| `flags` | array | Codes of the failed checks. |
| `pdf` | string or null | Path of the linked PDF, or `null`. |
| `exchange_rate` | string or null | Exchange rate of a foreign-currency invoice. |
| `discount` | string or null | Total commercial discount. |
| `total_in_words` | string or null | Total in words, as written. |
| `signing_date` | string or null | Date of the signature (`YYYY-MM-DD`); not verified. |
| `kind` | string | `original`, `adjustment` or `replacement`. |
| `related_invoice` | string or null | `form/serial/number` of the adjusted or replaced invoice. |
| `signature_present` | boolean | `true` when a signature block exists; not verified. |
| `tax_authority_code` | string or null | Tax authority code. |
| `pdf_link` | string | How the PDF was linked: `stem`, `text`, `none` or `several`. |
| `lines` | array | Item lines in document order. Each item has the keys of Invoice line. |
| `rates` | array | Tax summary rows, one per VAT rate. Each item has the keys of Invoice rate. |
| `flag_details` | array | Failed checks with their values. Each item has the keys of Invoice flag. |

### Invoice record detail

Printed by `docsearch invoices show r12 --json` for a record read from a PDF or a scan (or by its
path). It has the keys of Invoice row, with `source` `pdf` or `scan`, and these two more. It has
no `lines`, `rates` or `flag_details`: its failed checks are the `flags` codes.

| Field | Type | Meaning |
| --- | --- | --- |
| `fields` | array | The values read from the file, one item per field, in the Contract field shape (see Contract field). |
| `copy_files` | array | Paths of the other files of the same copy group; an empty array when there are none. |

### Invoice line

One item line, as the items of `lines` in Invoice detail.

| Field | Type | Meaning |
| --- | --- | --- |
| `number` | integer or null | Line number (STT). |
| `name` | string | Item name. |
| `unit` | string or null | Unit name. |
| `quantity` | string or null | Quantity (exact decimal). |
| `unit_price` | string or null | Unit price (exact decimal). |
| `discount` | string or null | Discount amount of the line. |
| `amount` | string or null | Amount before VAT (exact decimal). |
| `vat_rate` | string or null | VAT rate as written, for example `10%`, `KCT` or `0%`. |
| `discount_line` | boolean | `true` when the line is a commercial discount. |

### Invoice rate

One VAT-rate row of the tax summary, as the items of `rates` in Invoice detail.

| Field | Type | Meaning |
| --- | --- | --- |
| `vat_rate` | string | VAT rate as written. |
| `taxable_amount` | string | Taxable base for this rate (exact decimal). |
| `vat_amount` | string or null | VAT for this rate; `null` for `KCT` and `KKKNT`. |

### Invoice flag

One failed check, as the items of `flag_details` in Invoice detail.

| Field | Type | Meaning |
| --- | --- | --- |
| `code` | string | Stable check code, for example `total` or `tax_code`. |
| `values` | object | The values the check found, by name, for example `expected` and `found` (strings). |

### Invoices: export

Printed by `docsearch invoices export FILE.xlsx --json`.

| Field | Type | Meaning |
| --- | --- | --- |
| `exported` | integer | Number of invoices written to the Excel file. |
| `file` | string | Path of the Excel file written. |

## Contracts

Printed by `docsearch contracts list|show|export --json`. Amounts are **strings**, never JSON
numbers, as for invoices: they are exact decimals (`"1200000.00"`). Dates are `YYYY-MM-DD`. The
`sort` value is the `--sort` spelling: `date-desc`, `date-asc`, `value-desc`, `value-asc` or
`end-asc`. Contract values, party names and `as_written` are text taken from the documents.

### Contracts: list

Printed by `docsearch contracts list --json`. `contracts` holds one Contract row per contract of
this page, `totals` one Contract totals object per currency of all matching contracts.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `query` | object | The filters, sort and paging as used; see Contract query. |
| `total` | integer | Number of matching contracts over all pages. |
| `offset` | integer | Rows skipped before this page. |
| `contracts` | array | Contracts on this page. Each item has the keys of Contract row. |
| `totals` | array | Count, settled sum and values to check per currency of all matching contracts. Each item has the keys of Contract totals. |

### Contract query

The `query` object of the list. Filters the command did not get are `null` (or `false`).

| Field | Type | Meaning |
| --- | --- | --- |
| `party` | string or null | Part of a party name; accents and case are ignored. |
| `tax_code` | string or null | Tax code of a party; spaces are ignored. |
| `value_min` | string or null | Lowest value, inclusive. |
| `value_max` | string or null | Highest value, inclusive. |
| `date_from` | string or null | First signing date, inclusive. |
| `date_to` | string or null | Last signing date, inclusive. |
| `ends_from` | string or null | First end date, inclusive. |
| `ends_to` | string or null | Last end date, inclusive. |
| `currency` | string or null | Currency code, for example `VND`. |
| `needs_checking` | boolean | Only contracts with a value or a date still to check. |
| `sort` | string | Order used: `date-desc`, `date-asc`, `value-desc`, `value-asc` or `end-asc`. |
| `limit` | integer | Rows per page. |
| `offset` | integer | Rows skipped. |

### Contract row

One contract of a list, as the items of `contracts`. The same keys start the Contract detail.

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | Contract ID; use it with `contracts show`. |
| `file` | string | Path of the contract's file. |
| `number` | string or null | Contract number as written. |
| `title` | string or null | Title as written. |
| `signing_date` | string or null | Signing date (`YYYY-MM-DD`). |
| `end_date` | string or null | End date (`YYYY-MM-DD`). |
| `parties` | array | Party names as written, in document order; rejected names are left out. |
| `value` | string or null | Contract value (exact decimal). |
| `currency` | string or null | Currency code, for example `VND`. |
| `value_settled` | boolean | `true` when the value and its currency are settled and count in the totals. |
| `to_check` | integer | Number of fields still to check. |
| `copies` | integer | Number of other files holding a copy of this contract (the same contract in another file, for example a Word file and a scan); `0` when there is none. Every file stays a row. |
| `appendix_of` | string or null | Number of the contract this appendix belongs to, as written. |

### Contract totals

One currency of the totals of a list. Only settled values are summed. A contract and its copies
count once: a group of copies counts once when one of its files has a settled value, and waits
once (in `to_check`) when none has.

| Field | Type | Meaning |
| --- | --- | --- |
| `currency` | string | Currency code. |
| `count` | integer | Number of contracts (copies counted once) whose settled value is in `total`. |
| `total` | string | Sum of the settled values, each contract once (exact decimal). |
| `to_check` | integer | Number of contracts (copies counted once) with a value in this currency that is not settled yet. |

### Contract detail

Printed by `docsearch contracts show ID_OR_PATH --json`. The keys from `id` to `appendix_of` have
the meaning of Contract row; the others are listed here too:

| Field | Type | Meaning |
| --- | --- | --- |
| `id` | integer | Contract ID. |
| `file` | string | Path of the contract's file. |
| `number` | string or null | Contract number as written. |
| `title` | string or null | Title as written. |
| `signing_date` | string or null | Signing date (`YYYY-MM-DD`). |
| `end_date` | string or null | End date (`YYYY-MM-DD`). |
| `parties` | array | Party names as written. |
| `value` | string or null | Contract value (exact decimal). |
| `currency` | string or null | Currency code. |
| `value_settled` | boolean | `true` when the value counts in the totals. |
| `to_check` | integer | Number of fields still to check. |
| `copies` | integer | Number of other files holding a copy of this contract; `0` when there is none. |
| `appendix_of` | string or null | Number of the contract this appendix belongs to. |
| `source` | string | Where the text came from: `text` (text layer), `word` (Word file) or `scan` (OCR). |
| `copy_files` | array | Paths (strings) of the other files holding a copy of this contract; empty when there are none. |
| `fields` | array | Every field read from the contract. Each item has the keys of Contract field. |

### Contract field

One field read from a contract, as the items of `fields` in Contract detail.

| Field | Type | Meaning |
| --- | --- | --- |
| `name` | string | Field name, for example `contract_value` or `party_name`. |
| `index` | integer | Position of a repeated field: 0 for the first party, 1 for the second. |
| `value` | string or null | The value in use, with the answers applied, as text; `null` when rejected. |
| `read_value` | string | The value as DocSearch read it, as text (before any answer). |
| `as_written` | string | The passage exactly as written in the document. |
| `page` | integer | Page number (1-based). |
| `level` | string | `sure` or `check`: how sure DocSearch is of the value it read. |
| `state` | string | `read`, `confirmed`, `corrected` or `rejected`. |

### Contracts: export

Printed by `docsearch contracts export FILE.xlsx --json`.

| Field | Type | Meaning |
| --- | --- | --- |
| `exported` | integer | Number of contracts written to the Excel file. |
| `file` | string | Path of the Excel file written. |

### Fields: answer

Printed by `docsearch fields confirm|correct|reject|undo ID_OR_PATH FIELD --json`. `--position N`
(1-based, default 1) picks one of a repeated field. The `field` object is the field after the
answer, with its `value` in use; the Contracts lists and totals use the same value at once.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output: 1. |
| `id` | integer | Record ID of a contract (the bare number), or of an invoice record read from a PDF or scan (its ref `r12`, or its path). |
| `file` | string | Path of the record's file. |
| `field` | object | The field after the answer. Each item has the keys of Contract field. |

## Logs

Printed by `docsearch logs --json`. With `--follow --json` there is no output object: each new
entry is printed as one Logs entry object on its own line. The files are the daily log files of
the app, the background indexer and the command line (D-101). Their lines hold paths, settings,
reason codes and tracebacks, never document text. `docsearch logs --folder` prints the folder
path as plain text, also with `--json`.

### Logs: output

Printed by `docsearch logs --json`. One object for the day read.

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | integer | Version of this output (see Versioning). |
| `day` | string | Day read, as `YYYY-MM-DD`. |
| `folder` | string | Folder that holds the log files. |
| `level` | string | Level filter used: `all`, `warning` (warnings and worse) or `error`. |
| `contains` | string or null | Text filter used, or `null` for none. |
| `entries` | array | Matching entries, oldest first. Each item has the keys of Logs entry. Empty when none matched (exit 5). |
| `end_offset` | integer | Byte offset just after the last complete line read; `0` when the day has no file. |

### Logs: entry

One log record, as the items of `entries` (and each line of `--follow --json`).

| Field | Type | Meaning |
| --- | --- | --- |
| `time` | string | Local time of the record, ISO 8601 without a zone (`YYYY-MM-DDTHH:MM:SS.ffffff`). |
| `pid` | integer | Process id of the program that wrote it; `0` for a line with no entry start. |
| `program` | string | Name of the program from its start-up line (for example `cli`), or `?` when unknown. |
| `level` | string | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL`. |
| `logger` | string | Logger name, for example `docsearch.start`. |
| `message` | string | Text of the first line of the record. |
| `extra` | array | Following lines of the record, such as traceback lines; empty when none. |

## Examples

Pages view with `--no-snippets` (`docsearch --json search --no-group --no-snippets "hop dong"`):

```json
{
  "schema_version": 1,
  "view": "pages",
  "query": {
    "text": "hop dong",
    "mode": "normal",
    "match": "phrase",
    "sort": "relevance",
    "folder": null,
    "kinds": [],
    "modified_from": null,
    "modified_to": null,
    "snippets": false
  },
  "total": 1,
  "page": 1,
  "page_size": 10,
  "elapsed_seconds": 0.0123,
  "searched_files": 3,
  "searched_pages": 4,
  "hits": [
    {
      "number": 1,
      "path": "D:\\Demo\\HopDong\\hop-dong-2024.pdf",
      "file_name": "hop-dong-2024.pdf",
      "folder": "D:\\Demo\\HopDong",
      "modified": "2024-03-15",
      "kind": "pdf",
      "unit_label": "page",
      "unit_number": 2,
      "snippet": null,
      "highlights": [],
      "source": "text",
      "ocr_confidence": null,
      "score": 1.234567
    }
  ]
}
```

Browse (`docsearch --json search --type pdf`):

```json
{
  "schema_version": 1,
  "view": "browse",
  "query": {
    "text": "",
    "mode": "normal",
    "match": "all",
    "sort": "newest",
    "folder": null,
    "kinds": ["pdf"],
    "modified_from": null,
    "modified_to": null,
    "snippets": true
  },
  "browse": true,
  "total_files": 1,
  "page": 1,
  "page_size": 10,
  "elapsed_seconds": 0.0008,
  "searched_files": 3,
  "searched_pages": 4,
  "sort": "newest",
  "files": [
    {
      "number": 1,
      "path": "D:\\Demo\\HopDong\\hop-dong-2024.pdf",
      "file_name": "hop-dong-2024.pdf",
      "folder": "D:\\Demo\\HopDong",
      "kind": "pdf",
      "modified": "2024-03-15",
      "page_count": 3
    }
  ]
}
```
