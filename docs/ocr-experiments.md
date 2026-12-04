# OCR experiments (M3-T05)

Measured by `scripts/ocr_benchmark.py` (library: `src/docsearch_testkit/ocr_bench/`). This page
holds aggregates only: configurations and mean scores over synthetic pages. Set A is
generated (no real document, name or text). Set B, the owner's real samples, is pending (see the
last section). The decision on the defaults belongs to the orchestrator (decision entry); this
page does not change `Settings`.

## How the numbers were made

- Command (repository root, project venv, Tesseract installed, language folders under
  `%LOCALAPPDATA%\DocSearchDev\`): `.venv\Scripts\python scripts/ocr_benchmark.py --count 2 --out reports/m3`.
- Corpus: set A without the diacritic coverage block (`generate_set_a(..., coverage=False)`,
  D-035), scanned with the four profiles `clean_300`, `office_scan`, `poor_fax` and
  `phone_photo` (fixed seeds). **Two documents per profile (6 pages each, 24 page scans)**, not
  the 12 documents of the brief: 12 documents are 43 pages per profile and the full grid then
  takes about 2 hours on the developer PC, above the 25-minute limit. The full run with 2
  documents took 24 minutes.
- Grid: DPI 200, 300, 400 x model `fast` / `best` x engine. PyMuPDF rows have preprocessing off
  only (it cannot take a preprocessed image, D-038). Tesseract rows run with preprocessing off
  and on (deskew + normalise).
- Per page and configuration: OCR once; CER (accent-sensitive) and CER no accent
  (accent-insensitive) against the truth; wall seconds of the OCR call (render, preprocessing
  and OCR, not scoring); peak memory = largest rise of resident memory of the process and its
  children, sampled every 50 ms. The table shows the mean CER and seconds over pages and the
  largest peak.
- Reliability: each cell is a mean over **6 pages**. Differences under about 0.5 percentage
  points are within noise at this size. The recommendations below are provisional.

## Set A results (synthetic, 6 pages per profile)

### clean_300

| Configuration | Pages | CER | CER no accent | s/page | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| pymupdf, 200 DPI, fast, preprocess off | 6 | 2.53 % | 2.45 % | 0.66 | 65.5 |
| tesseract, 200 DPI, fast, preprocess off | 6 | 1.28 % | 0.82 % | 1.17 | 95.0 |
| tesseract, 200 DPI, fast, preprocess on | 6 | 1.09 % | 0.87 % | 1.75 | 95.7 |
| pymupdf, 200 DPI, best, preprocess off | 6 | 2.85 % | 2.78 % | 2.94 | 91.8 |
| tesseract, 200 DPI, best, preprocess off | 6 | 1.55 % | 1.41 % | 1.97 | 111.7 |
| tesseract, 200 DPI, best, preprocess on | 6 | 1.27 % | 1.20 % | 2.66 | 110.0 |
| pymupdf, 300 DPI, fast, preprocess off | 6 | 2.96 % | 2.55 % | 0.78 | 118.1 |
| tesseract, 300 DPI, fast, preprocess off | 6 | 1.38 % | 0.97 % | 1.59 | 143.1 |
| tesseract, 300 DPI, fast, preprocess on | 6 | 1.51 % | 1.00 % | 2.40 | 249.6 |
| pymupdf, 300 DPI, best, preprocess off | 6 | 3.31 % | 2.40 % | 3.37 | 149.5 |
| tesseract, 300 DPI, best, preprocess off | 6 | 2.13 % | 1.10 % | 2.72 | 160.1 |
| tesseract, 300 DPI, best, preprocess on | 6 | 2.07 % | 1.10 % | 3.55 | 259.7 |
| pymupdf, 400 DPI, fast, preprocess off | 6 | 3.69 % | 2.74 % | 1.16 | 197.6 |
| tesseract, 400 DPI, fast, preprocess off | 6 | 1.65 % | 0.97 % | 2.81 | 208.3 |
| tesseract, 400 DPI, fast, preprocess on | 6 | 1.60 % | 1.00 % | 3.59 | 391.3 |
| pymupdf, 400 DPI, best, preprocess off | 6 | 2.80 % | 2.60 % | 3.87 | 230.1 |
| tesseract, 400 DPI, best, preprocess off | 6 | 1.40 % | 1.20 % | 3.49 | 226.5 |
| tesseract, 400 DPI, best, preprocess on | 6 | 1.45 % | 1.23 % | 4.53 | 476.3 |

Recommended: tesseract, 200 DPI, fast, preprocess on (CER 1.09 %, 1.75 s/page)

### office_scan

| Configuration | Pages | CER | CER no accent | s/page | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| pymupdf, 200 DPI, fast, preprocess off | 6 | 2.79 % | 2.52 % | 0.74 | 63.5 |
| tesseract, 200 DPI, fast, preprocess off | 6 | 1.16 % | 0.87 % | 2.06 | 93.8 |
| tesseract, 200 DPI, fast, preprocess on | 6 | 1.10 % | 1.02 % | 3.17 | 97.3 |
| pymupdf, 200 DPI, best, preprocess off | 6 | 3.06 % | 2.55 % | 3.06 | 93.2 |
| tesseract, 200 DPI, best, preprocess off | 6 | 1.69 % | 1.20 % | 2.91 | 112.7 |
| tesseract, 200 DPI, best, preprocess on | 6 | 1.32 % | 1.15 % | 3.92 | 120.4 |
| pymupdf, 300 DPI, fast, preprocess off | 6 | 3.16 % | 2.65 % | 0.85 | 118.4 |
| tesseract, 300 DPI, fast, preprocess off | 6 | 1.38 % | 0.90 % | 3.67 | 141.6 |
| tesseract, 300 DPI, fast, preprocess on | 6 | 1.64 % | 1.05 % | 5.29 | 256.1 |
| pymupdf, 300 DPI, best, preprocess off | 6 | 3.39 % | 2.53 % | 3.68 | 136.2 |
| tesseract, 300 DPI, best, preprocess off | 6 | 1.69 % | 1.20 % | 4.90 | 160.4 |
| tesseract, 300 DPI, best, preprocess on | 6 | 1.60 % | 1.23 % | 7.03 | 232.8 |
| pymupdf, 400 DPI, fast, preprocess off | 6 | 2.94 % | 2.62 % | 1.12 | 197.8 |
| tesseract, 400 DPI, fast, preprocess off | 6 | 1.36 % | 1.02 % | 5.36 | 208.3 |
| tesseract, 400 DPI, fast, preprocess on | 6 | 1.45 % | 1.02 % | 7.99 | 494.4 |
| pymupdf, 400 DPI, best, preprocess off | 6 | 3.09 % | 2.50 % | 3.70 | 224.5 |
| tesseract, 400 DPI, best, preprocess off | 6 | 1.74 % | 1.17 % | 6.31 | 226.0 |
| tesseract, 400 DPI, best, preprocess on | 6 | 1.51 % | 1.25 % | 8.89 | 470.7 |

Recommended: tesseract, 200 DPI, fast, preprocess on (CER 1.10 %, 3.17 s/page)

### poor_fax

| Configuration | Pages | CER | CER no accent | s/page | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| pymupdf, 200 DPI, fast, preprocess off | 6 | 3.24 % | 2.86 % | 0.65 | 58.9 |
| tesseract, 200 DPI, fast, preprocess off | 6 | 1.49 % | 1.03 % | 2.05 | 89.5 |
| tesseract, 200 DPI, fast, preprocess on | 6 | 1.57 % | 1.18 % | 3.00 | 104.2 |
| pymupdf, 200 DPI, best, preprocess off | 6 | 3.21 % | 2.70 % | 2.73 | 83.6 |
| tesseract, 200 DPI, best, preprocess off | 6 | 1.88 % | 1.20 % | 2.74 | 103.5 |
| tesseract, 200 DPI, best, preprocess on | 6 | 1.85 % | 1.15 % | 3.85 | 112.8 |
| pymupdf, 300 DPI, fast, preprocess off | 6 | 3.65 % | 3.00 % | 0.87 | 113.8 |
| tesseract, 300 DPI, fast, preprocess off | 6 | 1.94 % | 1.43 % | 3.52 | 137.1 |
| tesseract, 300 DPI, fast, preprocess on | 6 | 1.36 % | 1.23 % | 5.09 | 257.5 |
| pymupdf, 300 DPI, best, preprocess off | 6 | 2.94 % | 2.55 % | 3.01 | 141.3 |
| tesseract, 300 DPI, best, preprocess off | 6 | 1.47 % | 1.13 % | 4.65 | 152.6 |
| tesseract, 300 DPI, best, preprocess on | 6 | 1.65 % | 1.23 % | 6.98 | 262.1 |
| pymupdf, 400 DPI, fast, preprocess off | 6 | 3.18 % | 2.70 % | 1.02 | 191.9 |
| tesseract, 400 DPI, fast, preprocess off | 6 | 1.91 % | 1.17 % | 5.45 | 202.0 |
| tesseract, 400 DPI, fast, preprocess on | 6 | 2.00 % | 1.40 % | 7.86 | 409.5 |
| pymupdf, 400 DPI, best, preprocess off | 6 | 3.25 % | 2.58 % | 3.45 | 219.8 |
| tesseract, 400 DPI, best, preprocess off | 6 | 2.00 % | 1.23 % | 6.34 | 219.5 |
| tesseract, 400 DPI, best, preprocess on | 6 | 1.33 % | 1.02 % | 8.77 | 437.6 |

Recommended: tesseract, 400 DPI, best, preprocess on (CER 1.33 %, 8.77 s/page)

### phone_photo

| Configuration | Pages | CER | CER no accent | s/page | Peak MB |
| --- | ---: | ---: | ---: | ---: | ---: |
| pymupdf, 200 DPI, fast, preprocess off | 6 | 3.13 % | 2.55 % | 0.59 | 56.7 |
| tesseract, 200 DPI, fast, preprocess off | 6 | 1.75 % | 1.12 % | 1.07 | 87.5 |
| tesseract, 200 DPI, fast, preprocess on | 6 | 1.24 % | 1.03 % | 1.89 | 108.2 |
| pymupdf, 200 DPI, best, preprocess off | 6 | 2.95 % | 2.52 % | 2.76 | 83.1 |
| tesseract, 200 DPI, best, preprocess off | 6 | 1.70 % | 1.15 % | 1.81 | 104.5 |
| tesseract, 200 DPI, best, preprocess on | 6 | 1.29 % | 1.17 % | 2.73 | 104.0 |
| pymupdf, 300 DPI, fast, preprocess off | 6 | 3.45 % | 2.73 % | 0.81 | 105.5 |
| tesseract, 300 DPI, fast, preprocess off | 6 | 1.85 % | 1.15 % | 1.76 | 135.9 |
| tesseract, 300 DPI, fast, preprocess on | 6 | 1.07 % | 0.87 % | 3.00 | 281.4 |
| pymupdf, 300 DPI, best, preprocess off | 6 | 2.94 % | 2.40 % | 2.95 | 139.8 |
| tesseract, 300 DPI, best, preprocess off | 6 | 1.64 % | 1.00 % | 2.81 | 153.4 |
| tesseract, 300 DPI, best, preprocess on | 6 | 1.36 % | 1.23 % | 4.00 | 221.1 |
| pymupdf, 400 DPI, fast, preprocess off | 6 | 3.23 % | 2.77 % | 1.03 | 183.9 |
| tesseract, 400 DPI, fast, preprocess off | 6 | 1.55 % | 1.12 % | 2.62 | 201.9 |
| tesseract, 400 DPI, fast, preprocess on | 6 | 1.39 % | 0.98 % | 4.20 | 466.8 |
| pymupdf, 400 DPI, best, preprocess off | 6 | 3.15 % | 2.43 % | 3.38 | 207.4 |
| tesseract, 400 DPI, best, preprocess off | 6 | 1.65 % | 1.10 % | 3.49 | 218.2 |
| tesseract, 400 DPI, best, preprocess on | 6 | 1.32 % | 1.15 % | 5.44 | 492.3 |

Recommended: tesseract, 300 DPI, fast, preprocess on (CER 1.07 %, 3.00 s/page)

## Recommended settings per profile (lowest CER, ties by seconds)

| Profile | Recommended configuration | CER | s/page |
| --- | --- | ---: | ---: |
| clean_300 | tesseract, 200 DPI, fast, preprocess on | 1.09 % | 1.75 |
| office_scan | tesseract, 200 DPI, fast, preprocess on | 1.10 % | 3.17 |
| poor_fax | tesseract, 400 DPI, best, preprocess on | 1.33 % | 8.77 |
| phone_photo | tesseract, 300 DPI, fast, preprocess on | 1.07 % | 3.00 |

Observations for the decision (not a decision):

- **Engine:** Tesseract wins in every profile at every DPI. PyMuPDF scores 2.4 % to 3.7 %, above
  the 2 % target, as D-036 found. Direct Tesseract is the candidate default engine.
- **2 % target:** every Tesseract row is at or below about 2 % except two `clean_300` rows at
  300 DPI with `best` (2.07 % and 2.13 %, preprocessing on and off). Two rows sit at 2.00 %.
- **The four recommendations differ** (200, 300 and 400 DPI; fast and best). The spread among
  the best Tesseract rows is about 0.3 points, which is noise at 6 pages. The cheapest Tesseract
  row, 200 DPI, fast, preprocessing off, is within 0.2 points of the recommended row on three
  profiles (`clean_300`, `office_scan`, `poor_fax`) and 0.7 points behind on `phone_photo`
  (1.75 % against 1.07 %), at 1.1 to 2.1 s/page.
- **Preprocessing** changes CER by less than the noise on most profiles. It adds 30 % to 80 %
  to the time per page, and at 300 and 400 DPI it raises the peak memory from about 140 to
  230 MB to about 230 to 490 MB. On an 8 GB PC that matters for the default.
- **`best` vs `fast`:** Tesseract `best` is 1.2 to 1.7 times slower than `fast` and is not
  clearly more accurate here.

## Set B: owner's samples (small, 2026-12-04)

Status: **run on 3 corrected real pages** (aggregates only; see D-048). The set is small, and
stamps over headers and tables raise CER, so the figures compare settings and do not test the
2 % target.

| Configuration | CER | s/page |
| --- | ---: | ---: |
| PyMuPDF OCR, 200 to 400 DPI | 26 to 29 % | 1.0 to 7.3 |
| Tesseract, 300 DPI, fast, preprocess off (default, D-046) | 15.9 % | 2.8 |
| Tesseract, 300 DPI, best, preprocess on (lowest CER) | 14.1 % | 5.2 |

Tesseract wins again; the best cell is about 2 points better at about twice the time, so the
defaults stand. Peak memory stays under 470 MB. A larger set (10+ pages) is wanted for a firmer
result. How to build set B: [ocr-guide.md](ocr-guide.md).

What is implemented (`--real`, tested with a synthetic stand-in folder):

- Data: `$DOCSEARCH_REAL_DATA/ocr_truth/`, one pair per document: `<name>.pdf` and
  `<name>.txt` (UTF-8 corrected text). The text has one block per page; blocks are separated by
  a form feed (U+000C). The block count must equal the PDF page count, otherwise the run stops
  with exit code 2.
- Command: `.venv\Scripts\python scripts/ocr_benchmark.py --real`. Output goes to `reports/real/`
  (git-ignored): one Markdown table and one JSON file, aggregates only. No file name, path or
  text is written, to stdout or to the report files.
- Still needed from the owner: the corrected text of real pages, covering diacritic-heavy
  content, so that the set B CER can be compared with the 2 % target on the default engine.
