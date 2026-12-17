# Backlog – planned, not scheduled

Ideas that are written down so they are not lost, but are **not in any milestone**. Nothing here runs until the owner moves an item into a milestone file (it then gets the next free task ID there and is removed from this list). Task format as in [README.md](README.md).

- [ ] **BL-01 · Keep OCR word boxes between runs**
  - **Files:** `src/docsearch/services/preview_boxes.py`, a small store under the data folder, `docs/architecture.md`, tests
  - **Depends on:** M13-T25 (D-102); **needs an owner decision first** (the preview stores nothing today)
  - **Why:** the preview reads OCR word boxes of scanned pages into a small in-memory LRU cache. A page that leaves the cache, or any page after the app restarts, runs Tesseract again. Declined for now by the owner (D-102 part B); kept here for later.
  - **Do:** keep the OCR word boxes of a page in a file under the data folder, keyed by content hash, page number and OCR settings, so a scanned page is OCR'd once. Size cap with oldest-first eviction; removed with **Delete index** and when its file's hash is gone (like copies, `prune_orphans`). Boxes hold word positions and text, so they follow the privacy rules of the index (D-007): never logged, never leave the data folder.
  - **Done when:** tests: second open of a page makes no OCR call, also after a restart; a changed file or changed OCR settings misses the cache; the size cap evicts; Delete index removes the store; `scripts/check.ps1` passes.
  - **Result:** _–_
