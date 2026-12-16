# DocSearch

**Find any word inside thousands of PDFs and Word files – offline, on your own Windows PC.**
Built for Vietnamese and English office documents, including scanned papers.

![DocSearch: results grouped by file, with the matching page previewed and highlighted](docs/img/gui/readme-search.png)

![Demo: type a word, see the results, preview a PDF and a Word file](docs/img/gui/readme-demo.gif)

<sub>Screenshot and demo from fictional sample documents.</sub>

## What

DocSearch is a free desktop app for Windows. It reads your PDF, Word and Excel files once – including scanned PDFs, through OCR – and then finds any word or phrase inside them in a fraction of a second. Each result shows the file, the page and the matching text highlighted, and opens the file at that page.

- Type without accents: `hop dong` finds `hợp đồng`.
- Amounts, dates and tax codes match however they are written: `1500000` = `1.500.000`; `15/03/2024` = `2024-03-15`.
- Only new or changed files are read again, in the background.
- A simple app (Vietnamese or English) and a command line for IT that gives the same results.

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

## Status

In development. The desktop app, the command line and the installer work; they have not yet been tried by real finance staff. AI agent apps can connect through MCP, a read-only tool server; it is off until you accept a warning about cloud AI. Next up: reading Vietnamese e-invoices.

## More

- [Connect an AI agent app (MCP)](integrations/agents/mcp/README.md)
- [All features, command line, privacy and requirements](docs/features.md)
- [Roadmap](docs/roadmap.md)
- For developers: [architecture](docs/architecture.md) · [setup and commands](docs/dev-guide.md) · [decisions](docs/decisions.md) · [changelog](docs/changelog.md) · [rules for contributors and coding agents](CLAUDE.md)

Contributions are welcome: run `scripts/check.ps1` before opening a pull request, and never commit real documents or personal data – use the synthetic test generators.

## Licence

Source code: MIT – see [LICENSE](LICENSE).
DocSearch depends on PyMuPDF (AGPL-3.0); distributed builds that include it follow the AGPL-3.0 terms. Third-party notices will ship with the installer.
