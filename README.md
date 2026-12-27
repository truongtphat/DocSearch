<div align="center">

<img src="src/docsearch/gui/resources/icons/app-icon.png" width="96" alt="DocSearch icon">

# DocSearch

**Find any word inside thousands of PDF, Word and Excel files – even scanned ones.**<br>
A free, offline Windows app for Vietnamese and English documents.

[**Download for Windows**](https://github.com/truongtphat/DocSearch/releases) ·
[User guide](docs/user-guide.md) ·
[Hướng dẫn tiếng Việt](docs/user-guide.vi.md) ·
[All features](docs/features.md)

</div>

<img src="docs/img/gui/readme-demo.gif" width="100%" alt="Demo: type hop dong without accents, see the contracts found, and preview a PDF, a Word file and a scanned page with the matches highlighted">

## What it does

| Feature | What you get |
| --- | --- |
| **Searches inside files** | PDF, Word and Excel, including scanned PDFs. See the page with your words highlighted, and open the file right there. |
| **Understands Vietnamese** | Type `hop dong` and find `hợp đồng`. |
| **Understands numbers and dates** | `1500000` finds `1.500.000`; `15/03/2024` finds `2024-03-15`. |
| **Lists invoices and contracts** | Reads the key values, shows which ones to check, adds up totals and exports to Excel. |
| **Works with your AI app** | Ask a question in Claude or another AI app, and it looks for the answer in your files. |

## Ask your files with AI

Connect an AI app such as Claude Desktop or Claude Code. You ask in plain words; it searches DocSearch and can tell you the file and page.

<img src="docs/img/gui/readme-mcp-demo.gif" width="100%" alt="Demo: a user asks an AI app what happens if the office rent is paid late; DocSearch finds the clause in a contract, and the app answers with the file name and page">

- **Optional.** Search needs no AI. An AI app you connect may send what it reads to its AI provider. Agent access is therefore off until you accept a warning, and you approve each app.
- **You choose what it sees.** File names, folders, pages and dates by default; the text of your documents, as in this demo, only if you allow it.
- **Read-only.** It cannot change your files.

[Connect your AI app, step by step](integrations/agents/mcp/README.md)

## Get started

1. **Install** `DocSearch-Setup.exe` from [Releases](https://github.com/truongtphat/DocSearch/releases) (Windows 10 or 11, 64-bit, 8 GB RAM).
2. **Choose your folders.** DocSearch reads them in the background, and later only what is new or changed.
3. **Search.** Press **Ctrl+Alt+F** to open DocSearch from anywhere.

## Private by design

DocSearch itself **never connects to the internet**: no cloud, no account, no telemetry. The index stays on your PC, and your original files are never changed.

## Status

In development. The desktop app, the command line, the installer and the MCP tool server work; they have not yet been tried by real finance staff. Reading Vietnamese e-invoices works. Contracts and invoices are read from PDF files and scans, and contracts also from Word files; every value shows its page and how sure it is. This has **not yet been measured on real documents**.

## More

- **Use it:** [all features and the command line](docs/features.md) · [roadmap](docs/roadmap.md)
- **Connect AI:** [setup](integrations/agents/mcp/README.md) · [tool reference](docs/agent-tools.md)
- **Develop it:** [setup and commands](docs/dev-guide.md) · [architecture](docs/architecture.md) · [decisions](docs/decisions.md) · [changelog](docs/changelog.md) · [contributor rules](CLAUDE.md)

Contributions are welcome: run `scripts/check.ps1` before opening a pull request, and never commit real documents or personal data – use the synthetic test generators.

<sub>Demos use fictional sample documents.</sub>

## Licence

Source code: MIT – see [LICENSE](LICENSE).
DocSearch depends on PyMuPDF (AGPL-3.0); distributed builds that include it follow the AGPL-3.0 terms. Third-party notices will ship with the installer.
