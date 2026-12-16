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
- **Stays up to date:** only new or changed files are re-read; moved files are never OCR'd twice.
- **Archives:** on request, `.zip`, `.7z` and `.rar` files are extracted into a new folder next to them so the documents inside can be searched; nothing is overwritten and the archives are not changed.
- **More ways to search:** by default a search finds the exact phrase you type (upper and lower case and accents do not matter). You can also find all words, any word, words that start with your text or text inside a longer word; use quick periods and calendar quarters; browse files by date; sort newest or oldest. All of it sits in a folded Advanced panel in the app.
- **Your own AI agent can search too:** a ready-made command (for example for Claude Code) lets an AI agent search DocSearch read-only. By default the agent sees only file names, folders, pages and dates, never the text of your documents.
- **Light:** designed for a PC with 8 GB of RAM (target < 1.5 GB while indexing).
- **Two interfaces:** a simple desktop app (Vietnamese by default, English switch; tabs for Overview, Search and Activity) and a command line for IT. Both give the same results.
- **Extensible:** file types and languages are plugins.

### Screenshots

A Word result, shown in its original layout with the matches highlighted:

![Search tab with a Word file preview](img/gui/readme-word-preview.png)

The Overview tab:

![Overview tab](img/gui/readme-overview.png)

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
- **AI agent access:** a ready-made command in `integrations/agents/` lets your own AI agent search read-only. The `docsearch mcp` commands (in development) turn agent access on after a warning, approve each agent app and print the setup for Claude Desktop, Claude Code and other MCP clients: `docsearch mcp enable`, `docsearch mcp clients`, `docsearch mcp approve "<name>"`, `docsearch mcp config`.

## Privacy: 100% offline

DocSearch never connects to the internet: no telemetry, no cloud OCR, no update checks. The index stays in your Windows profile. The build fails if any code imports networking modules, and the installer adds a firewall rule blocking outbound connections.

**AI agents:** if you connect your own AI agent app to DocSearch and that agent uses a cloud AI model, the agent sends what DocSearch gives it to its AI provider. That is why agent access is off by default, warns you before it can be turned on, needs your approval for each agent app, and gives file names, pages and dates but no document text unless you allow it.

A future optional cloud AI connector will be off by default and send only redacted, user-approved text – see the [roadmap](roadmap.md).

## Requirements and installation

- Windows 10 or 11, 64-bit, 8 GB RAM.
- Optional: Microsoft Word or LibreOffice (for old `.doc` files); SumatraPDF (offered by the installer, from its own copy and without going online, only when the PC has no PDF program – otherwise DocSearch opens PDFs at the right page in your own PDF program, such as Chrome or Edge).

A packaged build (no Python needed) and an installer exist. The installer is built on GitHub and, once the maintainer has checked a build, published on the [Releases](https://github.com/truongtphat/DocSearch/releases) page as `DocSearch-Setup.exe` with its SHA-256 in `installer.sha256.txt`. It has been tried on a Windows account but not yet by real staff.

The app shows its version, author and a link to the project page at the bottom of the window; the version goes up with every finished feature or fix.

## Built with

Python 3.12, PyMuPDF with Tesseract OCR, SQLite FTS5, Typer, PySide6, PyInstaller.
