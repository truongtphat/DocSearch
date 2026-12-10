# Golden query file format

A golden list is a TOML file. Each `[[query]]` table is one search, written down in advance,
with the file and page where it must be found (`expect`) and where it must not be
(`must_not`). The loader is `docsearch.accuracy.golden.load_golden`; it rejects a bad file
with a message such as `<file>: query #3 (id=vi-money-002): expect.page: must be an integer of 1 or more`.

## Example

```toml
[[query]]
id = "vi-noaccent-001"              # required, unique, [a-z0-9-]+
query = "hop dong thue nha"         # required, not empty
tags = ["no_accents", "phrase"]     # optional, from the allowed tag list below
author = "generated"                # required: "generated" or a person's placeholder (P1, P2, ...)
options = { exact = false, fuzzy = false, type = "pdf", folder = "2024" }   # optional, all keys optional
expect = [ { file = "2024/Hop dong/HD_thue_nha_015.pdf", page = 2 } ]
must_not = [ { file = "2023/Bao cao/BC_01.pdf" } ]   # optional; page omitted = whole file
```

## Fields

| Field | Required | Rule |
| --- | --- | --- |
| `id` | yes | Unique within the file; matches `[a-z0-9-]+`. |
| `query` | yes | Non-empty text as the user would type it. |
| `tags` | no | Each tag must be in the allowed list. |
| `author` | yes | Non-empty. `generated` for generated queries; otherwise a placeholder such as `P1`. |
| `options` | no | Keys: `exact` (bool), `fuzzy` (bool), `type` (a file type value such as `pdf`, `docx`, `doc`, `xlsx`, `unknown`), `folder` (text), `match` (a match type: `all`, `any`, `phrase`, `prefix`, `contains`; default `all`). Any other key is an error. |
| `expect` | yes (may be `[]`) | Locations that must be found. Empty only if the tags include `negative`. |
| `must_not` | no | Locations that must not be found. |

A location is `{ file = "...", page = N }`. `file` is relative to the set root and uses `/`
separators, never `\`. `page` is optional (the whole file) and, when given, an integer of 1 or more.
Unknown keys inside a location are errors.

## Match types, date filters and browses

`options.match` says how the words combine: `all` (every word, the default), `any` (one of the
words), `phrase` (the whole text as one phrase), `prefix` (words that start with each typed word)
and `contains` (the typed text anywhere, also inside a word). The writer writes `match` only when
it is not `all`, so older files are unchanged. A bad value is an error on `options.match`.

Dates and browses need no option: they are written in the query text, as a user types them.
`date:2024-03-01..2024-03-31` (or `date:2024-03`, `date:2024-Q1`) limits the files by their date;
`type:pdf` limits them by type. A query with filters and no words is a browse: it lists every
file that matches, so its `expect` holds file locations (no `page`) and its `must_not` likewise.

```toml
[[query]]
id = "opt-any-001"
query = "hop dong"
tags = ["word"]
author = "generated"
options = { exact = false, fuzzy = false, match = "any" }
expect = [ { file = "2024/HD_01.pdf", page = 1 } ]
must_not = []
```

## Allowed tags

`accents`, `no_accents`, `d_letter`, `case`, `phrase`, `word`, `number`, `date`, `money`,
`code`, `person_name`, `company_name`, `english`, `line_break`, `table`, `header_footer`,
`negative`, `ocr`.

## Validation errors

Each error has the form `<file>: query #<n> (id=<id>): <field>: <problem>`. Fields named in
errors: `id`, `query`, `author`, `tags`, `options`, `options.<key>`, `expect`, `expect.file`,
`expect.page`, `must_not`, `must_not.file`, `must_not.page`, and the name of any unknown key.
Duplicate ids report the first query that used the id.

## Writing

`dump_golden(queries, path)` writes this format. `load_golden(dump)` gives back the same
queries (round trip). The generated list for set A is written by
`python -m docsearch_testkit golden --set-a DIR --out FILE.toml` (see `docsearch_testkit/golden_gen.py`).
