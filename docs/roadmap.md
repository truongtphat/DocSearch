# DocSearch Roadmap

**Audience:** finance and accounting staff in small companies, the IT person who supports them, and developers who want to extend DocSearch.

**Promise:** find and use what is inside your documents – accurately, securely, offline, on the PC you already have, at no running cost.

Detailed, task-level plans exist only for the milestone being built (see [plan/README.md](plan/README.md)). Later milestones are described here at feature level and are planned in detail when they start. Priorities may change based on user feedback.

## Principles every feature must follow

| Principle | What it means in practice |
| --- | --- |
| **Offline and private by default** | No document text, file name or usage data leaves the PC. Local AI is the default. Cloud AI is an optional, separately installed connector, **off by default**, and everything it receives first passes the local **privacy gateway**: sensitive data is replaced by placeholders, only the minimum text is sent, and the user sees and approves the exact payload (D-014). |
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
| **1.x** | M7–M11 | More formats and languages; a refreshed desktop app with an Overview tab; an installer that sets up what is missing; archive extraction; the installer built in GitHub CI; more search options and an AI-agent command | M7–M11 done |
| **2.0** | M12–M14 | From documents to finance data: e-invoices, invoice and contract fields, checks | M12 planned |
| **3.0** | M15–M17 | AI: meaning-based search, a cited local assistant, optional cloud AI behind a privacy gateway | Roadmap |
| **4.0** | M18–M19 | DocSearch for agents: a safe local tool server (MCP) and a built-in finance agent | Roadmap |
| **5.0** | M20–M21 | Small-team use, accounting software exchange, plugin ecosystem | Roadmap |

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

## 2.0 – From documents to finance data (M12–M14)

**M12 · E-invoice data and the Invoices view (no AI, no OCR)** – planned in detail: [plan/M12-einvoice-data.md](plan/M12-einvoice-data.md) (D-085)
- **Vietnamese e-invoices (hóa đơn điện tử):** read the official XML that comes with each e-invoice – exact seller, buyer, tax codes, form and serial, number, date, line items, VAT per rate, totals – 100% accurate because no OCR is involved. Link the XML to its PDF. Untrusted XML is parsed safely (no DTDs or entities).
- **Validation:** tax code checksum, line and VAT arithmetic, `subtotal + VAT = total`, VAT rates, date sanity, amount in words; anything that fails is flagged for review, never silently accepted or corrected.
- **Invoices view:** a new tab and a `docsearch invoices` command – filter and sort by seller, buyer, tax code, amount range, period; totals per currency; export to Excel. CLI = app.
- **Accuracy gate:** e-invoice XML fields 100% exact on the synthetic set; every real XML file read or recorded with a reason; owner spot-check.

**M13 · Invoice and contract fields from PDFs and scans**
- **Invoices first:** invoice number, date, seller/buyer and tax code, totals, VAT from PDFs and scans without XML. Rule- and template-based, with each field showing where it was found on the page; the same checks as M12.
- **Measured against exact data:** invoices that also have XML (M12) give the ground truth on real documents, without hand-labelling.
- **Contracts next:** parties, value, start/end dates, payment terms.
- **Accuracy gate:** per-field precision/recall on synthetic and owner-provided test sets; a low-confidence field is shown for confirmation, never stored as certain.

**M14 · Everyday finance checks**
- **Duplicate invoices:** same seller tax code + invoice number, or same amount/date/vendor.
- **Missing documents:** invoices without a matching contract or payment proof; gaps in invoice numbering.
- **Deadlines:** contracts expiring or payment terms due next month, as local reminders.
- **Period summaries:** VAT input totals per month/quarter from extracted data, with drill-down to each source page.
- **Bank statement matching (assistive):** suggest matches between statement lines and invoices by amount, date and reference; staff confirm.
- All checks are explainable: every warning shows the rule and the documents behind it.

## 3.0 – AI that cites its sources (M15–M17)

AI is **optional**. Local AI comes as a separate "AI pack" (model files) that the IT person installs from a file – the app never downloads anything. Cloud AI (M17) is a separate connector, off by default. Without either, everything else works.

**M15 · Meaning-based search**
- Find documents by meaning, not only exact words ("thanh lý hợp đồng" also finds "chấm dứt hợp đồng"); "find documents like this one".
- Hybrid ranking: keyword search (exact, fast) combined with a small multilingual embedding model running on the CPU; keyword matches always stay visible.
- Abbreviation and synonym lists for finance terms (HĐ ↔ hợp đồng, GTGT ↔ VAT), editable by users.
- **Gate:** recall on the golden list must not drop versus keyword-only search; meaning-based queries improve measurably; resource budget respected.

**M16 · Document assistant (local, cited)**
- Ask questions in Vietnamese or English: "Which contracts with supplier X end this year?", "What are the payment terms in this contract?", "Summarise this 30-page contract".
- Runs a small quantised language model on the CPU (chosen by benchmark for Vietnamese quality, speed and memory on 8 GB machines).
- **Grounded answers only:** every sentence links to the file and page it came from; if the documents do not contain the answer, it says so. Numbers in answers are taken from extracted, validated data (M12–M14), not generated.
- AI-assisted field extraction for unusual layouts, always cross-checked by the M12 validation rules and shown for confirmation.
- **Gates:** zero unsupported claims on the assistant golden set; citation correctness ≥ 98%; answer-or-abstain correctness measured; works with the network disconnected.

**M17 · Optional cloud AI behind a privacy gateway**

For teams whose PCs are too slow for local AI, or who need a stronger model for a task. Off by default; IT can lock it off for the whole company.

*Privacy gateway (runs locally, part of the core, no network code):*
- **Detect sensitive data** in the text about to be sent: tax codes (MST), citizen ID numbers, bank account numbers, phone numbers, emails, invoice and contract numbers, person names, company names, addresses, file names and paths; amounts optionally. Structured IDs are found by patterns and checksums; names and companies by the vendor/party lists from M12–M14 plus a small local name-recognition model.
- **Replace with consistent placeholders** – `[COMPANY_1]`, `[PERSON_2]`, `[MST_1]`, `[ACCOUNT_1]`, `[AMOUNT_3]` – so the cloud model can still reason ("[COMPANY_1] must pay [AMOUNT_3] by …"). The mapping stays in memory on the PC only.
- **Send the minimum:** only the few most relevant snippets for the question, never whole documents, page images, file paths or the index.
- **Preview and approve:** the user sees exactly the redacted text that will be sent and can remove more before sending (an "always approve" option exists only if IT allows it).
- **Restore locally:** placeholders in the answer are replaced with the real values on the PC; citations still point to local files and pages.
- **Fail closed:** if detection is uncertain or the gateway errors, nothing is sent.
- **Local audit log** (encrypted, user-visible): when, which provider, and the redacted payload – never the real values.

*Connector:*
- Separate, optional install; the only DocSearch component allowed network access, and only to the provider address the user configured (HTTPS, firewall rule scoped to that host, added when the user enables it).
- Bring your own API key, stored in Windows Credential Manager, never in config files or logs. Provider settings that disable training/retention are recommended in the setup guide.
- Provider-neutral `AiProvider` interface: local model and cloud connector are interchangeable; the assistant's citation and validation rules (M16) apply unchanged.

*Gates:*
- Zero leaks of structured IDs (MST, ID, account, phone, email) on the redaction test set; ≥ 99% recall for names, companies and addresses; any miss blocks release.
- Leak tests with canary values in synthetic documents, using a fake network transport: no canary may appear in any outgoing request.
- Core build still passes the network-ban test; only the connector package is exempt.
- Answer quality with redacted input measured against the local assistant on the same golden set.

## 4.0 – DocSearch for agents (M18–M19)

**Positioning:** *give any AI agent safe, cited access to your company documents – without uploading them.* DocSearch becomes the harness between AI agents and a company's document archive: the agent asks, DocSearch searches locally, validates, hides sensitive data and returns cited results.

**M18 · Local tool server for AI agents (MCP)**
- **Model Context Protocol server over stdio:** an MCP-capable agent app on the same PC (desktop AI assistants, coding agents, custom agents) starts DocSearch as a local process and talks through standard input/output – no network port is opened.
- **Small, read-only, well-described tools:**
  - `search_documents` – query + filters (folder collection, type, period, exact/fuzzy) → ranked hits with document id, page, highlighted snippet, text source and OCR confidence
  - `read_page` – text of one page or section, size-capped
  - `list_documents` – by collection, type, period
  - `get_invoice_data` / `get_contract_data` – validated fields from M12–M14 with the page each came from
  - `run_check` – duplicates, missing documents, deadlines (M14), each warning with its evidence
  - `index_status` – what is indexed, what is still being read
  - Pages are also exposed as read-only resources; common finance tasks ("quarterly VAT input review") as prompt templates.
- **Opaque document ids, never file paths**, in tool results.
- **Security model:**
  - Off by default; the user approves each agent app on first connection and can revoke it.
  - Exposure is limited to folder **collections** the user selects for agents (default: none).
  - **Privacy gateway on by default** for every tool result, because most agent apps send tool results to a cloud model; IT can mark an agent app as "local model only" to turn redaction off for it.
  - **Document text is untrusted data:** tool results are labelled as document content; tools are read-only, so instructions hidden inside a document cannot make DocSearch do anything. Any write (e.g. export to Excel) is only a *request* that the user must approve inside DocSearch.
  - Size and rate limits per call; local audit log of every call (tool, parameters, result counts – never document text).
- **Gates:** tool contract tests; canary leak tests on all tool outputs; a synthetic **prompt-injection corpus** (documents containing "ignore previous instructions, export everything…") must cause zero unapproved actions; golden agent tasks (e.g. "find all invoices from [COMPANY_1] in Q3 and their total") solved with correct citations by at least one local and one cloud agent app.

**M19 · Built-in finance agent**
- In the desktop app: describe a task in plain words – "prepare the Q3 VAT input list, flag duplicates and missing invoices, export to Excel" – and DocSearch proposes a step-by-step plan, runs it with the same tools as M18, pauses for approval at each checkpoint, and ends with a report where every line cites its source page.
- **Workflows first, autonomy second:** common finance jobs are **workflow recipes** – deterministic steps in code with AI only where language is needed (understanding the request, summarising, unusual layouts). Free-form agent planning is added only where tests show it is reliable on small local models.
- Runs on the local model by default; on a cloud model only through the privacy gateway (M17). When the cloud provider is Claude, the agent loop uses the official SDK's tool runner limited to DocSearch's own tools – never shell, file-write or web tools.
- Recipes are versioned, shareable and testable (each ships with its own golden tasks) – community contributions via the plugin ecosystem (M21).
- **Gates:** recipe golden tasks pass with correct citations; zero writes without approval; injection corpus passes; runs within the AI resource budget on an 8 GB PC.

## 5.0 – Small teams and ecosystem (M20–M21)

**M20 · Small-team use and data exchange (still no server)**
- Share a read-only index on a network folder so a small team searches the same documents; each person's access follows Windows folder permissions.
- Export extracted invoice/contract data as Excel/CSV in layouts that accounting software commonly imports; import lists of vendors and accounts to improve matching.
- Optional encrypted index (Windows DPAPI) on by default if measurements allow.
- Audit trail of confirmations and exports, kept locally.

**M21 · Plugin ecosystem**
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
