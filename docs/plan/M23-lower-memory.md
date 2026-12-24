# M23 – Lower memory use and a quieter indexer

**Goal:** make DocSearch lighter on an 8 GB PC without changing what it finds. Less memory while reading scans, far less reserved memory in every process, and an indexer that rests when nothing changes. Python stays; no new dependency.
**Gate:** measured with the same tools before and after, on the same PC: peak memory of the real OCR test (2 workers, A3 at 400 DPI) at least 150 MB below the T01 baseline median; reserved (private) memory after start at most 120 MB for the command line, the MCP server and the indexer; OCR accuracy not worse than the limits in M23-T04, also on pages with coloured stamps; searchable copies keep their colours; with watching healthy and nothing changing, at most 13 full passes an hour; a new scan found by the watcher is still read at once; search results on the golden list unchanged; `scripts/check.ps1` passes.
**Status:** Not started
**Order:** runs after M15. The number is the next free one (M16 to M22 are already named in the roadmap); it does not mean "last".

## Why (measured 2026-12-24, 8-core PC with 32 GB, synthetic pages and the app's own metrics log)

| Finding | Figure |
| --- | --- |
| Highest memory of the indexer with its OCR workers, from the log | 998 MB (OCR test: 1,101 to 1,396 MB, budget 1,500 MB) |
| Tesseract on one A3 page at 300 DPI, colour image → grey image | 234 → 115 MB; same time |
| Rendering that page, colour → grey | 52 → 18 MB |
| Reserved memory after loading the services | 285 MB; 59 MB with NumPy's maths library (OpenBLAS) limited to one thread |
| Contrast step (`NormalizeStep`) on one A3 page | 532 MB on top; used by the OCR benchmark only, not by the app |
| Full passes of an idle indexer | about 119 an hour (one every 30 s), although folder watching is on |

These are single runs that explain the plan. M23-T01 makes them repeatable.

## Design

**Grey for reading, colour for copies.** Tesseract turns every page into black and white itself, so a grey image should be enough to read text and word boxes. But a **searchable copy contains the image Tesseract was given**: a grey image there would turn the user's copy grey. So the text and box runs get a grey image, and only the run that writes the PDF page gets a colour one. The colour image is made only when a copy is wanted, after the grey file is no longer needed.

**Coloured stamps are the risk.** A red stamp over black text can look different in grey. The scan generator makes grey pages only, so today no test could notice. M23-T03 adds colour pages first; M23-T04 may only land when they pass.

**One thread for NumPy, set in one place.** OpenBLAS reserves buffers for each processor core when NumPy loads. Loading NumPy later does not help: `openpyxl` (Excel files) loads it too. `OPENBLAS_NUM_THREADS=1` must be set before the first NumPy import in every process, so it goes into `docsearch/__init__.py`, with `setdefault` so that a value set by the user wins. DocSearch does no matrix maths. Tesseract has its own thread setting (`OMP_THREAD_LIMIT`), which is **not** touched. This lowers *reserved* memory (it counts towards the Windows commit limit), not memory in use; say so wherever the figure is shown.

**A longer rest, with a safety net.** Watching reports changes at once, but Windows can drop events under load and network folders are less reliable, so full passes stay:

| Situation | Rest between full passes |
| --- | --- |
| Watching on, every source folder attached | 5 minutes |
| Watching off, or any folder not attached | 30 seconds, as today |

Today a watcher pass is followed by the field pass but **not** by OCR; new scans wait for the next full pass. That is hidden by the 30 seconds and would become a 5-minute delay, so M23-T05 comes before M23-T06.

**Not in this milestone**

- **A rewrite in Rust.** The memory is in page images, Tesseract, MuPDF and Qt, which stay the same from any language, against about 86,000 lines of code and 105,000 lines of tests.
- **Dropping to one OCR worker when memory is low.** It would save the most but make reading scans slower. Looked at again with the T04 figures; needs the owner's decision.
- **Changing OCR defaults** (DPI, model, preprocessing): D-046 and D-048 stand.

## Rules for every task

1. Existing tests pass unchanged. A test that states the old rest time or the old image colour may change only in that value, listed in the progress file with a reason.
2. Compare before and after on the same PC, plugged in, with nothing heavy running; 3 runs each, report the median and the range.
3. Real-data results: aggregate counts only, outside the repo otherwise.

## Tasks

- [ ] **M23-T01 · Repeatable resource measurements and baseline**
  - **Files:** `tests/performance/rss.py`, `tests/performance/test_start_memory.py`, `tests/performance/test_ocr_memory.py`, `docs/decisions.md`, `docs/dev-guide.md`
  - **Depends on:** M15-T29
  - **Do:**
    - Record the owner's decision for this milestone as the next free `D-NNN` (`docsearch-record-change`); put its number here and in the roadmap.
    - Extend `PeakRss` with peak private memory and a split by process kind (main, worker, Tesseract). Existing attributes keep their meaning.
    - `test_start_memory.py`: start a fresh interpreter for each of `docsearch.cli.app`, `docsearch.mcp`, `docsearch.jobs.worker_proc`, `docsearch.gui.app`; print memory in use, private memory and seconds. Only prints for now; the limit comes with T02. Target under 30 s in total.
    - The OCR memory test prints the split and the peak; its limit stays 1.5 GiB. Run it 3 times.
    - Write the baseline table (median, range, version, cores) into this file under **Results**.
  - **Done when:** the baseline table is filled; the sampler split has a unit test with fake processes; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T02 · One thread for NumPy's maths library**
  - **Files:** `src/docsearch/__init__.py`, `tests/unit/test_runtime_env.py`, `tests/performance/test_start_memory.py`, `docs/architecture.md`
  - **Depends on:** M23-T01
  - **Do:**
    - `os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")` at the top of the package, with a comment that says why it must be there. The `__version__` line keeps its form (the version tool edits it).
    - Do not set `OMP_NUM_THREADS` or `OMP_THREAD_LIMIT`: they would change Tesseract's speed.
    - Tests in a fresh interpreter: the variable is set before NumPy loads; a value set by the user is kept; `OMP_*` is untouched; a spawned OCR worker has it too.
    - Add the limit to `test_start_memory.py`: at most 120 MB private for the command line, MCP server and OCR worker. The desktop app is reported, not limited.
    - Check the packaged build as well (its start file must load `docsearch` before NumPy).
  - **Done when:** the limits hold (expected about 60 MB, was about 285 MB); skew and preprocessing tests pass unchanged; before and after are in **Results**; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T03 · Synthetic colour scans with stamps**
  - **Files:** `src/docsearch_testkit/scan_gen.py`, `src/docsearch_testkit/scan_effects.py`, `src/docsearch_testkit/profiles.toml`, `src/docsearch_testkit/scan_stamps.py`, tests (skill `docsearch-test-data`)
  - **Depends on:** M23-T01
  - **Do:**
    - An optional colour mode in a scan profile; profiles without it give byte-identical files (test on every existing profile).
    - New effects, same result for the same seed: a round red stamp partly over text, blue signature strokes, a light coloured page background. Stamp text is fictional.
    - Profiles `colour_office` (300 DPI, light damage) and `colour_poor` (200 DPI, blur, noise, stronger JPEG).
    - The truth file marks the lines under a stamp, so their errors can be counted apart.
  - **Done when:** existing scans unchanged; colour pages really hold colour; two runs give equal files; a few pages looked at; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T04 · Read scans from a grey image, keep copies in colour**
  - **Files:** `src/docsearch/ocr/tesseract_engine.py`, `tests/ocr/`, `docs/ocr-experiments.md`, `docs/decisions.md`
  - **Depends on:** M23-T03
  - **Do:**
    - **Measure first**, before changing the default: colour against grey on all four existing profiles and the two new ones, at 300 DPI with the default model; character error rate, scan recall, seconds per page, Tesseract peak. Lines under stamps counted apart. Then the owner's corrected real pages when `DOCSEARCH_REAL_DATA` is set (few pages: say so).
    - `_render_png` takes the colour space. Text (`ocr_page`) and boxes (`ocr_words`) use grey; `_searchable_pdf` renders its own colour image, only when `want_pdf_page` is set.
    - The PyMuPDF engine's copy render stays in colour.
    - Leave `tesseract_engine.py` (303 lines) under 300 lines: move rendering into its own small module, as a separate step without a behaviour change.
    - Record the figures as a decision. If grey fails only on stamps, stop and bring the figures to the owner; do not lower the limits.
  - **Done when:** grey is at most 0.2 percentage points worse in character error rate on every profile and at most 0.5 on lines under stamps, with scan recall not lower; a test shows that a copy of a coloured page is still coloured; word boxes stay within 2 pixels of the colour run for words read the same; the OCR memory test (3 runs) is at least 150 MB below the baseline median; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T05 · Read new scans right after the watcher finds them**
  - **Files:** `src/docsearch/services/daemon.py`, `tests/unit/test_daemon.py`, `tests/unit/test_watcher.py`, `docs/architecture.md`
  - **Depends on:** M23-T01
  - **Do:**
    - `_watch_pass` runs OCR between the scan and the field pass, in the same order as a full pass, with the activity shown as reading.
    - An OCR pass with nothing waiting must stay cheap: check that it starts no worker process.
    - Stop, pause, battery and nightly settings hold for this OCR pass as for a full one. An error is recorded as today and the loop goes on.
    - `daemon.py` is about 300 lines: if it grows past that, split it first, in its own step.
  - **Done when:** tests: a new scan reported by the watcher is read without a full pass; a watcher hit with no scan starts no worker; pause, stop and night-only are respected; order scan → OCR → fields; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T06 · Rest longer while folder watching works**
  - **Files:** `src/docsearch/services/daemon.py`, `src/docsearch/scanning/watcher.py`, `src/docsearch/services/metrics.py`, `docs/architecture.md`, `docs/features.md`, tests
  - **Depends on:** M23-T05
  - **Do:**
    - The watcher says whether every source folder is attached **and its observer thread is alive** (`healthy`). A dead observer is attached again.
    - `DaemonConfig` gets `watched_idle_seconds = 300`; `idle_seconds = 30` stays for every other case. The choice is checked in each one-second slice, so losing a folder shortens a running rest.
    - "Update now", stop and watcher hits end the rest as today. Check what else counts on the 30 seconds (files that failed because they were open, folders that come back, OCR jobs left by a killed worker, changed settings) and give each one a test or its own wake-up.
    - A pass that changed nothing writes no `after-pass` metrics line and logs its details at debug level; the regular 5-minute metrics line stays. Passes that changed something log as today.
    - No new setting in the app.
  - **Done when:** tests with a fake clock: at most 13 full passes in an idle hour while healthy, 30 seconds when watching is off or a folder is lost mid-rest, back to 5 minutes when it returns; a change missed by the watcher is found by the next full pass; one real idle hour writes under 20 KB of log; `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T07 · Contrast step without large arrays**
  - **Files:** `src/docsearch/ocr/preprocess.py`, `tests/ocr/test_preprocess.py`
  - **Depends on:** M23-T01
  - **Do:** `NormalizeStep` takes the 1st and 99th percentile from the image histogram, with the same interpolation as `np.percentile`, and applies a 256-entry table with the same rounding. The app does not use the step today; this makes it safe to switch on later and lowers the benchmark's memory. Lowest priority: may be dropped without affecting the gate.
  - **Done when:** results are pixel-identical to the old code on random, flat, two-level and scanned pages (the old formula kept in the test as reference); at most 40 MB on top for an A3 page (was 532 MB); `scripts/check.ps1` passes.
  - **Result:** _–_

- [ ] **M23-T08 · Gate: lower memory use**
  - **Files:** `docs/plan/M23-lower-memory.md` (gate result)
  - **Depends on:** M23-T01 … M23-T07
  - **Do:** run skill `docsearch-milestone-gate` against the gate above. Repeat every baseline measurement on the final code; run the slow and OCR tests, the responsiveness test and the golden list; leave the packaged app idle for one hour and count passes and log size.
  - **Done when:** every criterion is measured and passes; before and after are in **Results**; a criterion that misses gets a fix task, not a lower target.
  - **Result:** _–_

## Order of work

T01 first. Then T02 (small, large effect), T03 → T04, and T05 → T06. T07 whenever there is room. T04 and T06 change behaviour a user could notice, so each gets its own commit and can be reverted alone.

## Risks

| Risk | What guards against it |
| --- | --- |
| Coloured stamps are read worse in grey | T03 pages and the separate limit for lines under stamps in T04 |
| Searchable copies lose their colour | own colour render for the PDF run, with a test (T04) |
| Changes are noticed later when Windows drops events | full pass every 5 minutes; 30 seconds when watching is not healthy (T06) |
| Something relied on the 30-second pass without saying so | the list in T06, each item with a test |
| Files indexed before keep text read from a colour image | accepted: nothing is read again; new and changed files use grey |

## Inputs from the owner

- [ ] Confirm this plan: a rest of 5 minutes while watching works, and Python stays. Blocks M23-T01.
- More corrected scanned pages with coloured stamps would make T04 firmer (today 3 pages, D-048). Not blocking.

## Results

_Filled by M23-T01 (baseline) and M23-T08 (after)._
