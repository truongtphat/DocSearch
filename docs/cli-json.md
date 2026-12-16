# DocSearch command-line JSON

This page is the contract for scripts and AI agents that call `docsearch` with `--json`.
It lists every key that `docsearch search --json` and `docsearch status --json` print, with
its type and meaning. The test suite checks the real output against these tables, so the
page and the program agree.

## Versioning

- Every search and status object carries `schema_version` (currently `1`).
- `schema_version` grows only for a breaking change: a key is renamed, removed or changes type or meaning.
- New keys may be added at any time without a bump. Consumers must ignore unknown keys.
- Output is one JSON document on stdout. Messages and errors go to stderr.

## Document text

No document text is printed except the `snippet` field of a hit (text around the match, with
accents). Use `--no-snippets` to print none: every `snippet` is then `null` and every
`highlights` list is empty. File names, folders, dates and OCR confidence are always printed.
A browse (`search` with no words) never prints document text.

## Exit codes

| Code | Meaning |
| --- | --- |
| 0 | OK: the command ran and found something (search) or finished (other commands). |
| 1 | Failure: for example the index cannot be read. |
| 2 | Bad query or option: for example an unknown `--match` value, an empty query with no filter, or `--exact` with `--fuzzy`. |
| 3 | Configuration error: the settings file is invalid. |
| 4 | All source folders are offline. |
| 5 | Nothing found (search only): the search ran, but no page or file matched. The JSON on stdout is still complete. |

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

The `query` object of every search view. `text` is the query as typed; it is empty for a browse.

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
