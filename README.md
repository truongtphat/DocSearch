# DocSearch

**Find any word inside thousands of PDFs and Word files – offline, on your own Windows PC.**
Built for Vietnamese and English office documents, including scanned papers.

> **Status: in development – desktop app and command line work; packaged build and installer exist; the installer has been compiled and tried on a Windows account, not yet by real staff.** The foundation and accuracy test harness (M0), the `docsearch survey` command (M1), searching text PDFs from the command line (`docsearch index`, `search`, `open`, M2), OCR for scanned PDFs with `status`, `pause` and `resume` (M3) and Word files (`.docx`, and `.doc` through Word or LibreOffice, with old VNI/TCVN3 fonts converted, M4) are done. The desktop app (M5) is built and tested: search with filters when you press Enter, a page preview with highlighted matches, open/copy/print/export to Excel, saved searches, a status bar and activity window that always show what the background work is doing, a first-run wizard, settings, and a tray icon with the Ctrl+Alt+F hotkey (Vietnamese by default, English switch). It has not yet been tried by real finance staff. M6 added automatic checks (when the app starts, while it runs, and nightly), an optional pause when the PC is busy or on battery, a spelling-tolerance checkbox, the `accuracy-report` command, a private data folder and a one-folder Windows build with an installer script; the installer still needs its first test on a clean PC. M8 refreshed the desktop app: tabs for Overview, Search and Activity, results grouped by file, Word files previewed as they really look, and a user guide in Vietnamese and English behind the ? button. M9 finished the installer (compiled and tried on a Windows account; it offers SumatraPDF only when the PC has no PDF program, and PDF results open at their page in your own PDF program such as Chrome or Edge) and added extracting .zip, .7z and .rar files next to them, from the command line or the Overview tab. M10 builds the installer automatically on GitHub. M11 added more ways to search – any word, exact phrase, starts with, contains, quick periods and quarters, browsing and sorting by date – in a folded Advanced panel, a stable `--json` output, and a ready-made command so your own AI agent can search DocSearch read-only. The app shows its version, author and a link to this page at the bottom of the window; the version goes up with every finished feature or fix. See [Roadmap](#roadmap).

## Why

Finance and admin teams keep years of contracts, invoices and reports in deeply nested folders. Windows search does not read scanned PDFs and does not understand Vietnamese without accents. DocSearch indexes each file once, then answers searches in a fraction of a second.

## Planned features

- **Search inside files:** text PDFs, scanned PDFs (OCR), `.docx`, `.doc`, `.xlsx`; other formats on request.
- **Vietnamese-aware:** typing `hop dong` finds `hợp đồng`; results keep the original accents. Old VNI/TCVN3 fonts are converted.
- **Finance-friendly:** `1500000`, `1.500.000` and `1,500,000` find each other; so do `15/03/2024` and `2024-03-15`; invoice numbers and tax codes match with or without spaces.
- **Results you can trust:** file, page, highlighted snippet, and a warning when a scan was hard to read. Opens the file at the matching page.
- **Results grouped by file:** each file appears once, with how many matches it has and on which pages.
- **Word files previewed as they look:** Word files are shown with their original layout and the matches highlighted. The first view of a file takes a few seconds while Word prepares it; after that it is instant. Without Microsoft Word, the text is shown instead.
- **An Overview tab:** shows how many documents and pages are indexed, what is still being read, and which files had problems.
- **Stays up to date:** only new or changed files are re-read; moved files are never OCR'd twice.
- **Archives:** on request, `.zip`, `.7z` and `.rar` files are extracted into a new folder next to them so the documents inside can be searched; nothing is overwritten and the archives are not changed.
- **More ways to search:** find all words, any word, an exact phrase, words that start with your text or text inside a longer word; quick periods and calendar quarters; browse files by date; sort newest or oldest. All of it sits in a folded Advanced panel in the app.
- **Your own AI agent can search too:** a ready-made command (for example for Claude Code) lets an AI agent search DocSearch read-only. By default the agent sees only file names, folders, pages and dates, never the text of your documents.
- **Light:** designed for a PC with 8 GB of RAM (target < 1.5 GB while indexing).
- **Two interfaces:** a simple desktop app (Vietnamese by default, English switch; tabs for Overview, Search and Activity) and a command line for IT.
- **Extensible:** file types and languages are plugins.

## Privacy: 100% offline

DocSearch never connects to the internet: no telemetry, no cloud OCR, no update checks. The index stays in your Windows profile. (A future optional cloud AI connector will be off by default and send only redacted, user-approved text – see the roadmap.) **AI agents (planned, M12):** if you connect your own AI agent app to DocSearch and that agent uses a cloud AI model, the agent sends what DocSearch gives it to its AI provider. That is why agent access is off by default, warns you before it can be turned on, needs your approval for each agent app, and gives file names, pages and dates but no document text unless you allow it. The build fails if any code imports networking modules, and the installer adds a firewall rule blocking outbound connections.

## Command line example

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

More ways to search: the app has an **Advanced** panel with the match types, quick periods, browsing and sorting by date. A search finds the exact phrase you type by default: the words together, in order. On the command line: `--match all|any|prefix|contains`, `--sort newest|oldest`, `--limit N`, and `--no-snippets` for output without document text. Dates can be months, quarters or periods such as `date:last-quarter`. A search with only a filter lists files, newest first: `docsearch search --type pdf "date:this-month"`. For scripts and AI agents, `--json` prints the results as data, with the layout described in [docs/cli-json.md](docs/cli-json.md); the exit code is 0 when something is found, 5 when nothing is found and 2 for a bad query or option. A ready-made command in `integrations/agents/` lets your own AI agent search read-only. The `docsearch mcp` commands (in development) turn agent access on after a warning, approve each agent app and print the setup for Claude Desktop, Claude Code and other MCP clients: `docsearch mcp enable`, `docsearch mcp clients`, `docsearch mcp approve "<name>"`, `docsearch mcp config`.

## User guide

A plain-language guide for everyday use, with screenshots from sample data:

- [Hướng dẫn sử dụng (tiếng Việt)](docs/user-guide.vi.md)
- [User guide (English)](docs/user-guide.md)

In the app, the **?** button in the top bar opens the guide in the language you are using.

## Requirements (planned)

- Windows 10 or 11, 64-bit, 8 GB RAM
- Optional: Microsoft Word or LibreOffice (for old `.doc` files), SumatraPDF (offered by the installer, from its own copy and without going online, only when the PC has no PDF program; otherwise DocSearch uses your own PDF program)

A packaged build (no Python needed) and an installer exist. The installer is built on GitHub and, once the maintainer has checked a build, published on the [Releases](../../releases) page as `DocSearch-Setup.exe` with its SHA-256 in `installer.sha256.txt`. It has been tried on a Windows account but not yet by real staff.

## Roadmap

| Milestone | What | Status |
| --- | --- | --- |
| M0 | Project foundation and accuracy test harness | Done |
| M1 | Configuration and folder survey | Done (2026-12-03) |
| M2 | Search for text PDFs | Done (2026-12-04) |
| M3 | OCR for scanned PDFs | Done (2026-12-04) |
| M4 | Word files | Done (2026-12-04) |
| M5 | Desktop app | Done (2026-12-05), usability session pending |
| M6 | Polish and Windows installer | Done (2026-12-05), clean-machine test pending |
| M7 | More formats and languages | Done (2026-12-05); further languages on request |
| M8 | Refreshed desktop app with an Overview tab; results grouped by file; Word files previewed in their original layout; a user guide | Done (2026-12-07) |
| M9 | Installer that offers to set up what is missing (SumatraPDF, only when the PC has no PDF program), offline; extract .zip, .7z and .rar files so their documents can be searched | Done |
| M10 | The installer built automatically on GitHub from pinned, hash-checked inputs | Done |
| M11 | More ways to search (any word, exact phrase, starts with, contains; quarters and other quick periods; browse and sort by date) in a folded Advanced panel; a ready-made command so your own AI agent can search DocSearch read-only | Done |
| M12 | A local MCP tool server so your own AI agent apps (Claude Desktop, Claude Code, …) can search DocSearch read-only: off until you accept a clear warning about cloud AI, each agent app approved by you, no document text unless you allow it | Not started |
| M13 | Exact data from Vietnamese e-invoices (the official XML): seller, buyer, tax codes, items, VAT and totals, checked by rules and linked to the PDF; a new Invoices tab and command with filters, totals and Excel export | Not started |

**Beyond 1.0** – all offline, on an ordinary 8 GB PC, with no running cost:
- **2.0 Finance data:** read Vietnamese e-invoice XML exactly (M13, after the agent tool server in M12); then extract invoice and contract fields from PDFs and scans with validation (tax code checksum, VAT arithmetic); duplicate-invoice, missing-document and deadline checks.
- **3.0 AI (optional):** search by meaning, plus a document assistant that answers in Vietnamese or English and cites the file and page for every statement – or says "not found". Runs locally by default; an optional cloud AI connector (off by default) only ever receives text after a local privacy gateway replaces tax codes, account numbers, names, companies and other sensitive data with placeholders – and you approve exactly what is sent.
- **4.0 DocSearch for agents:** give any AI agent safe, cited access to your documents without uploading them – a local MCP tool server (first version in M12: read-only tools, a cloud warning, your approval for each agent app; later with sensitive data hidden by the privacy gateway) and a built-in finance agent that runs tasks like "prepare the Q3 VAT input list" step by step, with sources for every line.
- **5.0 Teams and plugins:** a shared read-only index for small teams, Excel/CSV export for accounting software, and a secure plugin ecosystem.

Full roadmap: [docs/roadmap.md](docs/roadmap.md) · Build plan: [docs/plan/README.md](docs/plan/README.md).

## For developers

- Architecture: [docs/architecture.md](docs/architecture.md)
- Setup and commands: [docs/dev-guide.md](docs/dev-guide.md)
- Installer build: GitHub Actions builds the installer from pinned, hash-checked inputs and prepares a draft release that the maintainer publishes ([docs/dev-guide.md](docs/dev-guide.md#build-inputs-and-ci-m10)).
- Decisions and their reasons: [docs/decisions.md](docs/decisions.md)
- What changed: [docs/changelog.md](docs/changelog.md)
- Rules for contributors and coding agents: [CLAUDE.md](CLAUDE.md)

Tech: Python 3.12, PyMuPDF with Tesseract OCR, SQLite FTS5, Typer, PySide6, PyInstaller.

## Contributing

Issues and pull requests are welcome. Please:
- run `scripts/check.ps1` before opening a pull request;
- never commit real documents or personal data – use the synthetic test generators (see [CLAUDE.md](CLAUDE.md), "Public repository").

## Licence

Source code: MIT – see [LICENSE](LICENSE).
DocSearch depends on PyMuPDF (AGPL-3.0); distributed builds that include it follow the AGPL-3.0 terms. Third-party notices will ship with the installer.
