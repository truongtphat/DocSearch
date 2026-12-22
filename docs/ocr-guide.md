# OCR guide

How scanned pages become searchable text in DocSearch: setup, running, checking the result, tuning and fixing problems. Written for developers and for the person who runs the tool on a real folder.

Related: [architecture.md](architecture.md) (OCR queue, workers, tables), [ocr-experiments.md](ocr-experiments.md) (measured numbers), [decisions.md](decisions.md) (D-002, D-035 to D-048), [dev-guide.md](dev-guide.md) (general setup).

Everything here is **offline**. OCR runs on the local PC; no page image or text leaves it. Originals are never modified.

## 1. How it works

Indexing runs in two passes.

1. **Pass 1 (text):** every file is read. A page with a text layer is stored at once and is searchable. A page without usable text is classed *scanned* and put in the OCR queue (`ocr_jobs`). Pass 1 is fast; search works on text pages immediately.
2. **Pass 2 (OCR):** worker processes (default 2, below-normal priority) claim pages from the queue, render each page at `ocr_dpi`, run Tesseract and store the text with its confidence. Small files go first. Progress survives a crash or shutdown: the queue is persistent and a page is never lost or stored twice.

Page classes: *text* (has a layer), *scanned* (image only), *mixed* (text plus large images, see `classify.mixed_image_coverage`). Files in legacy Vietnamese fonts (VNI, TCVN3) have a text layer that is garbled; they are flagged and converted, not OCR'd.

Search treats OCR text as less reliable: use `--fuzzy` to also find words with OCR typos (exact hits come first).

## 2. Set up the environment (Windows)

Needs Python 3.12 and the project venv (see [dev-guide.md](dev-guide.md)).

1. **Install Tesseract**
   ```powershell
   winget install --id UB-Mannheim.TesseractOCR
   ```
   It installs to `C:\Program Files\Tesseract-OCR`. Only `eng` and `osd` come with it.
2. **Get the language data.** Download `vie.traineddata`, `eng.traineddata` and `osd.traineddata` from the `tessdata_fast` and `tessdata_best` repositories of `tesseract-ocr` on GitHub into two folders outside the repo (no admin rights needed), for example:
   ```
   %LOCALAPPDATA%\DocSearchDev\tessdata_fast
   %LOCALAPPDATA%\DocSearchDev\tessdata_best
   ```
   `fast` is quicker and uses less memory; `best` is slightly more accurate and about 1.2 to 2 times slower.
3. **Point `TESSDATA_PREFIX` at the folder to use** (user environment variable; open a new terminal afterwards):
   ```powershell
   [Environment]::SetEnvironmentVariable('TESSDATA_PREFIX', "$env:LOCALAPPDATA\DocSearchDev\tessdata_fast", 'User')
   ```
   The engine reads the language folder from this variable. (`tessdata_model` in the settings only records the intent; wiring it to a folder is planned, D-041.)
4. **Check Tesseract sees the languages:**
   ```powershell
   tesseract --tessdata-dir "$env:LOCALAPPDATA\DocSearchDev\tessdata_fast" --list-langs
   ```
   The list must contain `eng`, `osd` and `vie`.
5. **Optional, for real data:** set `DOCSEARCH_REAL_DATA` to a folder **outside the repo** (or the git-ignored `samples/`) holding the owner's real files. See section 5.

If Tesseract is not on `PATH` or in the default install folder, the setting `tesseract_exe` can name it. If it or the language data is missing, OCR raises `OcrUnavailableError` and the pages are recorded as failures, never skipped silently.

## 3. Set up the pipeline (settings)

Create and inspect the config file:

```powershell
.venv\Scripts\docsearch config init     # writes the defaults
.venv\Scripts\docsearch config show     # effective settings
.venv\Scripts\docsearch config remove-folder D:\Docs   # stop watching; its documents leave search
```

OCR-relevant keys:

| Key | Default | Meaning |
| --- | --- | --- |
| `roots` | none | Folders to index. |
| `workers` | 2 | OCR worker processes. Each takes about 100 to 500 MB; keep 2 on an 8 GB PC. |
| `ocr_mode` | `index-only` | `index-only`: text only, no copy. `index+copy`: also build a searchable PDF copy per file when OCR finishes. `on-demand`: no automatic OCR; a copy is built when asked (D-002, still awaiting the owner's confirmation). |
| `ocr_dpi` | 300 | Render resolution. 200 is fastest; 400 for poor scans (uses more memory). |
| `tessdata_model` | `fast` | `fast` or `best`. |
| `languages` | `vi`, `en` | Passed to Tesseract as `vie+eng`. |
| `classify.min_text_chars` | 25 | Fewer characters than this means the page is scanned. |
| `classify.mixed_image_coverage` | 0.30 | Image area share above which a text page counts as mixed. |
| `confidence.good_min` / `fair_min` | 85 / 65 | Mean word confidence (0 to 100) buckets: good, fair, blurry. |

Copies live under `<app data>/copies/` named by content hash; originals are read-only.

**Chosen defaults** (D-046, D-047, D-048): Tesseract, `fast`, 300 DPI. For poor scans (fax, blurry photo) use `ocr_dpi = 400` with `tessdata_model = "best"` (2 to 3 times slower, more memory).

## 4. Run it

```powershell
.venv\Scripts\docsearch survey  <folder> --aggregate-only   # counts, scanned share, OCR time estimate; no text
.venv\Scripts\docsearch index   <folder>                    # pass 1, then pass 2 (OCR)
.venv\Scripts\docsearch status                              # files by state, OCR progress, failures by reason
.venv\Scripts\docsearch pause                               # workers stop claiming pages; running pages finish
.venv\Scripts\docsearch resume
.venv\Scripts\docsearch search "hop dong" --fuzzy           # fuzzy also covers OCR typos
```

Tips:

- Run `survey` first. It reports the scanned page share and an estimated OCR time (about 2 to 5 seconds per page at 300 DPI).
- OCR can take hours on thousands of pages. It is safe to close the program: re-running `index` continues from the queue.
- File states: `pending`, `text_done`, `ocr_pending`, `complete`, `failed`, `offline` (root not reachable; waits for the drive). A file is always either indexed or recorded as a failure with a reason code (for example `ocr_failed`).

## 5. Validate

Four layers, from cheap to thorough.

**a) Unit and integration tests** (synthetic data only, run in CI):

```powershell
powershell -ExecutionPolicy Bypass -File scripts/check.ps1
```

Tests that need real Tesseract carry the `ocr` marker and skip when Tesseract or the language data is missing. Slow tests (memory under OCR) carry their own marker.

**b) Accuracy on synthetic scans (set A).** Generated pages with exact truth text, scanned with four quality profiles (`clean_300`, `office_scan`, `poor_fax`, `phone_photo`). Measure character error rate (CER) and seconds per page over the grid of DPI, model and preprocessing:

```powershell
.venv\Scripts\python scripts/ocr_benchmark.py --count 2 --out reports/m3     # --quick for a smoke run
```

**c) Accuracy on real scans (set B).** Put pairs in `$DOCSEARCH_REAL_DATA\ocr_truth\`:

- `<name>.pdf`: the scanned page(s);
- `<name>.txt`: the **corrected** text, UTF-8, one block per page, blocks separated by a form feed (U+000C); the block count must equal the PDF page count.

Transcribe printed text only (skip stamps and handwriting). Tables and stamps raise CER; compare settings against each other, not against the 2% target. Then:

```powershell
.venv\Scripts\python scripts/ocr_benchmark.py --real        # writes reports/real/ (git-ignored), aggregates only
```

Use 10 or more pages for a stable result; 3 pages is only a rough guide (D-048).

**d) Search accuracy.** A golden list is a TOML file of queries with the expected file and page ([format](../tests/fixtures/golden/schema.md)). For real data it is `$DOCSEARCH_REAL_DATA\golden.toml`; tag queries answered on scanned pages with `"ocr"`. Run:

```powershell
$env:DOCSEARCH_REAL_DATA = "<folder>"
.venv\Scripts\python -m pytest tests/accuracy/test_golden_text.py -m real_data -q
```

This checks the text-PDF queries. Running the `ocr` queries end to end through pass 2 has no harness yet (open gap, D-048).

**Targets** (requirements): CER under 2% on good scans and under 5 to 8% on poor ones; scan recall with fuzzy at least 95 to 98%; zero silent skips; peak memory under 1.5 GB with 2 workers.

## 6. Tuning

Rules of thumb from [ocr-experiments.md](ocr-experiments.md):

- Tesseract beats PyMuPDF's built-in OCR in every profile.
- DPI 300 is the sweet spot. 200 is nearly as good on clean scans; 400 helps only on poor ones.
- `best` data and preprocessing change CER by about a point and cost 30 to 100% more time and, with preprocessing at 400 DPI, up to about 470 MB per worker. Not worth it by default.
- Raise `workers` only if RAM allows; the memory test measured 1.1 to 1.3 GB peak for 2 workers on A3 pages at 400 DPI.

To compare settings on your own data, correct a few pages (section 5c) and run `ocr_benchmark.py --real`. Change a default only with a decision entry (`docsearch-record-change`).

## 7. Troubleshooting

| Symptom | Likely cause and fix |
| --- | --- |
| `OcrUnavailableError`, "language data folder is not set" | `TESSDATA_PREFIX` unset or the shell was opened before you set it. Set it and open a new terminal. |
| Vietnamese letters come out as plain Latin | `vie.traineddata` missing from the folder in use; check with `--list-langs`. |
| Many pages empty or very low confidence | Scan too small or too faint: try `ocr_dpi = 400` and `tessdata_model = "best"`. |
| Garbled text that is not OCR (odd letters like `Gzdich`) | Legacy-font PDF (VNI/TCVN3); it is converted at indexing. Check with `survey` (it counts legacy font files). |
| Messages like "Image too small to scale" or "Parameter not found" in the console | Harmless Tesseract warnings. |
| OCR is slow | About 2 to 5 s per page is normal at 300 DPI. Estimate with `survey`; check `status`; use `pause` while you work on the PC. |
| Memory grows | Lower `workers` to 1 or `ocr_dpi` to 200. |
| A file stays `ocr_pending` | Its folder or drive is offline; reconnect and run `index` again. |
| A file is `failed` | `status` shows the reason code; the log has the path and code, never text. |

## 8. Public repository rules

This repo is public. Real documents, their text, real queries, corrected OCR pages, real paths and reports from real data must never be committed.

- Real data lives outside the repo, or in `samples/` (git-ignored).
- Reports from real data go to `reports/real/` (git-ignored). Committed docs hold aggregate numbers only.
- Test data is synthetic: fictional companies and people, tax codes that fail the checksum.
- Logs contain paths and reason codes, never document text.

## 9. Extending OCR

New OCR engines and preprocess steps are plugins; core code does not change.

- **Engine:** implement the `OcrEngine` protocol (`ocr_page(pdf, page_no, settings) -> OcrResult`) in `src/docsearch/ocr/` and register it in the engine registry.
- **Preprocess step:** implement `PreprocessStep` (`apply(image) -> image`) and register it with `StepRegistry`; the pipeline applies steps in the configured order.
- Layers: `ocr/` must not import `extractors/`; the service decides when to OCR. Only `extractors/` and `ocr/` may use PyMuPDF.
- Add tests with the `ocr` marker only when real Tesseract is needed; use fakes otherwise. Re-run the benchmark and record any change of defaults as a decision.

## 10. Do it by hand

Use these steps to understand what the pipeline does, to debug one bad page, or to prepare set B without the benchmark script. Run them from the repository root in PowerShell. Work in a scratch folder outside the repo (for example `$env:TEMP\ocr-try`) so no real data lands in a tracked path.

### 10.1 OCR one page by hand

1. **Pick the page** and note its number (counted from 1).
2. **Render it to an image** at the DPI you want to test (300 is the default):
   ```powershell
   $work = "$env:TEMP\ocr-try"; New-Item -ItemType Directory -Force $work | Out-Null
   .venv\Scripts\python -c "import pymupdf; d=pymupdf.open(r'<file.pdf>'); d[<page-1>].get_pixmap(dpi=300).save(r'$work\page.png')"
   ```
   (`<page-1>` is the page number minus 1, because PyMuPDF counts from 0.)
3. **Run Tesseract with the same options the app uses:**
   ```powershell
   & "C:\Program Files\Tesseract-OCR\tesseract.exe" "$work\page.png" "$work\page" -l vie+eng --tessdata-dir "$env:TESSDATA_PREFIX" --psm 3
   ```
   The text is written to `$work\page.txt`. Add `tsv` as a last argument to get one row per word with its confidence; the app takes the mean of those as the page confidence.
4. **Look at it.** Open `page.png` and `page.txt` side by side and note the typical mistakes (missing accents, `0` for `O`, merged columns).

### 10.2 Compare settings by hand

Repeat 10.1 changing one thing at a time: `dpi=200|300|400`, the `TESSDATA_PREFIX` folder (`fast` or `best`), `--psm 6` (one block of text) or `--psm 4` (columns). Keep the one with the fewest mistakes at an acceptable time. Time the run with `Measure-Command { ... }`.

### 10.3 Build a set B pair by hand

1. Cut one page out of a scanned PDF into `$DOCSEARCH_REAL_DATA\ocr_truth\<name>.pdf`:
   ```powershell
   .venv\Scripts\python -c "import pymupdf; s=pymupdf.open(r'<file.pdf>'); o=pymupdf.open(); o.insert_pdf(s, from_page=<n-1>, to_page=<n-1>); o.save(r'$env:DOCSEARCH_REAL_DATA\ocr_truth\<name>.pdf')"
   ```
2. Copy the OCR text from 10.1 to `<name>.txt` as a draft, then **correct it against the page image** until it matches the printed text exactly (keep accents; skip stamps and handwriting). Save as UTF-8.
3. One block per page; for a multi-page PDF separate the blocks with a form feed (U+000C).
4. Do 10 or more pages, mixing clean scans, fax-like scans and phone photos.

### 10.4 Measure the error rate by hand

```powershell
.venv\Scripts\python -c "from pathlib import Path; from docsearch.accuracy.metrics import cer; r=Path(r'<truth.txt>').read_text(encoding='utf-8'); h=Path(r'$work\page.txt').read_text(encoding='utf-8'); print('CER', round(cer(r,h)*100,1), '%  no-accent', round(cer(r,h,ignore_accents=True)*100,1), '%')"
```

CER is the edit distance divided by the length of the truth, with white space normalised. A high number on a page with tables or stamps is normal; compare settings on the same page rather than judging one number.

### 10.5 Write golden queries by hand

1. Think of a search your staff would really type: a company name, a contract number, a date, an amount, a phrase.
2. Find the page where the answer is (open the PDF; note the file path relative to `$DOCSEARCH_REAL_DATA` and the page number).
3. Add to `$DOCSEARCH_REAL_DATA\golden.toml`:
   ```toml
   [[query]]
   id = "real-001"                    # unique, lowercase letters, digits and dashes
   query = "text as typed"
   tags = ["ocr", "phrase"]           # "ocr" if the answer is on a scanned page
   author = "P1"
   expect = [ { file = "folder/name.pdf", page = 2 } ]
   ```
   Use `/` in paths. List every copy of the file if the same page exists in several places.
4. Also add the no-accent form of the query (`tags = ["ocr", "no_accents"]`); staff often type without accents.
5. Check the file loads:
   ```powershell
   .venv\Scripts\python -c "from pathlib import Path; from docsearch.accuracy.golden import load_golden; print(len(load_golden(Path(r'$env:DOCSEARCH_REAL_DATA\golden.toml'))), 'valid')"
   ```

### 10.6 Check search end to end by hand

```powershell
.venv\Scripts\docsearch survey  "<folder>" --aggregate-only
.venv\Scripts\docsearch index   "<folder>"
.venv\Scripts\docsearch status
.venv\Scripts\docsearch search  "<query>" --fuzzy
.venv\Scripts\docsearch open 1
```

Run each golden query and confirm hit 1 (or one of the first few) is the expected file at the expected page. Note the misses; for each, open the page, look at the OCR text, and decide whether the fix is a setting (DPI, `best`), a query written with fuzzy, or a bug to report. This is the manual version of the end-to-end check that has no harness yet.

## 11. Glossary

| Term | Meaning |
| --- | --- |
| **OCR** | Optical character recognition: turning the picture of a page into text. |
| **Scanned page** | A page that is only an image, with no text layer. Needs OCR. |
| **Text layer** | The hidden text stored in a PDF page. Pages with one are read directly, with no OCR. |
| **Mixed page** | A page with a text layer and large images (for example a stamped contract). Text is read; images may be OCR'd. |
| **Legacy font** | Old Vietnamese encodings (VNI, TCVN3) that make a PDF's text layer look garbled. Converted at indexing, not OCR'd. |
| **Tesseract** | The open-source OCR engine DocSearch uses. A separate program (`tesseract.exe`). |
| **PyMuPDF OCR** | The OCR built into PyMuPDF (it also calls Tesseract). Less accurate than calling Tesseract directly (D-036). |
| **Language data / traineddata** | Files such as `vie.traineddata` that teach Tesseract a language. Chosen with `TESSDATA_PREFIX`. |
| **`fast` / `best`** | Two sets of language data: `fast` is quicker and smaller; `best` is slightly more accurate and slower. |
| **DPI** | Dots per inch: the resolution a page is rendered at before OCR. 300 is the default; 400 for poor scans. |
| **PSM** | Page segmentation mode: how Tesseract splits a page into blocks (3 = automatic, 6 = one block, 4 = columns). |
| **Preprocessing** | Cleaning the image before OCR (grey, de-skew, binarise). Optional; adds time and memory. |
| **Skew / de-skew** | A page scanned crooked / straightening it. |
| **Binarise** | Turn the image into pure black and white. |
| **Confidence** | Tesseract's score (0 to 100) for a word; the page value is the mean. Buckets: good at least 85, fair at least 65, otherwise blurry. |
| **CER** | Character error rate: edit distance between OCR text and the correct text, divided by the correct text length. Lower is better. |
| **CER without accents** | The same, ignoring diacritics, to separate letter errors from accent errors. |
| **Edit distance (Levenshtein)** | The least number of single-character insertions, deletions and substitutions that turn one text into another. |
| **Truth text / ground truth** | The corrected, trusted text of a page, written by a person. The reference for CER. |
| **Set A** | Generated synthetic documents and fake scans with exact truth. Safe to commit. |
| **Set B** | The owner's real samples, corrected pages and real queries. Never committed. |
| **Set C** | Edge-case files (corrupt, huge, protected, odd). Used to prove nothing is skipped silently. |
| **Golden list / golden query** | A written-down search with the file and page where it must be found; used to measure recall. |
| **Recall** | The share of golden queries whose expected location was found. |
| **Page accuracy** | Of the found hits, the share on the expected page, not only the expected file. |
| **Fuzzy search** | Search that also finds words with one or two wrong letters (OCR typos); exact hits come first. |
| **Pass 1 / Pass 2** | Pass 1 reads text layers and queues scanned pages; pass 2 OCRs the queue. |
| **OCR queue (`ocr_jobs`)** | The saved list of pages waiting for OCR, with their state; survives a crash or shutdown. |
| **Worker** | A background process that takes pages from the queue and OCRs them. Default 2. |
| **Pause / resume** | Stop workers taking new pages (running pages finish) / let them continue. |
| **`index-only` / `index+copy` / `on-demand`** | OCR modes: text only; text plus a searchable PDF copy per file; no automatic OCR, copy built when asked (D-002). |
| **Searchable copy** | A PDF where each scanned page also carries its OCR text, stored in the app data folder; the original is untouched. |
| **File states** | `pending`, `text_done`, `ocr_pending`, `complete`, `failed`, `offline`. |
| **Reason code** | The short code recorded for a failed file or page (for example `ocr_failed`). Logs hold codes and paths, never text. |
| **Aggregate-only report** | A report with counts, percentages and timings but no file names, paths or text. The only form allowed in committed docs. |
| **`DOCSEARCH_REAL_DATA`** | Environment variable naming the folder of real data outside the repo (or the git-ignored `samples/`). |
| **`TESSDATA_PREFIX`** | Environment variable naming the folder with the language data to use. |
