# Picture files of one run

One run of `gui_shots.py` (`--lang vi|en`, optional `--dark`, `--scale 125|150`) writes these files
into `--out`. The name is `<lang>-<screen><-dark><-scale>.png`: `-dark` and the scale come after the
screen, the scale part is left out at 100 %. Example: `vi-search-preview-word-dark-150.png`.

| Screen | Content |
| --- | --- |
| `overview` | The Overview tab (M14-T15 cards) |
| `search` | The Search tab (type chips, options, result list, preview pane) |
| `invoices` | The Invoices tab on the synthetic e-invoice set (M13-T11) |
| `overview-lower` | The Overview scrolled to its last cards (M14-T15) |
| `log-window` | The log window from the history card, synthetic log with a traceback (M13-T22) |
| `invoices-detail` | The Invoices tab with its first flagged invoice selected |
| `contracts` | The Invoices tab switched to Contracts, on fictional contracts, nothing selected (M15-T23) |
| `contracts-detail` | Contracts with a contract selected and its field to check chosen; its page is beside the list, the passage marked (M15-T26) |
| `contracts-correction` | The same field chosen, its correction line open, the page beside it (M15-T26) |
| `contracts-word` | A Word contract with its field chosen, its page shown as text with the note (M15-T26). Word cannot lay files out for this picture only (`shot_contracts.py`, the text fallback), so the picture is the same on any PC |
| `invoices-mixed` | The Invoices list with XML, PDF and scan invoices together: the Source, To check and Copies columns, the ` ?` mark of an unsettled total, the totals lines (M15-T36). Fictional invoices from `shot_corpus.py` (`build_invoices`, `shot_invoices.py`) |
| `invoices-record-open` | A PDF invoice selected in the list, no field chosen; the header and the first field are whole at 1366 x 768 (M15-T36) |
| `invoices-record` | A PDF invoice with a field to check chosen by a click, its page beside the fields (M15-T36). The list scrolls to the chosen field, so the header may be out of view |
| `invoices-record-correction` | The same record with the correction line open after the E key (M15-T36) |
| `settings-general`, `-folders`, `-scans`, `-agents`, `-it` | One picture per Settings section (M14-T16); two fictional agent apps are seeded for `-agents` |
| `wizard-language`, `-folders`, `-start` | First-run wizard, one per page (M14-T18) |
| `archives` | Extract archives dialog on its READY page (nothing is extracted) |
| `agent-warning`, `agent-text-warning` | AI agent warnings, tick box empty |
| `agent-connect` | How to connect dialog (M12-T06) |
| `search-preview-pdf`, `search-preview-word` | Search tab with the first PDF / Word result selected and its preview |
| `search-advanced` | Search tab with the Advanced panel open and "Any word" set (M11-T14) |
| `search-history` | The ▾ history menu beside the search box, open: recent searches, then saved ones (M14-T26) |

The `--dark` run writes the same names with `-dark`; `theme = "dark"` is written to its config and the
app's `ThemeController` paints the window. The fonts are the bundled ones, loaded as the app loads them.

Matrix (`shot_matrix.py --langs vi,en`): 12 runs (language x 100/125/150 % x light/dark), at most three
processes at a time, all into one `--out`. Window sizes in logical pixels: 100 % 1366x768, 125 %
1536x864, 150 % 1280x720. Pictures of a 125 or 150 % run are the same window at a larger physical size.

Module map of the scripts folder: `gui_shots.py` (command line, `run_shots`, re-exports),
`shot_base.py` (constants, names, data types), `shot_app.py` (Qt application, theme, quiet logs),
`shot_corpus.py` (synthetic corpus, index queue, log and archive fixtures), `shot_capture.py` (grabs,
settle, result and preview waits), `shot_dialogs.py` (Settings sections, wizard, dialogs),
`shot_matrix.py` (the 12-run matrix), `shot_contracts.py` (the Contracts pictures, M15-T26). Each module is
under 300 lines.
Public pictures: `showcase_text.py` (what the fictional documents say), `showcase_docs.py` (PDF, scan, Word and
Excel writers), `showcase_stage.py` (index, indexer process, window), `readme_shots.py`, `guide_shots.py`, `demo_gif.py`,
`mcp_demo_gif.py`.
