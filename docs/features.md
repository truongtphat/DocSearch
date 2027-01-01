# DocSearch – features in detail

The [README](../README.md) gives the short version. This page lists everything DocSearch does today, the command line, privacy and system requirements. Screenshots are taken from fictional sample documents.

## Features

- **Search inside files:** text PDFs, scanned PDFs (OCR), `.docx`, `.doc`, `.xlsx`; other formats on request.
- **Vietnamese-aware:** typing `hop dong` finds `hợp đồng`; results keep the original accents. Old VNI/TCVN3 fonts are converted.
- **Finance-friendly:** `1500000`, `1.500.000` and `1,500,000` find each other; so do `15/03/2024` and `2024-03-15`; invoice numbers and tax codes match with or without spaces.
- **Results you can trust:** file, page, highlighted snippet, and a warning when a scan was hard to read. Opens the file at the matching page.
- **Results grouped by file:** each file appears once, with how many matches it has and on which pages.
- **Word files previewed as they look:** Word files are shown with their original layout and the matches highlighted. The first view of a file takes a few seconds while Word prepares it; after that it is instant. Without Microsoft Word, the text is shown instead.
- **An Overview tab:** shows how many documents and pages are indexed, what is still being read, and which files had problems.
- **E-invoices:** the XML file of each Vietnamese e-invoice is read exactly as written (no OCR): seller, buyer, tax codes, number, date, items, VAT and totals. Each invoice is linked to its PDF when one is found, and eight checks flag the figures that do not agree (tax codes, line and VAT arithmetic, rates, dates, the total in words, currency). DocSearch never corrects a figure. An **Invoices** tab lists them with filters, totals per currency and an Excel export. Digital signatures are recorded but not verified.
- **Contracts:** contracts in PDF files, scans and Word files are read by rules: number, title, signing and end dates, parties with their tax codes, value, currency and payment terms. Every value shows its page and whether it is **sure** or needs a check, with the reason. Payment terms always need a check. You confirm, correct, reject or undo a value; the file itself never changes. A **Contracts** list has filters, sorting, totals per currency and an Excel export. Copies of one contract count once in the totals.
- **Invoices without XML:** invoices read from PDF files and scans are listed in the same Invoices tab, with a **Source** column. A value that is not sure is marked to check and is left out of the totals until someone confirms it. A PDF whose XML invoice is listed is hidden, so nothing counts twice. How often these readings are wrong has not been measured on real documents yet.
- **Stays up to date:** only new or changed files are re-read; moved files are never OCR'd twice.
- **Archives:** on request, `.zip`, `.7z` and `.rar` files are extracted into a new folder next to them so the documents inside can be searched; nothing is overwritten and the archives are not changed.
- **More ways to search:** by default a search finds the exact phrase you type (upper and lower case and accents do not matter). You can also find all words, any word, words that start with your text or text inside a longer word; use quick periods and calendar quarters; browse files by date; sort newest or oldest. All of it sits in a folded Advanced panel in the app.
- **Your own AI agent can search too:** an agent app on this PC (Claude Desktop, Claude Code or another MCP client) can search DocSearch through a read-only tool server. It is off until you accept a warning. Each app needs your approval, and it gets file names, folders, pages and dates by default, but document text only if you allow it for that app. A ready-made command for Claude Code is also included.
- **A readable log, kept on your PC:** **View log** in the Overview tab's History section opens the Log window, which shows what DocSearch did each day, with filters, a view of each entry and its traceback lines. **Save for support** zips the last days' logs so you can send them by hand. The log holds file and folder names, never document text.
- **Plain, calm layout:** Settings is one tab with five parts (General, Folders and schedule, Scans, Connected AI apps, For IT staff). Matches are highlighted in two colours: exact matches in amber, matches found without accents in blue. A folder list narrows the search and can be folded away. The first run takes three steps. The keyboard moves from the search box to the results and the preview. Removing a folder removes its documents from the results; the files themselves are not touched.
- **Light:** designed for a PC with 8 GB of RAM (target < 1.5 GB while indexing).
- **Two interfaces:** a simple desktop app (Vietnamese by default, English switch; tabs for Search, Invoices, Overview and Settings; light or dark colours) and a command line for IT. Both give the same results.
- **Extensible:** file types and languages are plugins.

### Screenshots

Search results grouped by file, with the matching page beside them:

![Search tab with a PDF preview](img/gui/readme-search.png)

A Word result, shown in its original layout with the matches highlighted:

![Search tab with a Word file preview](img/gui/readme-word-preview.png)

The Overview tab:

![Overview tab](img/gui/readme-overview.png)

The Contracts list, with one contract open and its page beside it:

![Contracts list with a contract open](img/gui/guide-contracts-en.png)

More pictures, step by step, are in the user guide ([English](user-guide.md) · [tiếng Việt](user-guide.vi.md)).

## Command line

```text
> docsearch search "payment terms"
Found 2 files (3 pages) in 0.04 s  (searched 5,000 files, 61,200 pages)
 1. Contracts\Supplier A\contract-2024.pdf   2 matches · pages 25, 27
    page 25  ...payment terms are 30 days after the [invoice] date...
    page 27  ...late [payment] terms apply from the second reminder...
 2. Reports\2023\annual-review.docx   1 match · page 4
    page 4  ...the [payment] terms table is attached...

Showing 1–2 of 2 files.  Open: docsearch open 1

> docsearch extract-archives --dry-run   # lists the archives it would extract; writes nothing
```

Each file is listed once. `--no-group` prints one entry per page instead. The terminal shows the matching words in bold; the brackets above stand for that.

- **Match types and sorting:** `--match all|any|prefix|contains` (the default is the exact phrase), `--sort newest|oldest`, `--limit N`, and `--no-snippets` for output without document text.
- **Dates:** months, quarters or periods such as `date:last-quarter`. A search with only a filter lists files, newest first: `docsearch search --type pdf "date:this-month"`.
- **For scripts and AI agents:** `--json` prints the results as data, with the layout described in [cli-json.md](cli-json.md). The exit code is 0 when something is found, 5 when nothing is found and 2 for a bad query or option.
- **E-invoices:** `docsearch-cli invoices list` lists the invoices that match the filters (for example `--period this-quarter --flagged`), with totals per currency; `docsearch-cli invoices show ID` shows one invoice with its lines, rates, flags and PDF; `docsearch-cli invoices export FILE.xlsx` writes the Excel file with the Invoices, Lines and Flags sheets. Exit code 5 means no invoice matched. The list also holds invoices read from PDFs and scans: `--source xml|pdf|scan` chooses the kinds, `--needs-checking` keeps the PDF and scan invoices with a value to check, a value that still needs checking is marked `?` and is not added to the totals, and `docsearch-cli invoices show r1` shows an invoice read from a PDF or scan (`r1` is that invoice; `12` is the XML invoice 12). The `--json` schema is in [cli-json.md](cli-json.md#invoices).
- **Contracts:** `docsearch-cli contracts list` lists the contracts that match the filters (`--needs-checking` for those with a value or date to check), with totals per currency; `docsearch-cli contracts show ID` shows one contract with every field, its page and its state; `docsearch-cli contracts export FILE.xlsx` writes the Contracts and Fields sheets.
- **Answers to read values:** `docsearch-cli fields confirm|correct|reject|undo REF FIELD` answers one value, as the buttons of the app do. `REF` is a contract ID, `r1` for an invoice read from a PDF or scan, or the path of the file; the command names the document it changed. An XML invoice cannot be answered.
- **Retry failed files:** `docsearch retry PATH` re-queues one failed file and `docsearch retry --all` every failed file, as the Retry buttons in the Overview tab's Needs attention list do. Both print how many were queued (`--json`: `{"queued": N}`).
- **Logs:** `docsearch-cli logs` prints the newest entries of a day's log, with `--day`, `--level`, `--lines`, `--contains`, `--follow`, `--folder` and `--json`. Exit code 5 means no entry matched. The same reader as the Log window; see the [user guide](user-guide.md).
- **AI agent access (MCP):** the `docsearch-cli mcp` commands turn agent access on after a warning, list and approve the agent apps that connect, and print the setup for Claude Desktop, Claude Code and other MCP clients: `docsearch-cli mcp enable`, `docsearch-cli mcp clients`, `docsearch-cli mcp approve "<name>"`, `docsearch-cli mcp config`. The server is read-only, runs only when an agent app starts it, and opens no network port. See [connect an AI agent app](../integrations/agents/mcp/README.md) and [agent tools](agent-tools.md). A ready-made command in `integrations/agents/` remains as an alternative.

## Privacy: 100% offline

DocSearch never connects to the internet: no telemetry, no cloud OCR, no update checks. The index stays in your Windows profile. E-invoice files, contracts and invoices read from PDFs and scans are read only on this PC, and they are never changed. Answers to read values are stored in DocSearch, not in the files. A tax code is checked by its formula only; DocSearch does not look it up online. The build fails if any code imports networking modules, and the installer adds a firewall rule blocking outbound connections.

**AI agents:** an AI agent app you connect can send what DocSearch gives it to its AI provider if it uses a cloud AI model. File names, folders, pages and dates go to that provider, and document text too if you allow it. DocSearch cannot see or control what the provider receives, so agent access is off until you accept a warning, and each agent app needs your approval.

A future optional cloud AI connector will be off by default and send only redacted, user-approved text – see the [roadmap](roadmap.md).

## Requirements and installation

- Windows 10 or 11, 64-bit, 8 GB RAM.
- Optional: Microsoft Word or LibreOffice (for old `.doc` files); SumatraPDF (offered by the installer, from its own copy and without going online, only when the PC has no PDF program – otherwise DocSearch opens PDFs at the right page in your own PDF program, such as Chrome or Edge).

A packaged build (no Python needed) and an installer exist. The installer is built on GitHub and, once the maintainer has checked a build, published on the [Releases](https://github.com/truongtphat/DocSearch/releases) page as `DocSearch-Setup.exe` with its SHA-256 in `installer.sha256.txt`. It has been tried on a Windows account but not yet by real staff.

The app shows its version, author and a link to the project page at the bottom of the window; the version goes up with every finished feature or fix.

## Built with

Python 3.12, PyMuPDF with Tesseract OCR, SQLite FTS5, Typer, PySide6, PyInstaller.
