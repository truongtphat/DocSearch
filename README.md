# DocSearch

**Find any word inside thousands of PDFs and Word files – offline, on your own Windows PC.**
Built for Vietnamese and English office documents, including scanned papers.
**And your AI agent can search them too:** a built-in, read-only [MCP](https://modelcontextprotocol.io) tool server lets Claude Desktop, Claude Code or any MCP client search your documents – on your terms.

![DocSearch: results grouped by file, with the matching page previewed and highlighted](docs/img/gui/readme-search.png)

![Demo: type "hop dong" without accents, see the contracts found, preview a PDF, a Word file and a scanned page](docs/img/gui/readme-demo.gif)

<sub>Screenshot and demo from fictional sample documents.</sub>

## What

DocSearch is a free desktop app for Windows. It reads your PDF, Word and Excel files once – including scanned PDFs, through OCR – and then finds any word or phrase inside them in a fraction of a second. Each result shows the file, the page and the matching text highlighted, and opens the file at that page.

- Type without accents: `hop dong` finds `hợp đồng`.
- Amounts, dates and tax codes match however they are written: `1500000` = `1.500.000`; `15/03/2024` = `2024-03-15`.
- **Vietnamese e-invoices:** the official XML of each e-invoice is read exactly as written, linked to its PDF, checked for figures that do not add up, and listed in an **Invoices** tab with totals and an Excel export.
- **Contracts and invoices from PDFs and scans:** the values are read by rules. Every value shows its page and whether it is sure or needs a check; you confirm or correct it, and the totals count only settled values.
- Only new or changed files are read again, in the background.
- A simple app (Vietnamese or English) and a command line for IT that gives the same results.
- **A readable log:** the app's Log window and `docsearch-cli logs` show what DocSearch did, and **Save for support** packs the recent logs into one file to send. The log never holds document text.
- **An MCP tool server for AI agents:** ask your agent "find the 2024 supplier contracts that mention late-payment penalties" and it searches DocSearch for you. [More below](#ai-agents-mcp).

## Why

Finance and admin teams keep years of contracts, invoices and reports in deeply nested folders. Windows search does not read scanned PDFs and does not understand Vietnamese without accents, so finding one clause or one invoice can take an afternoon.

DocSearch is built for that job, and it keeps your documents private: **it never connects to the internet.** No cloud, no telemetry, no account. The index stays on your PC, and your original files are never changed. The one exception is an AI agent app that you connect yourself: if it uses a cloud AI model, it sends what it reads to that AI provider. Agent access is therefore off until you accept a warning, and each app needs your approval.

## How

1. **Install:** download `DocSearch-Setup.exe` from the [Releases](https://github.com/truongtphat/DocSearch/releases) page and run it. Windows 10 or 11, 64-bit, 8 GB RAM.
2. **Choose your folders:** the first-run wizard asks which folders to index. DocSearch reads them in the background; the Overview tab shows the progress.
3. **Search:** type in the search box and press Enter. Pick a result to see the page, or open the file at that page. Press **Ctrl+Alt+F** to bring DocSearch up from anywhere.

Step-by-step guide with pictures: [Hướng dẫn sử dụng (tiếng Việt)](docs/user-guide.vi.md) · [User guide (English)](docs/user-guide.md). In the app, the **?** button opens the guide.

From the command line:

```text
> docsearch search "payment terms"
Found 2 files (3 pages) in 0.04 s
 1. Contracts\Supplier A\contract-2024.pdf   2 matches · pages 25, 27
 2. Reports\2023\annual-review.docx          1 match · page 4
```

## AI agents (MCP)

DocSearch includes a **Model Context Protocol (MCP) tool server**, so an AI agent app on your PC can search your documents and cite the file and page. You don't need a plugin or an API key, and no network port is opened: the agent app starts `docsearch-cli mcp serve` and talks to it over standard input/output.

![Demo: an AI agent asks DocSearch which files are about "hop dong" and answers with file names and pages](docs/img/gui/readme-mcp-demo.gif)

<sub>DocSearch's real replies on fictional sample documents. The agent typed no accents and still found <code>Hợp đồng</code>; it got file names, folders and pages, but no document text, because text was not allowed for this app.</sub>

```text
> docsearch-cli mcp enable          # read the cloud-AI warning, type yes
> docsearch-cli mcp config          # prints ready-made setup for this PC
> claude mcp add docsearch -- "<path printed above>" mcp serve
> docsearch-cli mcp clients         # start the agent once; it shows as waiting for approval
> docsearch-cli mcp approve "<app name>"
```

| Tool | What the agent gets |
| --- | --- |
| `search_documents` | Files, folders, pages and dates for a query, with the same options and results as the app and command line |
| `read_page` | The text of one page, only if you allowed document text for that app |
| `index_status` | How many files are indexed, and what is still being read |
| `get_invoices` | The invoices in your folders (e-invoices, and invoices read from PDF files and scans), with the same filters as the command line; names and amounts only if the app may read document text |
| `get_contracts` | The contracts in your folders, with the same filters as the command line; numbers, dates, parties and values only if the app may read document text |

**You stay in control:**

- **Off by default.** You turn it on only after reading a plain warning: an agent that uses a cloud AI model sends what it receives to its AI provider.
- **Every app needs your approval.** You approve each one in **Settings → Connected AI apps** or with `mcp approve`, and you can revoke it at any time.
- **No document text unless you allow it.** By default an agent sees only file names, folders, pages and dates. Snippets and whole pages need a second warning, given per app.
- **Read-only and audited.** Agents cannot change the index, your settings or your files. Each call is logged with the app, the tool and the outcome, but never the query or document text. You can see the recent calls in Settings.

Setup for Claude Desktop, Claude Code and other MCP clients: [Connect an AI agent app](integrations/agents/mcp/README.md) · tool reference: [agent tools](docs/agent-tools.md).

## Status

In development. The desktop app, the command line, the installer and the MCP tool server work; they have not yet been tried by real finance staff. Reading Vietnamese e-invoices works. Contracts and invoices are read from PDF files and scans, and contracts also from Word files; every value shows its page and how sure it is. This has **not yet been measured on real documents**.

## More

- [Connect an AI agent app (MCP)](integrations/agents/mcp/README.md) · [agent tool reference](docs/agent-tools.md)
- [All features, command line, privacy and requirements](docs/features.md)
- [Roadmap](docs/roadmap.md)
- For developers: [architecture](docs/architecture.md) · [setup and commands](docs/dev-guide.md) · [decisions](docs/decisions.md) · [changelog](docs/changelog.md) · [rules for contributors and coding agents](CLAUDE.md)

Contributions are welcome: run `scripts/check.ps1` before opening a pull request, and never commit real documents or personal data – use the synthetic test generators.

## Licence

Source code: MIT – see [LICENSE](LICENSE).
DocSearch depends on PyMuPDF (AGPL-3.0); distributed builds that include it follow the AGPL-3.0 terms. Third-party notices will ship with the installer.
