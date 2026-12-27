# DocSearch Roadmap

**Audience:** finance and accounting staff in small companies, the IT person who supports them, and developers who want to extend DocSearch.

**Promise:** find and use what is inside your documents – accurately, securely, offline, on the PC you already have, at no running cost.

Detailed, task-level plans exist only for the milestone being built (see [plan/README.md](plan/README.md)). Later milestones are described here at feature level and are planned in detail when they start. Priorities may change based on user feedback.

## Principles every feature must follow

| Principle | What it means in practice |
| --- | --- |
| **Offline and private by default** | No document text, file name or usage data leaves the PC. Local AI is the default. Cloud AI is an optional, separately installed connector, **off by default**, and everything it receives first passes the local **privacy gateway**: sensitive data is replaced by placeholders, only the minimum text is sent, and the user sees and approves the exact payload (D-014). An AI agent app the user connects to DocSearch (M12) is warned about first, approved one by one, and gets file details but no document text unless the user allows it (D-086). |
| **Accuracy you can check** | Every result points to its file and page. Every feature ships with a test set, targets and an accuracy report. AI must cite its sources, show its confidence, and say "not found" instead of guessing. Numbers are validated by rules (tax code checksum, VAT arithmetic, totals). |
| **Human in control** | Tools suggest; people confirm. Nothing changes original files. Every automatic action can be undone or reviewed. |
| **Low cost, low resources** | Free and open source. Runs on Windows with 8 GB RAM and no GPU. Budgets: indexing < 1.5 GB RAM; optional AI features < 3 GB extra and only while in use. No subscriptions, no servers. |
| **Simple for non-IT staff** | One search box, Vietnamese by default, plain-language messages. Advanced features stay hidden until switched on. |
| **Built to be extended** | File types, languages, field extractors, checks, exporters, AI models, agent tools and workflow recipes are plugins with stable interfaces, test harnesses and documentation. |
| **A safe harness for AI agents** | Agents get narrow, read-only, cited tools – never raw files, paths or the index. Document text is treated as untrusted data; every write needs human approval inside DocSearch. |

## Overview

| Version | Milestones | Theme | Status |
| --- | --- | --- | --- |
| **1.0** | M0–M6 | Accurate offline search for PDF and Word, desktop app, installer | In planning |
| **1.x** | M7–M12 | More formats and languages; a refreshed desktop app with an Overview tab; an installer that sets up what is missing; archive extraction; the installer built in GitHub CI; more search options and an AI-agent command; a local MCP tool server for AI agents with a cloud warning | M7–M12 done |
| **2.0** | M13–M16, M23 | From documents to finance data: e-invoices, invoice and contract fields, checks – in a calmer, office-first app | M14 done; M13 built, waiting for its check on real invoices |
| **3.0** | M17–M19 | AI: meaning-based search, a cited local assistant, optional cloud AI behind a privacy gateway | Roadmap |
| **4.0** | M20 | DocSearch for agents: a built-in finance agent on the M12 tool server, with the privacy gateway | Roadmap |
| **5.0** | M21–M22 | Small-team use, accounting software exchange, plugin ecosystem | Roadmap |

## Milestone status

Where each milestone stands. This table must match the build plan ([plan/README.md](plan/README.md)); the push check compares them.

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
| M12 | A local MCP tool server so your own AI agent apps (Claude Desktop, Claude Code, …) can search DocSearch read-only: off until you accept a clear warning about cloud AI, each agent app approved by you, no document text unless you allow it | Done |
| M13 | Exact data from Vietnamese e-invoices (the official XML): seller, buyer, tax codes, items, VAT and totals, checked by rules and linked to the PDF; a new Invoices tab and command with filters, totals and Excel export | In progress |
| M14 | A calmer, office-first app: four tabs (Search, Invoices, Overview, Settings), one language at a time, light and dark themes, a line that shows what DocSearch searched for, page buttons in each result, a clearer AI-apps section and a three-step first run | Done (2026-12-23) |
| M15 | Contract details (parties, value, dates, payment terms) and invoice details from PDFs, scans and Word files, each with its place on the page and how sure DocSearch is | In progress |
| M23 | Lower memory use, mainly while reading scans, and a background indexer that rests when nothing changes; planned to follow M15 | Not started |

## 1.0 – Accurate offline search (M0–M6)

Search inside 5,000+ PDFs (including scans) and Word files, Vietnamese with or without accents, amounts and dates in any format, results with page and highlight, background updates, desktop app and installer. Detailed in [plan/](plan/).

## 1.x – More formats and languages (M7)

- Excel (`.xlsx`), then other formats on demand (`.xls`, `.txt`, `.rtf`, images such as phone photos of receipts).
- New document and interface languages as language packs (architecture §8).

## 1.x – UI refresh (M8)

- A calmer desktop app in a dashboard style: top bar with tabs (Overview, Search, Activity), white cards on a light grey page, soft colours (D-064, D-065).
- **Overview tab:** number tiles (files indexed, pages, pages waiting for OCR, problems) and charts (files by type, files by state, problems by reason), with the same numbers as `docsearch status`.
- Search keeps every feature; results show a file-type badge, the file name, folder and page, and the highlighted snippet.

## 1.x – Installer prerequisites and archive extraction (M9)

- The setup program carries SumatraPDF and, when the PC has no PDF program at all (D-074), asks the user to approve installing it, so PDFs open at the matching page. Nothing is downloaded; SumatraPDF's update check is turned off (D-072).
- The setup stops with a clear message on Windows older than 10.
- **Archives:** on request, DocSearch finds the .zip, .7z and .rar files in your folders and extracts each into a new folder next to it, so the documents inside become searchable. Nothing existing is overwritten and the archive itself is not changed; 7z and RAR use the 7-Zip copy that comes with the app (D-073).

## 1.x – Installer build in GitHub CI (M10)

- GitHub builds and compiles the installer on every milestone tag and on request, from build inputs downloaded from their official sources and checked by SHA-256 (D-075). The installer is kept with the build for 90 days and also prepared as a draft release, which the owner publishes after checking it (D-076).

## 1.x – Search options and agent command (M11)

- **Match types** next to today's default (all words): any word, exact phrase, starts with, contains (a number inside a longer code) – all on the existing index (D-080).
- **Dates:** quick periods including months and quarters, browse the files of a period with an empty search box, sort by newest or oldest.
- In the app every option sits in a folded **Advanced** panel, so the screen stays simple.
- **AI agents:** the command line gets the same options, a stable JSON output and a ready-made slash command, so a user's own AI agent can search DocSearch read-only. By default the agent gets file names, pages and dates but no document text (D-081).

## 1.x – Tool server for AI agents (M12)

**M12 · MCP tool server, with a cloud warning** – planned in detail: [plan/M12-mcp-agents.md](plan/M12-mcp-agents.md) (D-086)
- **Model Context Protocol over stdio:** an MCP-capable agent app on the same PC (Claude Desktop, Claude Code, other agents) starts `docsearch mcp serve` and talks through standard input/output – no network port is opened, and DocSearch itself still sends nothing anywhere.
- **Read-only tools:** `search_documents` (every search option, browse and sort, same results as the command line), `read_page` and `index_status`. Later milestones add their own tools (invoices in M13, checks in M16).
- **A clear warning first:** an agent that uses a cloud AI model sends what DocSearch gives it to its AI provider. MCP is off until the user turns it on and ticks "I understand" under that warning; each new agent app waits for the user's approval and can be revoked.
- **No document text by default:** agents get file names, folders, pages and dates. Snippets and page text only for an agent app the user allows, after a second warning. Full paths are never sent. Document text is labelled as untrusted data, so instructions hidden in a document cannot make DocSearch do anything.
- **Gate:** protocol tests, consent tests, canary leak tests (no hidden marker reaches an agent without text access), a prompt-injection corpus that causes no write, CLI = MCP parity, and a real agent app connected on the owner's PC.

## 2.0 – From documents to finance data (M13–M16, M23)

**M13 · E-invoice data and the Invoices view (no AI, no OCR)** – planned in detail: [plan/M13-einvoice-data.md](plan/M13-einvoice-data.md) (D-085, D-086)
- **Vietnamese e-invoices (hóa đơn điện tử):** read the official XML that comes with each e-invoice – exact seller, buyer, tax codes, form and serial, number, date, line items, VAT per rate, totals – 100% accurate because no OCR is involved. Link the XML to its PDF. Untrusted XML is parsed safely (no DTDs or entities).
- **Validation:** tax code checksum, line and VAT arithmetic, `subtotal + VAT = total`, VAT rates, date sanity, amount in words; anything that fails is flagged for review, never silently accepted or corrected.
- **Invoices view:** a new tab and a `docsearch invoices` command – filter and sort by seller, buyer, tax code, amount range, period; totals per currency; export to Excel. CLI = app.
- **For agents:** a `get_invoices` tool on the M12 tool server; amounts, parties and tax codes only for agents allowed to see document text.
- **Accuracy gate:** e-invoice XML fields 100% exact on the synthetic set; every real XML file read or recorded with a reason; owner spot-check.

**M14 · Office-first UI refresh** – planned in detail: [plan/M14-office-ui.md](plan/M14-office-ui.md) (D-103)
- **Plain words, calm look:** one language at a time (`VI | EN`), bundled Be Vietnam Pro and Inter fonts, light and dark themes, no clipped Vietnamese accents.
- **Search you can trust:** a line that says what DocSearch actually looked for (with and without accents, amount and date forms); exact matches in amber, normalized ones in blue – the same in the app and the command line.
- **Faster to use:** page buttons with match counts in each result, a folder pane, a preview toolbar (open at page, open folder, copy text) and a full keyboard loop from `Ctrl+Alt+F`.
- **One place for status:** an Overview with folders, scanned-PDF progress, problems, history and the log; a slim status line on every tab.
- **Every feature kept:** rarely used options are folded away, not removed.

**M15 · Contract and invoice fields from PDFs, scans and Word files** – planned in detail: [plan/M15-document-fields.md](plan/M15-document-fields.md) (D-114)
- **Contracts first:** number, parties and tax codes, value, signing, start and end dates, payment terms.
- **Then invoices without XML:** number, date, seller and buyer, tax codes, totals and VAT. Rule-based, with the same checks as M13. An invoice that has XML keeps its exact data and is never counted twice.
- **Says how sure it is:** each field shows where it was found on the page; an uncertain one is shown for a person to confirm, never counted as certain.
- **Accuracy gate:** precision and recall per field on test layouts not used while writing the rules, and on hand-checked real contracts.

**M23 · Lower memory use and a quieter indexer** – planned in detail: [plan/M23-lower-memory.md](plan/M23-lower-memory.md) (D-125); follows M15
- **Lighter while reading scans:** less memory for each page, with the same reading accuracy, also on pages with coloured stamps; searchable copies keep their colours.
- **Lighter at rest:** every DocSearch process reserves far less memory, and the indexer rests longer while folder watching works. New files are still noticed at once.

**M16 · Everyday finance checks**
- **Duplicate invoices:** same seller tax code + invoice number, or same amount/date/vendor.
- **Missing documents:** invoices without a matching contract or payment proof; gaps in invoice numbering.
- **Deadlines:** contracts expiring or payment terms due next month, as local reminders.
- **Period summaries:** VAT input totals per month/quarter from extracted data, with drill-down to each source page.
- **Bank statement matching (assistive):** suggest matches between statement lines and invoices by amount, date and reference; staff confirm.
- All checks are explainable: every warning shows the rule and the documents behind it.

## 3.0 – AI that cites its sources (M17–M19)

AI is **optional**. Local AI comes as a separate "AI pack" (model files) that the IT person installs from a file – the app never downloads anything. Cloud AI (M19) is a separate connector, off by default. Without either, everything else works.

**M17 · Meaning-based search**
- Find documents by meaning, not only exact words ("thanh lý hợp đồng" also finds "chấm dứt hợp đồng"); "find documents like this one".
- Hybrid ranking: keyword search (exact, fast) combined with a small multilingual embedding model running on the CPU; keyword matches always stay visible.
- Abbreviation and synonym lists for finance terms (HĐ ↔ hợp đồng, GTGT ↔ VAT), editable by users.
- **Gate:** recall on the golden list must not drop versus keyword-only search; meaning-based queries improve measurably; resource budget respected.

**M18 · Document assistant (local, cited)**
- Ask questions in Vietnamese or English: "Which contracts with supplier X end this year?", "What are the payment terms in this contract?", "Summarise this 30-page contract".
- Runs a small quantised language model on the CPU (chosen by benchmark for Vietnamese quality, speed and memory on 8 GB machines).
- **Grounded answers only:** every sentence links to the file and page it came from; if the documents do not contain the answer, it says so. Numbers in answers are taken from extracted, validated data (M13–M16), not generated.
- AI-assisted field extraction for unusual layouts, always cross-checked by the M13 validation rules and shown for confirmation.
- **Gates:** zero unsupported claims on the assistant golden set; citation correctness ≥ 98%; answer-or-abstain correctness measured; works with the network disconnected.

**M19 · Optional cloud AI behind a privacy gateway**

For teams whose PCs are too slow for local AI, or who need a stronger model for a task. Off by default; IT can lock it off for the whole company.

*Privacy gateway (runs locally, part of the core, no network code):*
- **Detect sensitive data** in the text about to be sent: tax codes (MST), citizen ID numbers, bank account numbers, phone numbers, emails, invoice and contract numbers, person names, company names, addresses, file names and paths; amounts optionally. Structured IDs are found by patterns and checksums; names and companies by the vendor/party lists from M13–M16 plus a small local name-recognition model.
- **Replace with consistent placeholders** – `[COMPANY_1]`, `[PERSON_2]`, `[MST_1]`, `[ACCOUNT_1]`, `[AMOUNT_3]` – so the cloud model can still reason ("[COMPANY_1] must pay [AMOUNT_3] by …"). The mapping stays in memory on the PC only.
- **Send the minimum:** only the few most relevant snippets for the question, never whole documents, page images, file paths or the index.
- **Preview and approve:** the user sees exactly the redacted text that will be sent and can remove more before sending (an "always approve" option exists only if IT allows it).
- **Restore locally:** placeholders in the answer are replaced with the real values on the PC; citations still point to local files and pages.
- **Fail closed:** if detection is uncertain or the gateway errors, nothing is sent.
- **Also for agents:** once the gateway exists it becomes the default for every MCP tool result given to an agent app with text access (M12, D-086); IT can mark an agent app as "local model only" to turn redaction off for it.
- **Local audit log** (encrypted, user-visible): when, which provider, and the redacted payload – never the real values.

*Connector:*
- Separate, optional install; the only DocSearch component allowed network access, and only to the provider address the user configured (HTTPS, firewall rule scoped to that host, added when the user enables it).
- Bring your own API key, stored in Windows Credential Manager, never in config files or logs. Provider settings that disable training/retention are recommended in the setup guide.
- Provider-neutral `AiProvider` interface: local model and cloud connector are interchangeable; the assistant's citation and validation rules (M18) apply unchanged.

*Gates:*
- Zero leaks of structured IDs (MST, ID, account, phone, email) on the redaction test set; ≥ 99% recall for names, companies and addresses; any miss blocks release.
- Leak tests with canary values in synthetic documents, using a fake network transport: no canary may appear in any outgoing request.
- Core build still passes the network-ban test; only the connector package is exempt.
- Answer quality with redacted input measured against the local assistant on the same golden set.

## 4.0 – DocSearch for agents (M20)

**Positioning:** *give any AI agent safe, cited access to your company documents – without uploading them.* DocSearch becomes the harness between AI agents and a company's document archive: the agent asks, DocSearch searches locally, validates, hides sensitive data and returns cited results. The tool server comes first (M12, D-086); each later milestone adds the tools for what it builds, and the privacy gateway (M19) becomes the default for agent apps that may see document text.

**M20 · Built-in finance agent**
- In the desktop app: describe a task in plain words – "prepare the Q3 VAT input list, flag duplicates and missing invoices, export to Excel" – and DocSearch proposes a step-by-step plan, runs it with the same tools as the M12 tool server, pauses for approval at each checkpoint, and ends with a report where every line cites its source page.
- **Workflows first, autonomy second:** common finance jobs are **workflow recipes** – deterministic steps in code with AI only where language is needed (understanding the request, summarising, unusual layouts). Free-form agent planning is added only where tests show it is reliable on small local models.
- Runs on the local model by default; on a cloud model only through the privacy gateway (M19). When the cloud provider is Claude, the agent loop uses the official SDK's tool runner limited to DocSearch's own tools – never shell, file-write or web tools.
- Recipes are versioned, shareable and testable (each ships with its own golden tasks) – community contributions via the plugin ecosystem (M22).
- **Gates:** recipe golden tasks pass with correct citations; zero writes without approval; injection corpus passes; runs within the AI resource budget on an 8 GB PC.

## 5.0 – Small teams and ecosystem (M21–M22)

**M21 · Small-team use and data exchange (still no server)**
- Share a read-only index on a network folder so a small team searches the same documents; each person's access follows Windows folder permissions.
- Export extracted invoice/contract data as Excel/CSV in layouts that accounting software commonly imports; import lists of vendors and accounts to improve matching.
- Optional encrypted index (Windows DPAPI) on by default if measurements allow.
- Audit trail of confirmations and exports, kept locally.

**M22 · Plugin ecosystem**
- Stable, versioned plugin interfaces for: file types, language packs, field extractors, finance checks, exporters, AI model adapters, agent tools and workflow recipes.
- Plugin template and documentation; every plugin must ship tests and an accuracy report produced by the same harness the core uses.
- **Plugin security model:** plugins declare what they need (read files, write cache, run converter); network access is never granted to ordinary plugins – only an AI connector may use the network, and only through the privacy gateway; the installer lists installed plugins and their permissions.
- **Redaction for sharing:** the privacy gateway is reusable – e.g. export a redacted copy of search results or extracted data to send to an auditor.
- Contribution path: issue → proposal → plugin repo or core PR; maintainers review security and accuracy reports first.

## Built to be extended with AI coding agents

The repository is designed so a contributor (or their AI coding agent) can add a feature safely:

- [CLAUDE.md](../CLAUDE.md) gives the rules: layers, plugin boundaries, offline and privacy requirements, public-repo hygiene.
- **Skills with harness tools** in `.claude/skills/` package repeatable work – adding a file-type plugin, a CLI command, test data, a language pack – with scripts that check the result.
- **Briefs** turn a feature into step-by-step tasks with verification commands, so smaller, cheaper models can implement them and a stronger model reviews.
- **Accuracy harness** (`docsearch accuracy-report`) and synthetic test generators let anyone prove a change keeps accuracy targets – without real company documents.
- **Automatic guards**: import-layer rules, a network-ban test, and a repo hygiene scan fail the build if a change breaks security or privacy rules.

## How to influence the roadmap

Open an issue describing the task you want to do faster (for example "find all invoices from one supplier for Q3"), what documents you have, and how you check the result today. Real workflows from small finance teams decide priorities.
