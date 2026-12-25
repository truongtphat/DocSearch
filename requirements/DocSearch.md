# DocSearch – Build Plan

Dec 3, 2026 · @Phat

## Goal and requirements

Build DocSearch: a Windows tool that finds words inside 5,000+ PDFs and Word files across deeply nested folders, with high accuracy, on a computer with 8 GB of RAM.

| Requirement | Decision |
| --- | --- |
| Operating system | Windows; each person runs it on their own PC for their own folders (no shared server) |
| Memory | 8 GB total; target peak under 1.5 GB while indexing |
| Volume | 5,000+ PDFs, share of scanned files unknown (measured by the survey) |
| File types | PDF (text and scanned), .docx, .doc; .xlsx later |
| Languages | Mixed Vietnamese and English |
| Interfaces | Desktop app for finance staff (menus in Vietnamese by default, English switch); command line for IT; a local MCP tool server for the user's own AI agent apps (built, M12, D-086); later (roadmap 4.0): a built-in finance agent |
| OCR output | Hybrid: text always in the database; searchable PDF copies optional |
| Accuracy | Top priority: measured by tests before and during the build |
| Originals | Never modified |
| Archives (.zip, .7z, .rar) | On request only: extracted into a new folder next to each archive, so the files inside get indexed; nothing existing is overwritten, the archive is not changed (D-073) |

## How it works

The tool indexes each file once and then searches only its database, so a search takes under 0.2 s without opening any PDF.

1. **Indexing** (slow, background, only new or changed files)
   1. Walk all folders with a streaming walker (no giant file list in memory).
   2. Detect changes by path, size and modified time; drop deleted files.
   3. Extract text: read directly from normal PDFs and Word files; OCR scanned PDF pages one page at a time.
   4. Save the text per page into one SQLite file (`index.db`) with its file path and page number.
2. **Searching** (instant): query the database and return file, page, highlighted snippet and text source (text or OCR with confidence).

Indexing runs in two passes. Pass 1 handles normal PDFs and Word files (minutes to an hour), so search is useful early. Pass 2 OCRs scanned pages in the background, with pause and resume, low priority and 2 workers by default.

**Hybrid OCR output.** OCR runs once per page and always feeds the database. Searchable copies are written to a separate cache folder, never over originals.

| Mode | What is kept | Use when |
| --- | --- | --- |
| index-only (default) | Text in the database | Lowest disk use |
| index + copy | Text + a searchable PDF in the cache folder | You want Ctrl+F in any PDF viewer |
| on demand | Copy made for one file from the desktop app | Only for files you open often |

## File changes (updated, deleted, moved)

Every `index` run checks all files first and changes only what changed. OCR, the costly step, is never repeated for a file whose content is unchanged.

| What happened | How it's detected | What the tool does |
| --- | --- | --- |
| New file | Path not in the database | Index it; if its content hash matches a removed file, reuse that text with no OCR |
| File updated | Size or modified time changed, then content hash differs | Delete its old pages and add the new ones in one transaction, so search never shows half a file |
| File only touched (same content) | Modified time changed, hash the same | Update the time only, no re-extract |
| File deleted | Path missing on disk | Remove its pages from search and delete its searchable copy |
| File renamed or moved | Old path missing + new path with the same hash | Update the path and keep the text; no OCR again |
| Drive or network folder offline | The folder itself can't be reached | Do nothing: mark files offline, never delete them from the index |
| File changes while being read, or is locked | Size/time differ before and after reading, or open fails | Retry on the next run; skip Word temp files (`~$*.docx`) |
| Result opened after the file vanished | File missing when you click | Show "moved or deleted" and offer a rescan |

- **Speed:** the check reads only file size and time, so 5,000 files take seconds. The hash (BLAKE2) is computed only for new or changed files.
- **Moves across runs:** text of removed files is kept for 30 days, so a file moved out and back later is still not re-OCRed.
- **When checks run:** on every `index` run. Automatic by default, three ways: a check when the app starts; a folder watcher (watchdog) while the app is open, updating within seconds; and a nightly Windows Task Scheduler run that works even when the app is closed. Each can be turned off in settings, and each event is confirmed by the same check.
- **Crash safety:** each file is written in one transaction, so a crash or power cut never leaves a file half indexed.
- **Tests:** the update tests in M2 and M3 cover each row of this table, including unplugging a drive mid-run.

## Architecture and tech stack

&#91;embedded content: DocSearch architecture · 2 interfaces, 4 core steps, 3 stores\]

Files flow left to right through the core into `index.db`; searches from either interface read only that file. Each file type is a small plugin, so adding `.xlsx` later touches nothing else.

| Part | Choice | Why |
| --- | --- | --- |
| Language | Python 3.12 | Best libraries for PDF, OCR and Office files |
| PDF + OCR | PyMuPDF with built-in Tesseract, `vie` + `eng` data | Fast, low memory, one OCR pass gives text and searchable page |
| Index | SQLite FTS5 | Built in, one file, very low memory |
| .docx | Read the file's XML directly | Light, no Word needed |
| .doc | Word via COM (`pywin32`), LibreOffice fallback | Best quality when Word is installed |
| .xlsx (later) | openpyxl read-only | Streams rows |
| CLI | Typer | Clean commands and help |
| Desktop | PySide6 (Qt) | Native look, handles long result lists |
| Open at page | The user's default PDF program: SumatraPDF `-page N`, a browser `#page=N`, else that program at page 1 (D-074) | Jumps to the matching page |
| Archives | Python `zipfile` for .zip; bundled 7-Zip console (`7z.exe`) for .7z and .rar | Offline, no extra install; 7-Zip also reads RAR |
| Packaging | PyInstaller | One installer, no Python needed |

## Vietnamese handling

Typing `hop dong` must find `hợp đồng`, and results must still show the original accents.

- **OCR languages:** Tesseract with `vie+eng`.
- **Accent-insensitive search:** SQLite FTS5 `unicode61 remove_diacritics 2`. SQLite's own tests confirm "Ha Noi" matches "Hà Nội".
- **The letter đ:** SQLite does not map `đ` to `d`, so the tool normalizes it before indexing and searching.
- **Unicode form:** all text and queries are converted to NFC, because PDFs mix composed and decomposed characters.
- **Two text columns:** original text for display, normalized text for search. An `--exact` option requires accents to match.
- **Legacy fonts (VNI, TCVN3/ABC):** older documents extract as garbled text such as `Hôïp ñoàng`. The tool detects and converts them with known mapping tables, scheduled after the survey shows how common they are.
- **OCR accent errors** (ơ/ờ/ở): covered by accent-insensitive search and an optional fuzzy (trigram) mode.

## Search results

Every result shows the file, page (or section for Word files), a snippet with the match highlighted, and whether the text came from the file or from OCR.

Results are grouped by file (D-066): one entry per file, listing its matching pages with a snippet for each. Files are ranked by their best match. `--no-group` (CLI) or the "Group by file" toggle (app) shows one row per page instead.

**Command line example**

```
> docsearch search "hop dong thue nha"

Found 23 results in 0.04 s  (searched 5,214 files, 98,450 pages)

 1. D:\Tai lieu\2024\Hop dong\HD_thue_nha_Q7.pdf     page 2     [OCR 91%]
    ...Bên A đồng ý cho Bên B thuê căn nhà theo [hợp đồng thuê nhà] số 15/2024...

 2. D:\Tai lieu\2023\Phap ly\Mau_hop_dong.docx       section 1  [text]
    ...MẪU [HỢP ĐỒNG THUÊ NHÀ] Ở (Ban hành kèm theo...

Showing 1–10 of 23.  Open: docsearch open 1   More: --page 2
```

- Ranked by relevance (BM25); `--sort newest|oldest` sorts by the file's modified date (D-080).
- Filters: `--folder`, `--type pdf|docx|doc`, `--exact` (accents must match), `--fuzzy` (allows OCR typos).
- Match types (D-080): exact phrase (default, D-093: the typed words together and in order, upper/lower case and accents ignored – "dai hoc y duoc" finds "Đại Học Y Dược"), `--match all` (every word, any order), `any` (any word), `prefix` (starts with), `contains` (text inside a longer word, e.g. part of an invoice number).
- Dates: the file's modified date, as a range or a quick period (`date:2024-03`, `date:2024-Q3`, `date:last-month` …). With no words and a filter, DocSearch lists the files that match, newest first.
- Quick periods (today, last 7 days, this/last month, this/last quarter, this/last year) use calendar quarters: Q1 is January to March (D-080).
- Browse: with no words and a filter, the matching files are listed, newest first; the app shows them too, with page 1 in the preview (D-080). The app's Advanced panel holds all these options, is folded by default and shows how many are set (D-080).
- JSON contract: `--json` has a documented, versioned schema ([docs/cli-json.md](../docs/cli-json.md)) and fixed exit codes: 0 found, 5 nothing found, 2 bad query or option, with `--limit N` and `--no-snippets` (D-083).
- Agent command: a ready-made read-only command in `integrations/agents/` lets the user's own AI agent search through the CLI. It uses `--no-snippets` by default, so no document text is sent unless the user asks for it, and the user is told that snippets go to their AI provider (D-081).
- OCR confidence label warns about hard-to-read scans.

**Desktop app (PySide6)**

- Search box that searches when Enter is pressed (D-062); filters for type, folder, exact and fuzzy. All search options (match type, dates and quick periods, type, folder, accents, OCR typos, sort, grouping) sit in a folded **Advanced** panel that shows how many options are set (D-080).
- Tabs in a top bar: **Overview** (first), **Search** (the start tab), **Activity**. The Overview tab shows how many documents and pages are indexed, what is still being read, and which files had problems; its numbers match `docsearch status` (the same status report, checked by a test).
- Result list on the left, preview of the matching text on the right. Results are grouped by file (D-066): a file with several matches is one expandable row ("2 matches · pages 25, 27"); expanding it shows one sub-row per page.
- Double-click opens the file at the matching page in the user's default PDF program (SumatraPDF `-page N`, Chrome/Edge/Firefox/Brave `#page=N`; other programs open page 1).
- Buttons: Open at page, Show in folder, Make searchable copy.
- Status bar: indexing progress, time left, pause and resume. Search works while indexing runs.
- The indexer runs as a separate process so the window never freezes.

## AI agents through MCP (built, M12, D-086)

- `docsearch-cli mcp serve` is a read-only MCP tool server over stdio (no network port) that an agent app on the same PC starts. It speaks MCP revisions 2026-07-28 and 2025-11-25 (D-088).
- Tools: `search_documents` (search and browse with all search options; the same files and pages as `search --json`), `read_page` (text access only; at most 8,000 characters), `index_status` (the same numbers as `status --json`).
- Access per agent app: `none` (every call refused), `details` (file name, folder below the indexed folder, page, date, text source, OCR confidence; no document text, no full path), `text` (also snippets and `read_page`, after a second warning).
- **Off by default.** Turning it on (Settings → AI agents, or `docsearch-cli mcp enable`) shows a warning that the user must accept: an agent that uses a cloud AI model sends what DocSearch gives it to its AI provider over the internet, and DocSearch cannot control that. A changed warning asks again.
- Each new agent app waits until the user approves it in the app or with `docsearch-cli mcp approve`; approval can be revoked and applies from the next call. The app name is self-declared, so approval is consent, not proof of identity.
- Limits: 50 results per call at most, 1 MB per message, 30 calls in 10 s per session.
- Document text in results is labelled as untrusted data; tools never change anything. Every call is logged (client, tool, counts) without the query or document text.
- The app and `docsearch-cli mcp clients --activity` show the recent calls (time, agent app, tool, allowed or blocked) – never the query or document text (D-103).
- When the privacy gateway exists (M19) it becomes the default for agent apps with text access (D-014).

## E-invoice data (planned, M13, D-085, D-086)

- DocSearch reads the official XML of Vietnamese e-invoices (Decree 123/2020, Circular 78/2021): seller, buyer, tax codes, form and serial, number, dates, line items, VAT per rate and totals, exactly as written – no OCR, no guessing. Each XML is linked to its PDF when one is found.
- Rule checks flag, never correct: tax code check digit, line amounts, VAT per rate, totals, allowed VAT rates, dates, amount in words, exchange rate. Digital signatures are recorded as present or absent, not verified.
- XML is untrusted input: no DTDs or entities, size and depth limits. Other XML files are counted by the survey and not indexed.
- An **Invoices** tab and `docsearch invoices list|show|export` give the same filters (seller, buyer, tax code, amount range, period, flagged only), totals per currency and an Excel export.
- AI agents get invoices through a `get_invoices` MCP tool; parties, tax codes and amounts only for agent apps allowed to see document text.

## Contract and invoice fields (M15, D-114)

- What is read: contracts from PDF files, scans and Word files (number, title, signing and end dates, duration, value, currency, parties with role, name and tax code, payment terms); invoices from PDF files and scans without XML (form, serial, number, issue date, seller and buyer, subtotal, VAT, total, amount in words, currency). The values are read by rules from the stored text, never guessed; the rules are not checked against the owner's real documents yet.
- Levels: every value is `sure` or `check`, with the reasons. A value that needs a check is shown as such and is never added to a total.
- Answers: a person confirms, corrects, rejects or undoes a value. The answer is stored in DocSearch; the file is never changed. An answer belongs to the content it was given for and is shared by its copies. When the file changes, the value is read again and the old answer does not carry over. A party's answer applies only to the value the person saw.
- Totals: only sure, confirmed or corrected values are added; the rest is counted beside the totals. A contract needs a settled value and currency; a PDF or scan invoice needs a settled serial, number, seller tax code, total and currency, and a settled subtotal and VAT when they were read (D-119). A contract or PDF invoice with copies counts once. A PDF is hidden while its XML invoice is listed, and an amount is not summed when copies disagree on it.
- AI agents: `get_contracts`, and `get_invoices` for PDF and scan records. Without text access an agent gets file details, ids and counts only; values come only with text access (D-123).
- Accuracy is not claimed here. It is measured on synthetic layouts that the rule writers did not see, and on hand-checked real contracts and invoices, once the owner supplies them.

## Easy to use for finance and accounting staff

The desktop app is built for office staff, not IT: one search box, plain words, no settings needed after installation. The command line stays for IT only.

**Simple by default**

- One search box like Google: type words, press Enter. No special syntax; quotes are optional.
- Interface in Vietnamese by default, with a `VI | EN` switch that changes the whole interface at once (one language at a time, D-103).
- Four tabs: Search, Invoices, Overview, Settings. Light or dark theme, or follow Windows (D-103).
- First-run wizard asks only the language and which folders to search, then opens Search while files are read in the background. All technical settings (OCR, DPI, workers) are hidden under Advanced.
- Opens from a desktop shortcut, a tray icon, or a hotkey (Ctrl+Alt+F, can be changed) from any program; the hotkey puts the cursor in the search box with the last query selected. The whole search can be done with the keyboard.

**Built for finance documents**

- **Amounts in any format:** `1500000`, `1.500.000`, `1,500,000` and `1.500.000 đ` find each other.
- **Dates in any format:** `15/03/2024`, `15-03-2024`, `15.03.2024` and `2024-03-15` find each other.
- **Codes:** invoice numbers, tax codes (MST) and contract numbers match exactly, with or without spaces and dashes.
- **Filters:** document year or date range, folder, file type (PDF, Word).

**Results people trust**

- Preview shows the real page image with the match highlighted, so staff can check a scan with their own eyes.
- Word files (`.docx`, `.doc`) are previewed with their original layout (fonts, tables, images) and the match highlighted. Microsoft Word makes a PDF copy in DocSearch's own data folder, kept until the file changes; the original file is never changed (D-067). If Word cannot do it, the preview shows the text.
- Buttons for the next and previous match in the same file, and one button per page with matches, showing how many.
- A line under the search box shows what DocSearch actually searched for (with and without accents, amount, date and code forms). Matches of the exact typed text are amber, matches found after normalization are blue – the same in the app and the command line (D-103).
- Plain-language warnings: "Blurry scan: some words may be missed" instead of "OCR 74%".
- Actions: Open at page, Open folder, Copy file path, Copy text, Print, and **Export results to Excel**.
- Recent and saved searches for repeated monthly or quarterly checks.

**Background work is always visible**

Scanning, OCR, reindexing and automatic updates all run in the background, and the user can always see what is happening, in plain words.

| Where | What it shows | Example |
| --- | --- | --- |
| Tray icon (next to the clock) | Colour and tooltip: idle, working, paused, problem | "Updating: 12 new files" |
| Status bar in the app | Current activity, progress bar, time left, Pause button | "Reading scanned documents: 12,480 of 48,300 pages, about 14 hours left" |
| Activity window (one click from the status bar) | The file being processed now, the queue, and a history of every run | "Now: HD\_thue\_nha\_Q7.pdf, page 3 of 6" |
| Banner above search results | Warns when results may be incomplete | "Still reading 1,240 scanned files. Some results may not appear yet." |
| Windows notification | Only when something finishes or needs attention | "Update finished: 25 new, 3 changed, 2 deleted" |
| Morning summary (after the nightly run) | What changed overnight, shown once when the app opens | "Last night: 25 new files, 3 updated, 2 removed, 1 could not be read" |
| Problem list | Files that could not be read, with a plain reason and a Retry button (also `docsearch retry`); pages that failed only because OCR was not available are retried by themselves once it is (D-097) | "Password protected", "File damaged", "File in use, will retry" |

- **Per-file status in results:** a file still waiting for OCR shows "Not fully read yet", so staff know why a scan might be missing.
- **Control:** Pause, Resume and "Update now" buttons; optional auto-pause when the computer is busy or on battery.
- **Rebuild index:** a button in Advanced, with a confirmation and an estimated time before it starts.
- **Quiet by default:** no pop-ups for routine work; notifications only for finished runs and problems, and they can be turned off.

**Usability testing:** 3 finance staff try 5 common tasks without help (find an invoice by number, a contract by company name, an amount, a date, and open the page). Problems found are fixed before release.

## Privacy: 100% offline

DocSearch never sends anything to the internet: no document text, no file names, no usage data. Everything runs and stays on the user's own PC.

**Your own AI agent (built, M12, D-086):** DocSearch still sends nothing itself. If you connect an AI agent app through MCP and that agent uses a cloud AI model, the agent sends what DocSearch gives it to its AI provider. MCP is therefore off by default, needs an accepted warning to turn on, needs your approval for each agent app, and gives no document text unless you allow it for that app.

**Future exception – optional cloud AI (roadmap M19, decision D-014):** a separately installed connector, off by default and lockable off by IT. Before anything is sent, a local privacy gateway replaces sensitive data (tax codes, ID and account numbers, phones, emails, invoice/contract numbers, names, companies, addresses, file names) with placeholders, sends only the minimum snippets, and shows the user the exact payload to approve. Answers are restored locally. The core app keeps every guarantee below.

**Offline by design**

- OCR runs locally (Tesseract inside PyMuPDF); no cloud OCR or AI service.
- No telemetry, no crash reporting, no online licence check, no automatic update check. New versions are installed from an installer file the IT person provides.
- The preview uses plain Qt widgets, not a built-in web browser (QtWebEngine), so no web engine is shipped.
- The installer adds a **Windows Firewall rule that blocks all outbound connections** for DocSearch, as a second guarantee.
- If SumatraPDF is used to open files, its update check is turned off in its settings.
- When the PC has no PDF program at all (and no SumatraPDF), the installer asks the user to approve installing SumatraPDF from a copy inside the setup file (never downloaded) and turns its update check off (D-072). When another PDF program is registered, SumatraPDF is not offered (D-074).

**Protecting the data on the PC**

The index holds the text of every document, so it is as sensitive as the files themselves.

- `index.db`, searchable copies and logs live in the user's own Windows profile folder, readable only by that Windows account.
- Logs record file paths and error reasons, never document text.
- The logs can be read in the app (Activity → Log, with day, level and word filters) and with `docsearch logs`; **Save logs for support** zips the last days' logs to a place the user picks, to send by hand (D-101).
- Optional: encrypt the index with Windows DPAPI (tied to the user's Windows login); cost on search speed is measured before enabling by default.
- Excluded folders: users can mark folders that must never be indexed.
- Uninstall asks whether to delete the index and searchable copies; "Delete index" is also a button in settings.

**How it is verified**

- An automated check fails the build if the code or any library imports network functions (`socket`, `requests`, `urllib`, `http`).
- The full test suite runs with the network disconnected and must pass.
- During testing, Windows Resource Monitor and the firewall log must show zero outbound connections from DocSearch over a full index and search session.

## Accuracy and test strategy

Accuracy is measured before features are built: every milestone must pass its tests, and the full suite reruns after every change.

**Three levels of accuracy**

1. **Text accuracy:** stored text matches the page. Exact for normal files; measured as character error rate (CER) for OCR, counting wrong accents.
2. **Search accuracy:** recall (every matching file and page found — most important), precision (results are relevant), and correct page number.
3. **Completeness:** every file is either indexed or listed in a failure report with its reason. Zero silent skips.

**Test data**

| Set | What | Why |
| --- | --- | --- |
| A. Generated | PDFs from known text, then fake scans: 200/300 DPI, tilt, blur, noise, grey background, faded ink, JPEG artifacts | Exact answers known; fully automatic CER and recall |
| B. Real samples | 20–50 of your files: good and bad scans, phone photos as PDF, .doc, VNI/TCVN3, stamps, signatures, tables | Real scans differ from generated ones |
| C. Edge cases | Encrypted, corrupt, 0-byte, 1,000+ pages, rotated, mixed pages, Vietnamese names, long paths, duplicates, fake .pdf | Tool must never crash or skip silently |

**Golden query list:** 50–100 searches with the expected file and page written down in advance, half written by you. It covers:

- With and without accents, `đ`/`d`, upper and lower case
- Phrases and single words
- Numbers, dates (`15/03/2024`, `15-03-2024`), money (`1.500.000`), codes
- Personal and company names; English words inside Vietnamese text
- Words broken across lines or pages; words in tables, headers, footers
- Words that must not match (precision checks)

**Targets** (adjusted after first measurements)

| Measure | Target |
| --- | --- |
| Normal PDF and .docx text | 100% exact |
| OCR CER, good scans | < 2% |
| OCR CER, poor scans | < 5–8% |
| Recall, text files | 100% |
| Recall, scans with fuzzy on | ≥ 95–98% |
| Page number correct | 100% |
| Files silently skipped | 0 |
| Peak memory while indexing | < 1.5 GB |
| Search time | < 0.2 s |

**OCR experiments** (the numbers choose the settings): DPI 200/300/400; `tessdata_fast` vs `tessdata_best`; deskew, contrast and noise clean-up; auto-rotation; PyMuPDF built-in OCR vs Tesseract called directly. Output: a table of CER and seconds per page per setting.

**Kinds of tests**

- Unit: normalizer (NFC/NFD, `đ`, accents, VNI/TCVN3), query parsing
- Extractor: one per file type, against known text
- OCR benchmark: CER on sets A and B, saved as a report
- Search: golden list run automatically for recall, precision and page accuracy
- Update: add, change, delete, rename and move files
- Robustness: set C; every failure logged
- Performance: peak memory and speed on a large generated folder
- Regression: whole suite after every change

The tool ships a `docsearch accuracy-report` command so the checks can be rerun on the real computer.

## Milestones

Eight milestones, test harness first; each one is done only when its gate passes.

1. **M0 – Test harness**
   - Test document generator (set A), golden-query file format, metrics (CER, recall, precision, page accuracy), report output.
   - Gate: harness runs end to end on generated files and produces a report.
2. **M1 – Setup and survey**
   - Project structure, config file (folders, include/exclude, workers, OCR mode).
   - `survey` command: counts files by type, pages, scanned vs text pages, and estimates OCR time.
   - Gate: survey runs on your real folder; results set OCR priorities.
3. **M2 – Core search (normal PDFs)**
   - Streaming walker, change detection, per-page PDF text, Vietnamese normalizer, SQLite FTS5, `index` and `search` commands with filters.
   - Gate: 100% text accuracy and 100% recall on text PDFs in the golden list; normalizer unit tests pass.
4. **M3 – OCR pipeline**
   - Scanned-page detection, background workers, resumable job queue, pause/resume, hybrid output modes, timeouts, `status` command.
   - OCR experiments decide DPI, model and clean-up.
   - Gate: CER and scan recall targets met on sets A and B; zero silent skips on set C; peak memory < 1.5 GB.
5. **M4 – Word files**
   - `.docx` plugin; `.doc` via Word COM, LibreOffice as fallback; VNI/TCVN3 conversion if the survey shows it is needed.
   - Gate: extractor tests pass on real .docx and .doc samples.
6. **M5 – Desktop app**
   - Search window, preview, open at page, indexing panel with progress and failures, settings, searchable copy on demand.
   - Gate: same results as the CLI on the golden list; window stays responsive during OCR; 3 finance staff finish the 5 test tasks without help.
7. **M6 – Polish and packaging**
   - Automatic updates (start-up check, folder watcher, nightly scheduled task), fuzzy toggle, `accuracy-report` command, PyInstaller installer with bundled Tesseract language data.
   - Gate: clean install and full test run on a fresh Windows 8 GB machine with the network disconnected; firewall log shows zero outbound connections.
8. **M7 – Later**
   - `.xlsx` plugin (openpyxl read-only), then other formats as needed.

## Risks, findings and open items

**Risks**

| Risk | Mitigation |
| --- | --- |
| First OCR run is long: about 50,000 scanned pages could take 1–2 days | Two-pass indexing, pause/resume, low priority, survey estimate first |
| PyMuPDF OCR may return less text than Tesseract run directly (reported in a GitHub issue) | Compare both in M3; keep direct Tesseract as fallback |
| OCR never reaches 100% (handwriting, stamps, faded pages) | Fuzzy search, OCR confidence label, low-confidence page report |
| Old .doc files without Microsoft Word installed | LibreOffice fallback, one file at a time |
| VNI/TCVN3 legacy text extracts garbled | Detection and conversion tables in M4 |
| PyMuPDF is AGPL-licensed | Fine for personal and in-house use; selling closed-source needs a commercial licence or another library |

**Research findings (checked)**

- PyMuPDF has Tesseract compiled in; only the `vie` and `eng` language data files need shipping ([PyMuPDF FAQ](https://pymupdf.readthedocs.io/en/latest/faq/)).
- One OCR pass yields both text and a searchable PDF page via `Pixmap.pdfocr_tobytes()` ([PyMuPDF OCR recipes](https://pymupdf.readthedocs.io/en/latest/recipes-ocr.html)).
- SQLite `remove_diacritics 2` matches Vietnamese without accents; `đ` needs custom mapping ([SQLite FTS5 test](https://sqlite.org/src/artifact/a42fe2fe6387c40c)).
- Recoll is an existing free option with Windows OCR, but setup is fiddly and it has no Vietnamese-specific handling ([Recoll OCR docs](https://recoll.org/usermanual/webhelp/docs/RCL.INDEXING.OCR.html)).

**Open decision:** default OCR mode. Proposed: index-only, with searchable copies on demand.

**Needed from you**

- [ ] 20–50 real sample files (less sensitive ones are fine)
- [ ] Correct text for 5–10 scanned pages (correct the OCR draft)
- [ ] 30–50 real searches with the files and pages they should find
