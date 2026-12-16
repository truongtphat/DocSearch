# gui_shots.py – what the script does (for debugging)

- Sets `DOCSEARCH_DATA_DIR` to the temp folder and `QT_QPA_PLATFORM=windows`.
- Generates about 16 documents with the testkit: text PDFs, one scanned PDF, DOCX, XLSX and one corrupt file (plain text named `.pdf`, which becomes the one failure in the Problems list).
- Runs one indexing pass in-process (no daemon, no OCR). The scanned pages are queued for OCR without running it, so the "waiting for OCR" tile is not zero.
- Searches for a word from a text PDF, lets the thread pool finish, then grabs each tab, the dialogs and the window with `WA_DontShowOnScreen` set, so nothing appears on the desktop.
- For the two preview pictures it searches again: a word from a text PDF (first PDF result selected), then a word from a generated DOCX (first Word result selected). The selection is the result list's current row (`setCurrentIndex`), which is what a click does, so the preview view model loads the unit itself. The wait is bounded: 30 s for a PDF, 90 s for a Word preview, 30 s for the result rows to load.
- `--dark` only changes the colour scheme and the file names; the rest of the run is identical.
- Library log lines are silenced for the run: the indexer warns about the corrupt file, and that warning would print a temp path.
