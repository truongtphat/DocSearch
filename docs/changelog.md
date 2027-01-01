# Changelog

One entry per completed task (newest on top). Format:

```markdown
## YYYY-MM-DD · M2-T03 Vietnamese normalizer
- What: one or two lines.
- Files: main files added/changed.
- Measurements: (if any) numbers.
- Decisions: D-NNN (if any).
```

---

## 2027-01-01 · M15-T47 Wider reading rules for contracts: value, payment terms and period · v0.77.7
- What: the payment term is the payment sentence with its list, not the whole article. The value is also read from a table with VAT or after a named sum; durations in words and digits or until the duties are done; start and end dates in the usual forms. Terms of another paper or of a side matter (insurance, warranty, an appendix) are to be checked. Payment terms are always to be checked. Rules version 11, so contracts are read again.
- Files: `fields/contracts/{payment_act,payment_marks,payment_units,duration}.py` (new), `{payment,period,value,context,labels}.py`, texts for six new reasons, `contract_gen.py` (`NOT_LEARNED_YET` is empty).
- Measurements: tuning contracts, text and Word: recall 0.998, scans 0.934, no wrong sure value, look-alikes refused. Real contracts as before: 135 of 140 values, all sure values right. Unseen contracts, measured once: recall 0.584 (text), 0.599 (Word), 0.506 (scans); 15 of 18 recognised; 13 wrong sure values per source, all party roles and names, once payment terms are to check. New tasks M15-T49 and M15-T50.
- Decisions: D-132.

## 2026-12-29 · M15-T48 Faster test runs
- What: the full check does the same tests in less time. Windows left by a GUI test are deleted before the next one (up to 10,000 widgets stayed alive and were styled again at every theme change); the test-data PDF writer measures its font once, with the same bytes written; tuning tests generate only the contracts they read and read each file once; the parallel check cuts its chunks by recorded run time and starts the longest first; the implementer runs the parallel check instead of the serial one.
- Files: `tests/gui/conftest.py`, `docsearch_testkit/pdf_bytes.py`, `tests/unit/fields/tuning_support.py`, skill `docsearch-phase` (`check_times.py` new, `parallel_check.py`), `skill_lint.py` (a script may import a script of its own folder).
- Fixed: a history menu test passed only when an earlier test had left its menu open, and crashed alone.
- Measurements (4 cores): full check 1,542 s before; after, 1,157 s with other programs running and 632 s on a quiet PC; two groups of GUI tests 73 s to 12 s and 98 s to 17 s; generating one contract of each tuning family 14 s to 7 s.

## 2026-12-29 · M15-T44 Wider reading rules for contracts: header and parties · v0.77.6
- What: more contracts are recognised, and the number, signing date and parties are read on the usual Vietnamese layouts: a number above the title, a date in digits, roles in every order ("BÊN A - BÊN BÁN", "BÊN MUA (Bên B)", "Chủ đầu tư"), a party in one sentence. A heading that is only partly understood, or a party read alone that is not party A, is to be checked, never sure. Rules version 10, so contracts are read again.
- Files: `fields/role_words.py`, `finders/{heading_parts,party_sentences,party_unique}.py`, `contracts/{number_line,number_read,party_pairs}.py` (new), `finders/{parties,party_headings,party_lines}.py`, `contracts/{heading,parties,signing}.py`, `doc_type.py`, `titles.py`, texts for two new reasons.
- Fixed in review: any unaccented text in a heading was taken for an English role and was sure; a missed party moved the other to first place; a licence line above the title made the contract refused; long contracts were read 15% slower (now as before).
- Measurements on the 23 tuning contracts not learned before, text: all 69 recognised (65 before), values found 0.75 (0.50), wrong sure values 39 of 536 (53 of 343), none of them in these fields. Real contracts as in M15-T16: 135 of 140 values, all sure values right. Contract list p95 0.14 s.
- Decisions: D-131.

## 2026-12-28 · M15-T46 Realistic tuning contracts
- What: test data only. 18 contracts (sale, services, works, lease, transport, consulting, employment, framework, appendix; two of each) and 3 look-alikes, written by an agent told to open neither the reading rules nor the unseen contracts. The rules of M15-T44 are written from them.
- Files: `docsearch_testkit/contract_real_*.py`, `contract_gen.py`, `tests/unit/testkit/test_contract_real.py`, `test_contract_real_rules.py`, skill `docsearch-test-data` (`references/real_contracts.md`).
- Fixed in review: dates that contradicted the signing date, opening lines in the wrong order, party letters never introduced, a missing wage, missing signer names, four files over 300 lines.
- Every feature stands in two or more contracts; the 420 other tuning files are byte-identical. The reader leaves the new contracts out of its scores until M15-T44.

## 2026-12-28 · M15-T43 Realistic unseen contracts
- What: test data only. Six new unseen contracts and two look-alikes, written without knowing the reading rules; the old unseen ones are tuning contracts now. All five gate contracts lacked something a signed contract has (signatures, articles, a representative) and were replaced.
- Files: `docsearch_testkit/contract_held_out*.py`, `contract_gate*.py`, `contract_tuning_second.py`, `contract_tuning_loan.py`, `contract_gen.py` (`NOT_LEARNED_YET`), tests, skill `docsearch-test-data`.
- Fixed in review: the truth of 105 party roles followed another convention than the tuning contracts; clauses that did not fit their heading; tests that read every tuning contract leave out the families not learned yet.
- Measurements (rules version 9, counts only): 35 of 42 unseen contracts recognised, look-alikes 0 of 14 read; text and Word recall 0.476, sure 89 of 114 right (0.781); scans recall 0.427, sure 4 of 4. The gate set was not measured.
- Decisions: D-130.

## 2026-12-28 · M15-T16 Contracts measured on real documents, and for speed
- What: one command scores the reader on the owner's checked contracts and prints counts only; another measures the contract list and the reading of fields. No change to the app.
- Files: `tests/accuracy/test_real_contracts.py` (new), `docs/dev-guide.md`.
- Measurements: 15 real files, from which the rules were improved: 91 of 91 sure values right, 135 of 140 of all values. 50,000 contracts on a quiet PC: list p95 0.078 s (budget 0.2 s), totals 0.27 s; reading the fields 57 ms a file, peak memory 137 MiB (budget 1.5 GiB). On a busy PC the list took 0.17 to 0.24 s.
- Decisions: D-129.

## 2026-12-28 · M15-T42 Fast contract list with a party filter or "needs checking" · v0.77.5
- What: the contract list answers quickly in a large archive when it is filtered by a party or by "needs checking". The index is updated by itself when the app starts; no file is read again.
- Files: `index/field_filters.py` (matching parties collected once), `index/copy_queries.py` (names its index), migration `0017_record_check_index.sql`, new speed test `tests/performance/test_contract_speed.py`, tests.
- Measurements (50,000 generated contracts, 60 queries, two runs): p95 0.09 and 0.10 s, before 0.30 and 0.35 s (budget 0.2 s); totals 0.3 s; reading the fields 59 to 62 ms a file, peak memory 137 MiB. The invoice list stays at 0.05 to 0.06 s.
- Decisions: none.

## 2026-12-28 · M15-T41 A role in brackets that wraps onto the next line · v0.77.4
- What: a party written as "Công ty ..., do ông ..., đại diện (sau đây gọi là "Bên B")" is read in a PDF when the bracket goes on onto the next line. Contracts and invoices already read are read again on the next update.
- Files: `fields/finders/parties.py`, `party_lines.py`, `party_blocks.py` (new, the party record moved out of `parties.py`), `fields/base.py` (rules version 9), tests.
- Fixed in review: a role whose bracket is never closed on its line, common on scans, was no longer read.
- Measurements: every slow tuning test passes again, `confidentiality` too, with its floor unchanged; the 15 real contracts give the same counts as after M15-T40.
- Decisions: none.

## 2026-12-28 · M15-T40 Contracts from damaged scans · v0.77.3
- What: scanned contracts are read much better. A role written together ("Bênbán:"), a contract number split by spaces, lost accents in fixed words, and a tax code at the top of the next page are now read, always marked to check. The signing date is the one after "Hôm nay", not the date of an older contract. A bank's guarantee letter is no longer listed as a contract. Contracts and invoices already read are read again on the next update.
- Files: `fields/contracts/scan_repair.py`, `signing.py` (new), `heading.py`, `parties.py`, `period.py`, `labels.py`, `fields/finders/`, `fields/titles.py`, `fields/base.py` (rules version 8), two reason texts in `en.toml` and `vi.toml`, look-alike family `guarantee_letter`, tests.
- Fixed in review: a "Căn cứ" line without a full stop hid the signing date after it; a law number became the contract number of a scan without one; words after a number were joined to it; the two new reasons had no text in the app; with more than six parties a tax code on the next page went to the wrong one; a date split by spaces was joined to a contract number; a name in decomposed letters was garbled.
- Measurements (15 real contracts, which the rules were written from): scans 57 of 62 values right (24 before), 2 wrong and both to check; all files 135 of 140 right; 91 of 91 sure values right. Three handwritten signing dates stay empty.
- Decisions: D-128.

## 2026-12-28 · M15-T39 Bidder and investor headings, labels with a tab, terms in article headings · v0.77.2
- What: contracts that name their parties as "Nhà thầu (Bên bán):" or "Chủ đầu tư (Bên mua):" are read, tax codes are found when a tab stands before the colon, and "Thời gian thực hiện hợp đồng: 180 ngày" gives the duration. The wrapped end of an address or bank line is no longer taken for a party. Contracts and invoices already read are read again on the next update.
- Files: `fields/finders/party_headings.py` (new, moved out of `party_lines.py`), `party_lines.py`, `parties.py`, `labels.py`, `contracts/period.py`, `fields/base.py` (rules version 7), tuning family `bid_supply`, tests.
- Fixed in review: a signature line "Khách hàng (ký, ghi rõ họ tên):" became a party; the signer below a bare "BÊN A" became a third party marked sure (older than this task, also with "Bên A (Bên mua):").
- Measurements (15 real contracts, which the rules were written from): Word 60 of 60 values right (38 before), text 18 of 18, scans 24 of 62 (17 before); sure values 83 of 83 right (63 of 65 before).
- Found: a slow test of the tuning family `confidentiality` has failed since M15-T38; the daily check leaves slow tests out → new task M15-T41.
- Decisions: D-127.

## 2026-12-27 · A clearer README
- What: the README starts with one demo, a short table of what the app does and a new AI demo (a question, the clause found, an answer with its page). Both demos have the same size. Setup commands and the tool list are only in the docs.
- Files: `README.md`, `docs/features.md`, `integrations/agents/mcp/README.md`, `docs/img/gui/readme-demo.gif`, `readme-mcp-demo.gif`, the screenshot skill (`mcp_demo_gif.py`, new `mcp_demo_draw.py`, `demo_gif.py`) and its tests.
- Decisions: D-126.

## 2026-12-26 · M15-T38 Party names without the representative · v0.77.1
- What: a line such as "Bên A: Công ty ..., do bà ..., Giám đốc, đại diện." gave a party name that took in the representative and was marked sure. The name now ends before the representative, also after a bracket or a dash, and in English ("represented by"). A name that still holds a comma, a semicolon or a slash is marked to check; the role and the tax code of the party are not lowered. Contracts and invoices already read are read again on the next update.
- Files: `fields/finders/party_name_end.py` (new), `party_lines.py`, `parties.py`, `contracts/parties.py`, `fields/base.py` (rules version 6), tuning family `confidentiality`, the two Contracts pictures, tests.
- Fixed in review: the bracket form was still read whole and sure; a comma at the end of the first of two joined lines gave no doubt; a very long line took 3.2 s, now 0.14 s.
- Measurements (tuning contracts): no wrong sure party name; names found in text PDFs 96.7 % (100 % before the new wording was added), in Word files 100 %.
- Decisions: D-124.

## 2026-12-25 · M15-T17 Guides, README and pictures
- What: both user guides explain contracts and invoices read from PDFs and scans: sure or to check, how to confirm, correct, reject and undo a value, what the totals include, and the new commands. The feature page, README and requirements say the same, and that the readings are not yet measured on real documents. All public pictures show the present app; a picture of the Contracts list is new, and the run stops when a tax code would show in it.
- Files: `docs/user-guide*.md`, `docs/features.md`, `README.md`, `requirements/DocSearch.md`, `docs/img/gui/`, the screenshot skill (`guide_shots.py`) and its tests.
- Fixed in review: the guides said that every sure amount is added to the totals; an invoice read from a PDF is added only when its serial, number, seller tax code, currency and amounts are all settled.
- Found: a party name can take in the representative and still be marked sure → new task M15-T38.

## 2026-12-25 · M15-T37 A fair test for scan readers that lose the indexer
- What: the test failed when other programs used the whole processor. It now checks that the readers take almost no new pages once the indexer is gone, and waits longer for their end. The program is unchanged: scan readers run at low priority on purpose.
- Files: `tests/integration/test_worker_orphans.py`.
- Measurements: a reader ends 0.3 s after the indexer on a free PC, 12 to 24 s with every core busy.

## 2026-12-25 · M15-T15 Contracts and PDF invoices for AI agents · v0.77.0
- What: a connected AI app can list contracts with the new tool `get_contracts`, and `get_invoices` now covers invoices read from PDFs and scans, with their source and the number of values to check. On request each row carries every value read, its page and how sure it is. Filters and results equal the command line. An app without text access gets only the file name, the kind of document and counts; no tool can confirm or correct a value.
- Files: `agent_tools/contracts_*.py`, `list_args.py`, `record_shape.py`, `invoices_*.py`, `mcp/server.py`, `docs/agent-tools.md`, both user guides, tests.
- Fixed: `document_id` of an invoice was the invoice's own number, so `read_page` could open another document. It is now the PDF or scan to open; the invoice's number is `ref`.
- Decisions: D-123.

## 2026-12-25 · M15-T36 PDF invoices in the app · v0.76.0
- What: the Invoices tab lists XML invoices and invoices read from PDFs and scans together, with a source column, source boxes, "Only invoices to check", and the amounts still to check counted beside the totals. An invoice read from a PDF opens with its fields, how sure each one is and why, and its page beside it; a value can be confirmed, corrected, rejected or undone with buttons or keys, as for contracts. Long file names and copy paths no longer push the pane sideways, on the Contracts screen too.
- Files: `gui/views/record_detail_pane.py` (shared with contracts), `record_pane_*.py`, `answer_bar.py`, `invoice_record_pane.py`, `invoice_record_header.py`, `invoice_detail_area.py`, `invoice_*.py`, `page_pane_layout.py`, `gui/widgets/flow_layout.py`, `name_label.py`, `text_wrap.py`, the screenshot skill, tests.
- Fixed in review: at 1366 x 768 the list showed too few rows and the first field was cut; ordinary file names broke in the middle of a word.
- Decisions: D-122.

## 2026-12-25 · M15-T34 View model for PDF invoices in the app · v0.75.0
- What: the logic behind the Invoices screen reads XML invoices and invoices read from PDFs and scans, with a source filter, "needs checking" and the same totals as the command, and can confirm, correct, reject and undo a value read from a PDF. The screen itself still lists XML invoices only; the visible part is M15-T36. Field names and reasons have texts in both languages.
- Files: `gui/viewmodels/invoices_vm.py`, `invoice_selection.py`, `invoice_record_views.py`, `invoice_list_reader.py`, `field_views.py` (shared with contracts), `invoice_*.py`, `gui/i18n/*.toml`, `tests/parity/test_invoice_records_parity.py`, tests.
- Fixed in review: a double click on an invoice that was still loading would have opened the PDF of the invoice before it.

## 2026-12-25 · M15-T14 Invoices read from PDFs on the command line · v0.74.0
- What: `invoices list`, `show` and `export` cover XML invoices and invoices read from PDFs and scans, with `--source` and `--needs-checking`. Amounts still to check are marked, counted beside the totals and never added. `fields confirm|correct|reject|undo` work on these invoices (`r12`) and name the document they changed. The Excel file has five more columns and a sheet with every value read.
- Files: `services/invoice_list.py`, `invoice_details.py`, `invoice_filters.py`, `invoice_sheet_layout.py`, `record_lookup.py`, `invoice_export.py`, `index/invoice_record_queries.py`, `domain/invoice_record.py`, `cli/commands/invoice_list_print.py`, `invoice_records_print.py`, `invoice_show.py`, `invoices_*.py`, `fields_cmd.py`, `docs/cli-json.md`, tests.
- Fixed in review: a PDF linked to its XML could not be opened by its path; a bare number in `fields` could answer another document. A page number past the largest row number no longer fails.
- Decisions: D-121.

## 2026-12-25 · M15-T35 Realistic gate invoices
- What: the 3 gate invoices that looked like no real invoice are replaced by realistic ones, one of them with two pages. New tests check on every draw that the required contents are printed and that every printed value has its truth. The first drafts were too close to existing layouts and were drawn again; by the review of the agent that drew them, each now differs from all 34 tuning and unseen families in at least 3 of 5 aspects.
- Files: `src/docsearch_testkit/invoice_gate.py`, `invoice_gate_more.py`, `invoice_gate_third.py`, tests.
- Not measured: the reader has not been run on the gate set; that happens in M15-T18. The targets are unchanged.
- Decisions: D-120.

## 2026-12-25 · M15-T33 Complete truth for the unseen and gate invoices
- What: an agent that had not read the reading rules compared every page of the unseen and gate invoices with its truth and added 28 printed values that were missing. A test now checks that every printed form, serial, date and currency is in the truth.
- Files: `src/docsearch_testkit/invoice_held_out_2.py`, `invoice_held_out_3.py`, tests.
- Measurements: unseen invoices, same rules: text precision 1.000, recall 0.909; scans precision 0.94, recall 0.78; no wrong sure value. All documents byte-identical.
- Decisions: D-120.

## 2026-12-25 · M15-T30 Wider invoice reading rules · v0.73.0
- What: the reader of invoices without XML understands many more layouts: form and serial under one label, amounts grouped by spaces, totals under column headings and in a summary by VAT rate, dates without "ngày" after their label, labels with their English form on the next line, a buyer without a heading of its own, and marks that OCR misreads. After the update the fields are read once more from the stored text; answers are kept.
- Files: `src/docsearch/fields/invoices/` (new: `summary.py`, `heading_date.py`, `party_names.py`, `party_codes.py`, `party_letterhead.py`, `dong_code.py`), `RULES_VERSION` 5, tests; the currency joined the truth of the realistic tuning layouts.
- Measurements: tuning invoices, text PDFs: precision 0.997, recall 0.997; scans: recall 0.924, precision of sure values 1.000; no wrong sure value. Fresh unseen layouts, measured once: all 24 invoices recognised, all look-alikes refused; text precision and recall 0.914, scans recall 0.80; the targets are not reached there yet.
- Decisions: D-120.

## 2026-12-25 · M15-T32 Realistic tuning layouts for invoices
- What: 12 new fictional invoice layouts modelled on how Vietnamese invoice programs print (labels without a colon or above the value, bilingual labels, a summary by VAT rate, amounts with spaces, long names, two pages, signature blocks), and 3 papers that only look like invoices. Every layout prints the contents each invoice must have, and never a value before its label. Three families of the first unseen set that no real invoice looks like no longer count for any target. The reader has not learned the new layouts yet (M15-T30).
- Files: `src/docsearch_testkit/invoice_layouts_real*.py`, `invoice_real_*.py`, `invoice_look_alikes_real.py`, `invoice_gen.py`, tests, skill `docsearch-test-data`.
- Measurements: the 232 other files compared are byte-identical.
- Decisions: D-114, D-115.

## 2026-12-25 · M15-T31 Fresh unseen invoice layouts
- What: 8 new fictional invoice layouts and look-alikes that no rule writer has seen, for an honest measurement of the invoice reader. They were drawn by an agent that had not read the reading rules. The first unseen set, whose errors had been looked at, is now tuning material; the reader has not learned it yet (M15-T30).
- Files: `src/docsearch_testkit/invoice_held_out*.py`, `invoice_layouts_third.py`, `invoice_layouts_fourth.py`, `invoice_gen.py`, tests, skill `docsearch-test-data`.
- Measurements: the 78 other files compared are byte-identical.
- Decisions: D-115, D-118.

## 2026-12-25 · M15-T29 Checks for invoices read from PDFs, and links for late scans · v0.71.0
- What: invoices read from PDFs and scans get the invoice checks their fields allow (tax codes, total, date, amount in words). A check speaks only when every value it needs is certain or confirmed; a total lower than subtotal plus VAT is not reported, as it can be a discount. The result follows every correction and its undo. A scan that gets its text after its XML was indexed is now linked to it. Nothing visible changes yet (M15-T14). After the update the fields are read once more; answers are kept.
- Files: migration 0016, `src/docsearch/invoices/checks/partial.py`, `services/invoice_record_checks.py`, `services/field_late_scans.py`, `index/record_flags.py`, `field_pass.py`, `field_answers.py`, tests.
- Measurements: list of 50,000 records with the "flagged only" filter included: 95 % of the requests under 0.09 s, limit 0.2 s.
- Decisions: D-085, D-118, D-119.

## 2026-12-25 · M15-T28 One invoice list over XML and PDF · v0.70.0
- What: one service gives the page, the count and the totals of all invoices, from XML and read from PDFs and scans. A PDF that is the same invoice as an XML is hidden, copies count once, and an amount that is not certain is "to check" instead of being added. Nothing visible changes yet (M15-T14). After the update the invoice and contract fields are read once more from the stored text; answers are kept.
- Files: migration 0015, `src/docsearch/index/invoice_list_*.py`, `pdf_invoice_rows.py`, `invoice_keys.py`, `domain/invoice_list.py`, `services/invoice_list.py`, tests. `invoice_repository.py` and `invoice_rows.py` split into smaller modules.
- Measurements: 25,000 XML and 25,000 PDF records: 95 % of the list requests (page and count) under 0.08 s, limit 0.2 s; totals under 0.2 s.
- Decisions: D-119.

## 2026-12-24 · M15-T27 Invoices without XML are read in the background · v0.69.0
- What: the background field pass now also reads invoices that have no XML. It opens such a file (read-only) for the word positions of at most three pages, with OCR for a scan; no database write waits for that, and a pause or stop takes effect after the current page. A PDF linked to an XML is not read. After the update the fields of all files are read once more from the stored text; answers are kept. The values are not in any list yet (M15-T28, M15-T14).
- Files: `src/docsearch/services/field_words.py`, `field_pass.py`, `field_pass_file.py`, `container.py`, `passage.py` (a value with a stored place is marked there), `index/field_pass_queries.py`, tests.
- Measurements: fictional tuning invoices through the real index: text invoices give the right number and total, scans the right total and no wrong sure value.
- Decisions: D-114, D-118.

## 2026-12-24 · M15-T13 Invoice reader · v0.68.0
- What: DocSearch can recognise an invoice that has no XML (text PDF or scan) and read its form, serial, number, date, seller, buyer, tax codes, subtotal, VAT, total, currency and amount in words, each with its page, place and certainty. Not switched on in the product yet (M15-T27). Labels are built from parts instead of short lists; four more tuning layouts.
- Files: `src/docsearch/fields/invoices/`, `fields/base.py` (word boxes for a reader), `fields/layout_labels.py`, `fields/matching.py` (faster, same answers), `src/docsearch_testkit/invoice_layouts_more.py`, tests.
- Measurements: 12 tuning layouts: text precision and recall 1.00; scans recall 0.92, no wrong sure value; look-alikes refused. Held-out layouts, seen by no rule writer: 8 of 16 invoices recognised, recall 0.16 (text) and 0.12 (scans), no wrong sure value.
- Decisions: D-114, D-115, D-118.

## 2026-12-24 · M15-T19 Synthetic invoices · v0.67.0
- What: a seeded set of fictional invoices without XML, drawn as real pages (text PDF and scans), each with its true values beside it: 8 tuning layouts with 5 wordings, 4 held-out and 4 gate layouts, and papers that are not invoices (receipt, delivery note, quotation, payment request). The invoice reader (M15-T13) is written against the tuning layouts only; the guard test catches any use of the others. Command: `python -m docsearch_testkit invoice-pdfs`.
- Files: `src/docsearch_testkit/invoice_*.py`, `scan_copy.py` (shared with the contract set, same bytes), `field_truth.py`, `__main__.py`, skill `docsearch-test-data`, tests.
- Decisions: D-114, D-115.

## 2026-12-24 · M15-T12 Word boxes with confidence, and a layout helper · v0.66.0
- What: a word box can carry the confidence of the OCR engine. A new helper turns the word boxes of a page into lines and cells and finds the value beside or below a label: pages with two columns, boxed tables, bilingual labels, several labels on one line, and scans skewed by up to 2 degrees. No reader uses it yet (M15-T13) and the preview is unchanged.
- Files: `src/docsearch/fields/layout.py`, `layout_labels.py`, `finders/labels.py` (shared parts made public), `domain/preview.py`, `ocr/tesseract_engine.py`, tests.
- Measurements: on one fictional invoice page read with real OCR (level, 1.5 and 2 degrees, with and without boxes) all 12 labelled values were right each time.
- Decisions: D-114.

## 2026-12-24 · M15-T26 The page beside the contract · v0.65.0
- What: choosing a field on the Contracts screen shows its page on the right with the value marked; without a mark or a page the pane says why. The focus stays on the field list, so answers by key go on while pages load. While the pane is open the list hides Currency, Ends and Copies (the detail shows them), so the parties stay readable. The page drawing is now shared with the Search preview, where the current match in a text page is clearly visible again (a pale selection colour covered it).
- Files: `src/docsearch/gui/widgets/page_canvas.py`, `gui/viewmodels/passage_vm.py`, `gui/views/passage_pane.py`, `contracts_page.py`, `contract_table.py`, `preview.py`, screenshot skill (contract pictures in `shot_contracts.py`), tests.
- Measurements: on fictional contracts 34 of 34 passages marked on clean scans read with real OCR, and 34 of 34 in the original layout made by Word.
- Decisions: D-061, D-067, D-114.

## 2026-12-24 · M15-T24 Find the passage on the page · v0.64.0
- What: a service shows the page a read value came from with exactly that passage marked, for text PDFs, scans (word boxes from OCR on demand) and Word files (in the original layout, or as text without Word). When the same text stands more than once, the stored position decides which one; when the page cannot say which one is meant, nothing is marked. No screen yet (M15-T26). The search preview and the new service share their OCR box cache and Word layout.
- Files: `src/docsearch/services/passage.py`, `passage_words.py`, `preview_render.py`, `preview.py`, `preview_words.py`, `container.py`, tests.
- Measurements: 390 of 390 passages of the synthetic tuning contracts marked (PDF, Word as text), none with other text under the mark. Not measured: real OCR, and the original layout with Word itself.
- Decisions: D-061, D-067, D-114.

## 2026-12-24 · M15-T25 Tax code joined with the next line · v0.63.1
- What: a tax code that is complete on its line is read from that line alone. Before, an address starting with a number on the next line was joined to it: the result was a false branch code, a false personal ID or no tax code. A code cut at the line end is still read. Known limit: a branch code cut exactly after its tenth digit is read as the ten-digit code. The rules version is now 3, so the fields of every file are read again once; answers are kept unless the value they were about changed.
- Files: `src/docsearch/fields/finders/codes.py`, `src/docsearch/fields/base.py`, tests.
- Decisions: D-114, D-116.

## 2026-12-24 · M15-T23 Contracts page · v0.63.0
- What: the Invoices tab has a switch Invoices | Contracts. Contracts shows filters, the list, totals per currency, paging, the Excel export and the chosen contract with every field, how sure it is, the page, the passage as written and the reasons. Confirm, Correct, Reject and Undo stay in view below the fields and work by mouse and by keyboard (C, E, R, U); a refused correction keeps the typed text. The totals line now says how many contracts have a value to check. The screenshot skill shows the new page.
- Files: `src/docsearch/gui/views/contract*.py`, `documents_page.py`, `filter_fields.py`, `main_window.py`, both text catalogs, `docsearch-gui-screenshot`, tests.
- Decisions: D-103, D-114, D-117.

## 2026-12-24 · M15-T11 Contracts view models · v0.62.0
- What: everything the contracts screen needs, without the screen itself: filters, one page of the list, totals, copies, one contract with the state of every field, confirm / correct / reject / undo, open and export. Rows, order, totals and export are compared with the command line in a test. A refused answer has a stable code, so the app can show its own Vietnamese or English text; the command prints the same messages as before.
- Files: `src/docsearch/gui/viewmodels/contract*.py`, `typed_filters.py`, `src/docsearch/common/errors.py`, `src/docsearch/services/field_answers.py`, `field_values.py`, both text catalogs, tests.
- Decisions: D-114, D-116, D-117.

## 2026-12-24 · M15-T22 Copies of a contract count once · v0.61.0
- What: the same contract saved as a Word file and as a signed scan counts once in the totals. Files are copies when the contract number, all parties, the value and the currency match, or when their content is the same. Every file stays in the list with its number of copies; `contracts show`, the JSON output and the Excel export show them too. A corrected value joins or splits copies at once. After the update the fields of every file are read again once; answers are kept.
- Files: `src/docsearch/index/copy_keys.py`, `copy_queries.py`, `field_record_params.py`, migration `0014_contract_copies.sql`, contract service, export and command, `docs/cli-json.md`, tests.
- Decisions: D-117.

## 2026-12-24 · M15-T10 Confirm, correct, reject, undo · v0.60.0
- What: `docsearch fields confirm|correct|reject|undo` answers a value DocSearch read. The answer is stored beside the read value with its time, checked by the type of the field, used at once by lists, totals and the export, kept through a new index run and newer rules, and dropped when the content of the file changes. An answer about a party applies only to the value the person saw, so it cannot land on the other party. A value DocSearch did not read cannot be added yet. The contract reader splits each line once instead of once per label and takes about a third of the time, with the same matches; its speed test counts computing time (limit unchanged, 2 s for 40 pages).
- Files: `src/docsearch/services/field_answers.py`, `field_values.py`, `src/docsearch/text/typed_values.py` (moved from `accuracy/`), `src/docsearch/cli/commands/fields_cmd.py`, `src/docsearch/index/field_answers.py`, `docs/cli-json.md`, tests.
- Decisions: D-114, D-116.

## 2026-12-24 · M15-T09 Contract service and command · v0.59.0
- What: `docsearch contracts list|show|export` lists the contracts that were read, with filters (party, tax code, value, signing date, end date, currency, needs checking), five orders and totals per currency that hold settled values only; shows every field with its page and level; writes an Excel file with a Contracts and a Fields sheet. JSON output is documented and tested against the page. Helpers shared with the invoice command moved to one place. Found in the review: an impossible ID or `--offset` ended in a raw error, also in `invoices`; both now give a plain usage error.
- Files: `src/docsearch/services/contracts.py`, `contract_export.py`, `sheet_rows.py`, `index_reads.py`, `src/docsearch/domain/contract_query.py`, `src/docsearch/cli/commands/contracts_*.py`, `filter_values.py`, `invoices_cmd.py`, `docs/cli-json.md`, tests.
- Decisions: D-114, D-083.

## 2026-12-24 · M15-T20 Wider contract layouts and rules · v0.58.0
- What: eleven more fictional contract families and three look-alikes, and wider reading rules: English and bilingual titles, party roles and dates, more labels, lists inside payment terms, amounts with a VAT remark. "Thỏa thuận" counts as a contract only with two parties and one more sign. The review stopped five wrong readings: a slashed date in an English contract with Vietnamese names is no longer sure, a price per month is no contract value, payment terms end before the next numbered clause, English papers about a contract (notices, minutes) are refused, and more English roles are known. The check tool names the failed parts in its last line.
- Files: `src/docsearch/fields/`, `src/docsearch_testkit/contract_wide_*.py`, `.claude/skills/docsearch-phase/scripts/parallel_check.py`, tests.
- Measurements: tuning layouts: recall 1.00 for text and Word, 0.94 for scans, no wrong sure value. Held-out layouts, measured once after the change: recall 0.21 for text and Word (0.15 before), 0.10 for scans (unchanged); 3 of 26 sure values wrong; 5 of 9 documents recognised. The gate target (0.85) is far from met on them. 32 of 70 real files are called contracts, as before.
- Decisions: D-115.

## 2026-12-24 · M15-T21 Gate set of contract layouts
- What: five new fictional contract families and two look-alikes, written without knowledge of the reading rules and left out of the normal set (`contracts --gate`). They are measured only at the milestone gate; the guard test keeps them out of rules, rule tests and accuracy tests. The check tool can run single parts again (`--only`).
- Files: `src/docsearch_testkit/contract_gate*.py`, `src/docsearch_testkit/contract_gen.py`, `.claude/skills/docsearch-phase/scripts/parallel_check.py`, `docs/dev-guide.md`, tests.
- Decisions: D-115.

## 2026-12-23 · M15-T08 Contract reader · v0.57.0
- What: the first document reader. It reads title, number, signing date, parties with tax codes, value and currency, start and end dates, duration and payment terms of a contract, and the main contract's number of an appendix, each with its page, passage and a level. Tuning layouts: recall 1.00 for text and Word, 0.96 for scans, no wrong sure value. Layouts held out from rule writing: recall 0.15 (scans 0.10) and 3 of 18 sure values wrong, so wider layouts and rules follow in M15-T20. The check tool runs the program-start test without other load.
- Files: `src/docsearch/fields/contracts/`, `src/docsearch/fields/matching.py`, `src/docsearch/domain/document_lists.py`, `src/docsearch/services/container.py`, `src/docsearch_testkit/contract_tuning.py`, `.claude/skills/docsearch-phase/scripts/parallel_check.py`, tests.
- Decisions: D-114, D-115.

## 2026-12-23 · M15-T07 Field pass in the background indexer · v0.56.0
- What: a third step after scanning and OCR reads document fields from the stored text, one file per transaction, at most 40 pages each. It stops with the indexer or when OCR is paused and resumes without repeats; a failed read is noted by reason and leaves the file searchable. Answers are kept while a removed file's text is kept, and while a folder is offline. The `index` command runs the step too. No reader is registered yet, so nothing changes for users. The brief template now runs the import-rule tests.
- Files: `src/docsearch/services/field_pass*.py`, `src/docsearch/services/daemon*.py`, `src/docsearch/index/field_pass_queries.py`, `src/docsearch/index/field_answers.py`, `src/docsearch/cli/commands/index_cmd.py`, `docs/architecture.md`, `.claude/skills/docsearch-phase/brief-template.md`, tests.
- Decisions: D-114.

## 2026-12-23 · M15-T06 Tables for records, fields and answers · v0.55.0
- What: migration 0013 with one record per file, its fields as read, the parties, people's answers kept by content hash together with the value they saw, and a note of which files were read with which rules. Lists, filters and exact totals per currency; a total counts an amount only when the amount and its currency are settled. An amount that cannot be summed exactly keeps its record and stays out of totals.
- Files: `src/docsearch/index/field_*.py`, `src/docsearch/index/migrations/0013_document_fields.sql`, `src/docsearch/domain/document_lists.py`, `docs/architecture.md`, tests.
- Decisions: D-114.

## 2026-12-23 · M15-T05 Value finders and certainty · v0.54.0
- What: finders for dates, amounts, amounts in words, tax codes, document numbers and parties, each with its exact position and its doubts, and the rule that decides `sure` or `check` (any doubt, a competing value or an unconfirmed scan gives `check`). Two review rounds after counts on real files: ordinary words with "đồng" are no money, names above address lines and in table layouts are read, very long lines stay fast. The combined XML + PDF invoice list moved from M15-T06 to M15-T13.
- Files: `src/docsearch/fields/finders/`, `src/docsearch/fields/certainty.py`, `src/docsearch/text/numbers.py` (moved out of `finance.py`), tests.
- Decisions: D-114.

## 2026-12-23 · M15-T04 Reader plugins and document type · v0.53.0
- What: new package `fields` with a registry of document readers (two claims on one document give no record) and the decision whether a document is a contract, made from its title and supporting signs, tolerant of lost accents and OCR errors, "no" when in doubt. One review round: the title search now skips scan specks, misread headers and letterheads. On 70 real files 32 are called contracts (5 before that round); whether each is right is not checked by a person yet.
- Files: `src/docsearch/fields/`, `tests/unit/fields/`, `pyproject.toml` (layer contract), `tests/test_architecture.py`, `docs/architecture.md`.
- Decisions: D-114.

## 2026-12-23 · M15-T03 Field accuracy harness
- What: precision and recall of read fields and document types per field, level, source and group (tuning, held-out and real results are never merged), a Markdown + JSON report with counts only, and an Excel sheet on which real documents are checked by hand. One review round: control characters in real text no longer stop the sheet, and it has dropdowns and a fixed header row.
- Files: `src/docsearch/accuracy/field_*.py`, `tests/accuracy/test_field_*.py`, `docs/dev-guide.md`.
- Decisions: D-114.

## 2026-12-23 · M15-T02 Synthetic contracts and look-alikes
- What: `python -m docsearch_testkit contracts` writes fictional contracts (8 families, 3 held out) and look-alikes that are not contracts (6 families, 2 held out) as PDF, Word and scans, each with its expected fields. A guard test fails when a rule or a rule test names a held-out family. One review round made the documents more realistic (party blocks, article headings, full-length look-alikes).
- Files: `src/docsearch_testkit/contract_*.py`, `look_alikes.py`, `field_truth.py`, tests in `tests/unit/testkit/`; skill `docsearch-test-data`.
- Decisions: D-114.

## 2026-12-23 · M15-T01 Field and record model · v0.52.0
- What: domain objects for fields read from contracts and from invoices without XML: value, place on the page, level (sure / check), a person's answer kept beside the read value, and one record per file for every document type. Invoice test layouts split off M15-T02 into the new M15-T19.
- Files: `src/docsearch/domain/document_fields.py`, `tests/unit/domain/test_document_fields.py`.
- Decisions: D-114.

## 2026-12-23 · M15 planned: contract and invoice fields
- What: detailed plan with 18 tasks and a gate; contracts before invoices, because the real samples are mostly contracts. M13 is now shown as in progress in the status tables.
- Files: `docs/plan/M15-document-fields.md`, `docs/plan/README.md`, `docs/roadmap.md`, `docs/decisions.md`.
- Decisions: D-114.

## 2026-12-23 · Tests no longer disturb each other in any order

- The four picture-tool tests that open the real app run it in a process of its own, `test_shot_app` puts fonts and style back, and the timers of windows a GUI test leaves behind are stopped. Before, a leftover window could open the index of a later test, and its fonts broke pixel tests. No app code changed.
- Files: `tests/gui/leftover_timers.py`, `tests/gui/conftest.py`, `docsearch-gui-screenshot/tests`.

## 2026-12-23 · Sharp preview in a narrow pane · v0.51.5

- At 100 % scaling the preview pane is often narrower than 900 pixels; the page was still drawn 900 wide and squeezed, so letters were uneven. It is now drawn at twice the width of the pane and shown at half, which is even and also sharper when zoomed in.
- Files: `gui/viewmodels/preview_vm.py`, `gui/widgets/page_view.py`, `tests/gui/test_preview_sharpness.py`, `docs/img/gui/guide-search*.png`.
- Decisions: D-113.

## 2026-12-23 · New user-guide pictures

- The four pictures of each user guide (Search, Overview, Invoices, Log) show the fictional office archive of the README instead of the test corpus, and the example numbers in the text match them.
- Files: `docs/img/gui/guide-*`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `docsearch-gui-screenshot` (`guide_shots.py` new, `showcase_stage.py`, test).
- Decisions: D-112.

## 2026-12-23 · Only one background indexer · v0.51.4

- Two app windows opened within a few seconds each started an indexer, and both kept checking the folders until they were stopped; with a new index one of them crashed. An indexer now takes a lock first, and a second one ends at once without touching anything.
- `services/daemon.py` was too long and is split up; behaviour and imports are the same.
- Files: `platform/instance_lock.py` (new), `services/daemon.py`, `services/daemon_{state,protocols,parts}.py` (new), `tests/integration/test_one_indexer.py`, `tests/unit/test_daemon_instance.py`.
- Decisions: D-111.

## 2026-12-23 · No OCR workers left behind · v0.51.3

- When the background indexer was ended by force (a stop that took over ten seconds, a crash), its OCR workers kept running, used the processor and kept the index file open. They now notice it and exit: at once when idle, after the page in progress otherwise, and after ten seconds at the latest. A page whose text nobody could receive is read again later instead of being marked as done.
- Files: `jobs/parent_watch.py` (new), `jobs/worker_proc.py`, `tests/integration/test_worker_orphans.py`, `parallel_check.py`.
- Decisions: D-110.

## 2026-12-23 · Sharp preview on scaled screens · v0.51.2

- The preview page was always rendered 900 pixels wide and then stretched, so its text was uneven at 125 %, 150 % and 200 % scaling. It is now rendered at the size it is shown at.
- Files: `gui/viewmodels/preview_vm.py`, `gui/widgets/page_view.py`, `gui/widgets/preview.py`, `tests/gui/test_preview_sharpness.py`, `docs/img/gui/readme-*`.
- Measurements (render of one page, 900 → 1050 → 2400 px): text page 25 → 33 → 154 ms; scanned page 0.25 → 0.34 → 1.1 s.
- Decisions: D-109.

## 2026-12-23 · No false "No matches." while typing · v0.51.1

- The Search tab said "No matches." as soon as text was typed, before Enter started a search. The message now shows only after a search that found nothing, and goes away when the text is changed.
- Files: `gui/views/search_messages.py`, `tests/gui/test_search_messages.py`, `docs/img/gui/readme-demo.gif`.

## 2026-12-23 · New README pictures and demo GIFs

- The README and features pictures and both demo GIFs show a small fictional office archive (contracts, reports, a signed scan read by OCR) instead of the test corpus, at a higher resolution.
- Files: `docs/img/gui/readme-*`, `docsearch-gui-screenshot` (`readme_shots.py`, `showcase_text.py`, `showcase_docs.py`, `showcase_stage.py`, `demo_gif.py`, `mcp_demo_gif.py`, tests), `README.md`, `CLAUDE.md`.
- Decisions: D-108.

## 2026-12-23 · M14-T22 Gate: office-first UI

- M14 closed. Every gate criterion was measured and passes, except that some protected tests were edited; the owner accepted those edits.
- Measurements: 7,102 tests pass; 252 screenshots at three scalings, two themes and two languages; an M13 index and config load unchanged; invoice list p95 0.161–0.167 s (budget 0.2 s).
- Not done: the optional usability check with office users.
- Decisions: D-107.

## 2026-12-23 · M14-T26 No Searches column, wider preview · v0.51.0

- The Search tab has no "Searches" column any more; the preview takes its place (about 60 % of the row at 1366x768). Column widths saved before are kept.
- The ▾ menu beside the search box now does all the column did: all 20 recent searches, saved searches with rename and delete, and "Delete a recent search". It can be opened with the keyboard. A failed save, rename, delete or rerun shows a message box.
- The guides, pictures and demo GIF show the new layout. The screenshot tools never preview a generated e-invoice: those carry tax codes with a correct check digit, which must not be in a public picture.
- `test_menu_marks.py` uses the app's own fonts; before, it failed when another test had loaded them first.
- Decisions: D-106.

## 2026-12-22 · M14-T21 Docs and README demo · v0.50.2

- Both user guides describe the app as it is now: the four tabs, the type buttons, the folder list, the preview buttons and its two highlight colours, the bottom line, the Settings parts and the keyboard steps. Corrected: a search finds the exact phrase by default.
- New pictures in the guides and the README, and a new demo GIF with the app's own fonts.
- English counts of one read "1 file", "Found 1 page"; the tooltips of the Advanced panel use the current option names.
- `parallel_check.py` runs the tests with real OCR workers last and alone: on a full CPU those low-priority workers starved and missed time limits (reproduced).

## 2026-12-22 · M14-T20 Screenshot review at three scalings and two themes · v0.50.1

- Round chips, pills and status dot; drop-down lists, date boxes and number boxes in the app's own style; ticks in checked boxes; one arrow on menu buttons; the preview toolbar no longer cuts off its main button (D-105).
- The setup window has a light line above its buttons instead of a black one. In a narrow preview, "Copy text" moves into the ⋯ menu.
- The Cancel button of the AI warnings is translated.
- Screenshots use the app's fonts and can be taken at 100, 125 and 150 % in both themes with one command (`shot_matrix.py`).
- New `parallel_check.py`: every step of `check.ps1`, with the tests in parallel.

## 2026-12-22 · M14-T19 Plain words and a feature-map test · v0.50.0

- The app no longer uses words such as index, indexer or MCP outside the texts for IT staff, in both languages: for example "No files read yet" and "Reading has stopped". The Settings section for AI agents is now called "Connected AI apps" in English too. The AI warnings are unchanged, word for word (D-086).
- The messages an AI app gets when it has no access name the section by its new name.
- A test finds every action of the feature map in the window by its object name; another keeps technical words out of the texts.

## 2026-12-22 · M14-T25 Fewer controls: Group by file, Start and Details · v0.49.0

- The app always groups results by file; the switch in the Advanced panel is gone. The command line keeps `--no-group`, and old config files still load.
- The footer menu holds only Update now. Resume starts a stopped indexer, and a click on the status text opens the Overview with the list of problems.

## 2026-12-22 · M14-T24 Removing a folder removes its documents from search · v0.48.0

- Removing a watched folder (Overview, Settings, or the new `docsearch config remove-folder PATH`) takes its documents out of search, counts and lists. The files on the disk are not touched; adding the folder again reads it again (D-104).
- Folders with similar names, a watched folder inside the removed one and searchable copies still in use are kept. A disconnected drive, a run without the folder or a failed save removes nothing.
- An interrupted removal finishes at the next update. Removals made one after another do not cancel each other.

## 2026-12-22 · M14-T18 First-run setup in three steps · v0.47.0

- The setup window asks for the language (two cards), then the folders (Documents and Desktop as tick boxes, or any other folder), then starts. Nothing is ticked in advance. Finishing saves the folders and the language together; Cancel saves nothing. It can be used with the keyboard only.
- Its Back, Next and Cancel buttons are translated; they were always in English.
- Fixed: the app started in Vietnamese even when English was saved in Settings.
- Screenshot skill: one shot per setup page.

## 2026-12-22 · M14-T17 AI apps: status banner, one card per app, recent activity · v0.46.0

- The AI agents section shows a banner (green "100 % offline" when access is off, amber when on) and one card per app with two switches: file details, and document text. The warnings before giving access are unchanged. A waiting app can be declined; revoking asks first.
- **Recent activity** lists the last 200 tool calls: time, app, tool, allowed or blocked. Queries, arguments, results and document text are never stored. `docsearch mcp clients --activity` prints the same list (also with `--json`).
- Taking text access away can no longer give access back to an app that was revoked in the meantime.
- The index gets schema version 12 (`agent_activity`); existing indexes are updated when opened, without reading files again.

## 2026-12-22 · M14-T16 Settings in five sections, theme choice in the app · v0.45.0

- The Settings tab has five sections: General, Folders and schedule, Scans, AI agents, For IT staff. Every setting is kept and saved as before; the Advanced section is gone.
- New **Colour theme** choice: Follow Windows, Light or Dark. It changes on Save, without a restart.
- **For IT staff** holds command-line examples, the log folder, Save for support, memory and processor use (moved from the Overview), and Rebuild / Delete index.
- The settings view model is split into small modules without a change in behaviour.
- Screenshot skill: one shot per Settings section replaces the two dialog shots.
- Tests: the desktop tests use a clipboard of their own; they no longer overwrite the real one or fail when another program holds it.

## 2026-12-22 · M14-T15 Overview: needs attention, history and log; no Activity tab · v0.44.0

- The Activity tab is gone. **Needs attention** on the Overview lists the unread files (reasons with counts, ten rows a page, Retry, Retry all) and has a new **Open folder** button per file. File names stay readable in long paths, and the full path is a tooltip.
- **History** shows what is read now, the queue, memory and processor use, and the past runs. **View log** opens the log in its own window, also when nothing is indexed yet.
- The Problems card, the footer's Details and the tray notification open the Overview at **Needs attention**. Nothing is read while the Overview or the log window is hidden.
- The top bar has four tabs: Search, Invoices, Overview, Settings.
- Screenshot skill: the Activity shots became `overview-lower` and `log-window`.

## 2026-12-22 · M14-T14 Overview: summary, folders and scanned pages · v0.43.0

- The Overview is one centred page (960 px at most): the night summary, four plain number cards, the file states as a line of text, and new cards. The donut and bar charts are gone (owner decision, D-103); their numbers stay as text.
- **Watched folders** card: each folder with its number of files, the time of the last full check and whether it can be reached; add, scan again, open and remove (second click confirms). Extract archives moved into the card's `⋯` menu. Add and remove save through the same path as Settings.
- **Scanned pages** card: progress, speed, time left, Pause / Resume. While the indexer is stopped the card says so, and Resume starts it.
- The index now records when each folder was last checked to the end (`roots.last_seen`, no schema change). An offline folder keeps its older time.
- Removing a folder only stops watching it: its documents stay in the index until a rebuild, as before. The button's tooltip and the user guides now say so.
- Tests: the shared `qtbot` holds added widgets until they are closed. Without it Python could delete a page while it was being painted, which crashed the test run (test setup only, not the app).

## 2026-12-22 · M14-T13 Invoices tab restyle · v0.42.0
- What: the Invoices tab uses the shared look: the filters sit in a card with a chip for more filters, the list and the detail tables have no gridlines but a thin line under each row, and the invoice detail is split into cards. The first card shows the title, a pill (no problems, or how many), seller and buyer, and the buttons, so **Open PDF** is visible without scrolling. Texts, data, filters and export are unchanged.
- Files: `gui/views/invoice_layout.py`, `gui/widgets/plain_table.py`, `gui/theme/stylesheet_tables.py` (new); `gui/views/{invoices_page,invoice_detail,invoice_filter_panel,invoice_table}.py`; `invoices_page.py` is back under 300 lines.
- Measurements: all steps of check.ps1 passed, run as parallel shards; no fix round; invoice parity tests unchanged; the tool-button frame test of M14-T12 no longer depends on the font.
- Decisions: D-103 (M14-T13 scope).

## 2026-12-22 · M14-T12 Keyboard loop and global shortcut · v0.41.0
- What: search works without the mouse: the global shortcut shows the window with the query selected, Enter searches and moves to the first result when the results arrive, ↑/↓ walk the list, Enter opens at the page, F3 / Shift+F3 (Enter / Shift+Enter in the preview) move between matches, Esc goes back, clears, then hides the window to the tray. The shortcut can be changed or cleared in Settings and applies at once; a taken one is reported once and the previous one restored. Every control shows a focus ring in light and dark; Tab follows box, filters, results, preview. Fixed: a crash in Qt when the theme is applied while the first-run wizard object is still alive (the intermittent abort of the GUI suite).
- Files: `common/hotkey_text.py`, `config/hotkey_setting.py`, `gui/{tray_hotkey,tray_protocols}.py`, `gui/views/search_keys.py`, `gui/theme/stylesheet_focus.py` (new); `platform/hotkey.py`, `gui/{tray,app}.py`, `gui/views/{search_page,search_page_layout,settings_general}.py`, `gui/widgets/preview.py`, config, i18n, user guides.
- Measurements: all steps of check.ps1 passed, run as parallel shards; two fix rounds plus a tool-button frame fix found in the screenshots; one compat test lists the new key (`test_m13_data_loads.py`). Known flaky test, not from this task: `test_worker_crash_log.py` stops waiting too early when the worker dies between its poll and its alive check (seen once in four full runs, reproduced by delaying `progress()`).
- Decisions: D-103 (M14-T12 scope).

## 2026-12-21 · M14-T11 Preview toolbar and two-colour highlights · v0.40.0
- What: the preview has a toolbar: file name and page, page group (‹ Trang 2 / 24 › through the matching pages), match group (‹ khớp 1/5 ›), the primary **Mở tại trang này**, **Mở thư mục**, **Sao chép chữ** and a `⋯` menu (copy path, print, make a searchable copy); the actions work on the page shown. Highlights are amber for the text as typed and blue for matches found only after normalization, the current match with a thicker border. Copying shows a toast. The collapsed folder pane is now a slim strip.
- Files: `gui/views/preview_toolbar.py`, `gui/widgets/{preview_marks,page_view,preview}.py`, `gui/viewmodels/preview_vm.py` (`hit`, `next_page`, `previous_page`), `gui/views/{folder_pane,search_page}.py`, i18n.
- Measurements: check.ps1 OK; three fix rounds (window width, window height, clipped texts at 1366 px); one old test helper changed by locator only (`test_preview_widget.py`).
- Decisions: D-103 (colours, toolbar rows, folder strip).

## 2026-12-21 · M14-T10 Result cards with page chips · v0.39.0
- What: a file row is now a card: badge, name, "Tìm thấy N trang", short folder label (`· OCR` for OCR text), a row of page chips (`Trang 2`, up to eight, then `+N`) and the best snippet. The chip of the page shown in the preview is filled; clicking a chip selects the file and jumps the preview to that page. The card height follows the font size.
- Files: `gui/widgets/{chip_layout,card_paint}.py` (new), `grouped_delegate.py`, `result_delegate.py`, `result_list_view.py`, `gui/views/search_page.py`, `gui/viewmodels/preview_vm.py` (`unit`), i18n.
- Measurements: check.ps1 OK; card tested at 100/125/150 % with no painting outside the row.
- Decisions: D-103 (per-page match count deferred).

## 2026-12-21 · M14-T09 Folder pane and short folder labels · v0.38.0
- What: collapsible left pane with the watched folders and lazily listed subfolders; ticking one sets the existing folder filter (one at a time, same results as CLI `--folder`); optional display names per watched folder (Rename / Reset in the pane); result rows show the folder relative to its watched folder, full path in the tooltip; pane state and widths remembered.
- Files: `domain/folder_label.py`, `services/folder_tree.py`, `gui/viewmodels/folder_pane_vm.py`, `gui/views/{folder_pane,folder_pane_tree,search_page_layout}.py`, config (`folder_names`, `folder_pane_open`, `cards_sizes`), delegates, i18n; `search_page.py` and `container.py` split under 300 lines.
- Measurements: check.ps1 OK (one earlier full run hit the known intermittent Qt abort); one compat test changed by locator only.
- Decisions: D-103 (one folder at a time).

## 2026-12-21 · M14-T08 Search header: box, chips, options, strip, empty state · v0.37.0
- What: search box with 🔍, ✕ clear and Enter keycap; recent/saved history menu (run, rename, delete); type chips All / PDF / Word / Excel with counts; "Thêm tùy chọn ▾" chip folding the Advanced panel; "Searching for" strip from the search explanation; empty state with recent searches and three tips; Save search and Export to Excel moved into a `⋯` menu in the results header. Excel files can now be filtered by type in the app (the type filter used to pass only pdf/docx/doc).
- Files: `gui/views/{search_header,empty_state}.py`, `gui/viewmodels/{type_counts,search_strip}.py`, `gui/widgets/results_menu.py`, search page, filter bar, view models, i18n, `docs/user-guide.vi.md` (two labels).
- Measurements: check.ps1 OK (4986 + 1195 GUI tests); one old test changed by locator only.
- Decisions: D-103 (Scanned/OCR chip deferred; Group by file kept).

## 2026-12-20 · M14-T07 Search explanation and match kinds · v0.36.0
- What: `SearchExplanation` (words, accent-less forms, amounts, dates, codes, OCR-typo words) and `MatchKind` (exact / normalized) per highlight. `docsearch search` prints one "Searching for" line; `--json` gains `query.explanation` and `hits[].highlight_kinds`; MCP `search_documents` gains `explanation` (text access only) and snippet `kinds`. Results and order unchanged. Oversized modules split with re-exports.
- Files: `domain/search_explain.py`, `search/explain.py`, `text/query_pieces.py`, `services/search*.py`, `services/preview*.py`, `cli/commands/search_{json,runs,print,flat,browse}.py`, `agent_tools/{search_tool,shaping}.py`, `docs/cli-json.md`.
- Measurements: check.ps1 OK (4964 + 1166 GUI tests); no old test edited.
- Decisions: D-103 (explanation placed inside `query`, kinds always listed in JSON).

## 2026-12-18 · M14-T06 Slim status footer · v0.35.0
- What: footer is a status dot, one plain sentence (click opens Overview), one Pause/Resume/Start ghost button, a hotkey hint and the version link; Start, Update now and Details moved into a `⋯` menu (kept until the owner confirms the D-103 drops); the incomplete-index banner can be dismissed. Footer state is a pure table (`footer_state`). `search_vm.py` and `search_page.py` split under 300 lines (behaviour unchanged). Stopped-indexer sentence now says Resume.
- Files: gui/widgets/{status_bar,footer_menu}.py, gui/viewmodels/{footer_state,search_read,search_run,search_summary,search_vm}.py, gui/views/{window_footer,incomplete_banner,search_messages,search_page,main_window}.py, i18n, tests.
- Decisions: none. Hotkey hint shows the registered Ctrl+Alt+F (no setting exists). Five footer tests changed locators; two Start-button assertions dropped because the button left the footer.

## 2026-12-18 · M14-T05 Top bar, four tabs and the Settings tab · v0.34.0
- What: 48 px top bar (name, tabs Search · Invoices · Overview · Settings, Offline pill, live VI | EN toggle, `?`, agent badge); Settings is now a tab (rebuilt from the config on every show, Save / Revert); Ctrl+1…4 open the four tabs; Overview button and agent badge open the Settings tab. Activity tab stays until M14-T15. `settings.py` split into panel, sections, general, advanced, page; `SettingsDialog` kept as a thin wrapper.
- Files: gui/views/{top_bar,main_window,settings,settings_panel,settings_page,settings_sections,settings_general,settings_advanced,window_tabs}.py, gui/widgets/lang_toggle.py, gui/app.py, i18n/{vi,en}.toml, tests.
- Decisions: none. Locator-only test edits listed in the progress file; one assertion changed by plan (Overview no longer the first tab). F1 is not bound, so the `?` tooltip stays "User guide".

## 2026-12-18 · M14-T04 Shared widgets: buttons, chips, keycaps, pills, toasts, tooltips · v0.33.0
- What: reusable widgets that only set theme properties (no styles of their own): `ActionButton` (primary, secondary, ghost, danger) and `ConfirmButton` (two clicks, times out, Esc disarms), `FilterChip`/`ChipGroup` with counts, `PageChip`, `Keycap`, `StatusPill` (never under 24 px), a non-blocking bottom-right `Toast` (2.5 s, replaces instead of stacking), and `icon_buttons_without_tooltip` for the per-screen tooltip tests. Not wired into screens yet.
- Files: `src/docsearch/gui/widgets/{buttons,chips,keycap,pill,polish,toast,tooltips}.py`, `tests/gui/test_widgets_*.py`, `tests/gui/conftest.py`.
- Measurements: check.ps1 OK; the GUI suite crashed in about half of the runs with the new tests (Qt abort while a thread-pool job of an earlier test was still reading saved searches); an autouse fixture now drains the pool after every test, and three full runs were clean.
- Decisions: none.

## 2026-12-18 · M14-T03 Dark theme and theme setting · v0.32.0
- What: dark tokens (plan §2.2), setting `theme = system | light | dark` (default `system`, old configs load unchanged), `platform/app_mode.py` reads the Windows app mode, and a `ThemeController` restyles a running app (palette, font, stylesheet, custom-painted widgets) without a restart. `TOKENS` now always reads the active theme, so existing screens follow it. Colours that were cached at import (result rows, log severity, preview highlights) are read at paint time. Light `muted` darkened to `#5A6A80` so every text token meets 4.5:1 in both themes (disabled text is exempt). `config/loader.py` was split (`validation.py`, `render.py`) with no behaviour change. The screenshot skill's `--dark` run now shows the real dark theme.
- Files: `src/docsearch/gui/theme/` (dark, controller, apply, tokens), `src/docsearch/platform/app_mode.py`, `src/docsearch/config/`, `src/docsearch/gui/widgets/` (row_paint, result_delegate, grouped_delegate, preview), `src/docsearch/gui/views/log_table.py`, `.claude/skills/docsearch-gui-screenshot/`.
- Measurements: check.ps1 OK; one fix round. Tray icon colours stay cached (same in both themes). The Settings control for the theme comes with the Settings tab task.
- Decisions: none new (D-103: D-068 now means "the chosen theme's palette").

## 2026-12-18 · M14-T02 Light tokens and type scale · v0.31.0
- What: the M8 palette is replaced by the plan's light tokens (canvas, surfaces, borders, text, cobalt accent, highlight and status colours); type scale, 4 px spacing grid and radii are tokens; the stylesheet gains button variants (primary, secondary, ghost, danger), chips, page chips, keycaps, status pills and a 2 px focus ring. The app uses Be Vietnam Pro and Inter through `apply_theme_fonts` and falls back to Segoe UI. `stylesheet.py` was split (`stylesheet_controls.py`, `families.py`) with no behaviour change.
- Files: `src/docsearch/gui/theme/` (tokens, stylesheet, stylesheet_controls, families, fonts, __init__), `src/docsearch/gui/app.py`, `tests/gui/test_theme_light.py`.
- Measurements: check.ps1 OK; every control kind fits the stacked-diacritic sample `Ệ ổ ữ ậ ặ`. Buttons render about 38 px high (token 34); to be tuned when screens are restyled.
- Decisions: none. The protected icon-order test pins the text `apply_theme(app)` in `app.py`, so the bundled fonts are applied by a second call, `apply_theme_fonts`.

## 2026-12-18 · M14-T01 Bundled fonts · v0.30.0
- What: Be Vietnam Pro and Inter (static 400/500/600, OFL-1.1) ship in `gui/resources/fonts` with `SHA256SUMS` and licence texts; `load_fonts` registers them at app start and falls back to Segoe UI with one log line when a file is missing or broken. Not applied to the theme yet (M14-T02). Bundled by the build and listed in the third-party notices.
- Files: `src/docsearch/gui/theme/fonts.py`, `src/docsearch/gui/resources/fonts/`, `src/docsearch/gui/app.py`, `build/build_config.py`, `build/docsearch.spec`, `scripts/gen_notices.py`, `THIRD_PARTY_NOTICES.md`, `licenses/OFL-*.txt`, `tests/gui/test_fonts.py`.
- Measurements: check.ps1 OK; six font files, about 1.6 MB.
- Decisions: D-103 (already recorded). `QFontDatabase()` is deprecated in PySide 6.12; kept for now.

## 2026-12-18 · M14-T23 Feature baseline before any change
- What: 28 baseline tests, one per feature-map row, driven through today's view models and services; a locator map so later M14 tasks edit one file; compat tests that load an M13-format config and an M13-schema index (user_version 11); reference screenshots in both themes (git-ignored).
- Files: tests/gui/test_feature_baseline*.py, tests/gui/baseline_locators.py, tests/gui/baseline_support.py, tests/compat/.
- Measurements: 28 passed; check.ps1 OK (one flaky Qt abort in the GIF skill test on a first run, passed on rerun).
- Decisions: none (the owner started M14 while the M13 real-data gate stays open).

## 2026-12-18 · M13-T24 Logs: CLI = app parity and docs · v0.29.0
- What: parity suite (`docsearch logs --json` vs the Log tab view model: every level, `--contains`, `--lines`, older day, empty day); the Log tab, `docsearch-cli logs` options and Save for support described in both user guides, features and README; pictures `guide-log(-en).png`. The README demo does not show the Activity page, so it was not re-recorded.
- Files: `tests/parity/test_logs_parity.py`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `docs/features.md`, `README.md`, `docs/img/gui/guide-log*.png`.
- Decisions: none. Vietnamese text awaits owner review.

## 2026-12-18 · M13-T23 Save logs for support · v0.28.0
- What: **Save logs for support…** on the Log tab: a small dialog (warning that logs hold file and folder names, then 1 / 7 / 30 days and the place) writes a zip of DocSearch's own daily log files only. Written under a temp name, then renamed; a locked log file is skipped; an empty period or a target that cannot be written gives a plain message and a reason code. Nothing is sent anywhere.
- Files: `services/log_bundle.py`, `gui/viewmodels/log_bundle_vm.py`, `gui/views/log_bundle_dialog.py`, containers, `gui/app.py`, i18n, tests.
- Decisions: none. Vietnamese texts await owner review.

## 2026-12-18 · M13-T22 Log tab on the Activity page · v0.27.0
- What: a third tab **Log** on the Activity page: toolbar (day, level, contains, Follow, Copy, Open folder), table with warnings amber and errors red from the theme, detail pane with the whole entry; Follow reads new lines every 2 s only while the tab is shown. The Save-logs button appears when T23 supplies its dialog. Screenshot tool writes `<lang>-activity-log.png` from a synthetic log.
- Files: `gui/views/log_view.py`, `log_table.py`, `log_toolbar.py`, `activity_page.py`, `main_window.py`, `gui/container.py`, `gui/app.py`, `gui/viewmodels/log_folder.py`, `log_vm.py`, `log_ports.py`, gui-screenshot skill, tests.
- Decisions: none.

## 2026-12-18 · M13-T21 Log tab view model · v0.26.0
- What: `LogViewModel` (no Qt): day list, level and contains filters, rows with severity, entry detail, copy text, Follow (reads new entries only while the tab is shown, one read at a time), row cap 5,000; `[log]` texts in English and Vietnamese, including the Save-logs-for-support texts.
- Files: `gui/viewmodels/log_vm.py`, `log_rows.py`, `log_ports.py`, `gui/i18n/{en,vi}.toml`, `tests/gui/test_log_vm.py`.
- Decisions: none. Vietnamese `[log]` texts await owner review.

## 2026-12-18 · M13-T20 `docsearch logs` command · v0.25.0
- What: `docsearch logs` prints the newest entries of a day (`--day`, `--level all|warning|error`, `--lines`, `--contains`, `--follow`, `--folder`, `--json`); exit 5 when there is nothing; JSON schema in `docs/cli-json.md`.
- Files: `cli/commands/logs_cmd.py`, `cli/app.py`, `services/container.py` (`logs`), `docs/cli-json.md`, `docs/dev-guide.md`, `tests/cli/test_logs_cmd.py`.
- Decisions: none.

## 2026-12-18 · M13-T19 Log reader service · v0.24.0
- What: `LogEntry` and `LogService(log_dir)`: `days()`, `tail(day, limit, min_level, contains)` (newest entries, read backwards in blocks, never the whole file) and `since(day, offset, ...)` for follow mode. Tracebacks join their entry; the program of a process id comes from its start-up line; a missing, locked or deleted file gives no entries and no error.
- Files: `domain/log_entry.py`, `services/logs.py`, `services/log_parse.py`, `tests/unit/services/test_logs.py`.
- Decisions: none. Follow-up: `common/logging._file_day` is imported by the service; make it public.

## 2026-12-18 · M13-T14 Docs for e-invoices · v0.23.0
- What: new "Invoices (e-invoices)" section (§8) in both user guides: the tab, the PDF link, a table of the eight checks with what to do, that signatures are not verified, `invoices list|show|export`, the agent tool; features and README updated; pictures `guide-invoices(-en).png`. Later sections renumbered (9–13).
- Files: `docs/user-guide.md`, `docs/user-guide.vi.md`, `docs/features.md`, `README.md`, `docs/img/gui/guide-invoices*.png`, `tests/unit/test_user_guide.py` (section count 12 → 13).
- Decisions: none. Vietnamese text awaits owner review.

## 2026-12-18 · M13-T13 Field accuracy, real data and speed · v0.22.0
- What: per-field precision/recall and a flag table for the e-invoice reader and checks (synthetic: all 1.0, flags exact, file table sums to the file count); counts-only survey of a real XML folder and a 20-invoice spot-check sheet, both written to `reports/real/` only; speed tests.
- Measurements: 5,032 generated e-invoices indexed in 141 s (budget 600 s); `invoices list` p95 0.107 s, max 0.200 s over 50,000 invoices (budget p95 < 0.2 s). The real-data run still needs the owner's folder (D-085).
- Files: `accuracy/einvoice_{observe,fields,flags,eval,report,real}.py`, `tests/accuracy/test_einvoice_fields.py`, `tests/performance/test_invoice_speed.py`, `docs/dev-guide.md`.
- Decisions: none.

## 2026-12-18 · M13-T16 Invoice agent tool · v0.21.0
- What: MCP tool `get_invoices` with the `invoices list` filters. A file-details client gets only file name, form, serial, number, date, currency, flags and the count; party names, tax codes, amounts and totals come only to a text client, inside a document-content object. Same invoices, order and totals as `invoices list --json`. The canary leak test covers the tool.
- Files: `agent_tools/invoices_{tool,args,shape}.py`, `agent_tools/{base,search_tool,shaping,__init__}.py`, `mcp/server.py`, `docs/agent-tools.md`, `docs/user-guide.md`, tests.
- Decisions: none. Follow-ups: Vietnamese guide still says three tools (M13-T14); amount/totals helpers exist in the CLI and the tool (move down a layer); `tests/integration/agents/_agent_index.py` is 423 lines.

## 2026-12-17 · M13-T18 `docsearch retry` command · v0.20.0
- What: `docsearch retry PATH` re-queues one failed file and `retry --all` every failed file, through the same service calls as the Problems tab; prints how many were queued (`--json` gives `{"queued": N}`); a path not in the problem list is a usage error (exit 2).
- Files: `cli/commands/retry_cmd.py`, `cli/app.py`, `index/status_queries.py`, `services/status.py`, `docs/features.md`, user guides EN/VI, `docs/dev-guide.md`, `tests/support/retry_index.py`, tests.
- Decisions: none. Follow-up: `usage_error` still lives in `invoices_filters.py`; move it to `cli/output.py`. Vietnamese guide sentence awaits owner review.

## 2026-12-17 · M13-T17 Retry pages that failed because OCR was missing · v0.19.0
- What: when Tesseract or its language data is missing the OCR pass starts no workers and uses no page attempts; `status` (text and `--json` key `ocr.unavailable`) shows the reason. When OCR is available again, every page that failed only for that reason is queued again with attempts reset and its file leaves the problem list when done. Page-specific failures stay failed.
- Files: `ocr/availability.py`, `services/ocr_ready.py`, `services/ocr_pass.py`, `index/requeue.py`, `index/control.py`, `domain/status.py`, `services/status.py`, `cli/commands/status_cmd.py`, `docs/cli-json.md`, tests.
- Decisions: D-097.

## 2026-12-17 · M13-T12 CLI = app parity for invoices · v0.18.0
- What: parity suite comparing `docsearch invoices list --json` with `InvoicesViewModel` (ids in order, count, totals per currency, empty result) for every filter, sort, quick period (today frozen to the newest issue date) and paging. No mismatch found.
- Files: `tests/parity/__init__.py`, `tests/parity/test_invoices_parity.py`.
- Decisions: none.

## 2026-12-17 · M13-T11 Invoices tab · v0.17.0
- What: fourth tab with filter row and folded amount/period panel, paged list with flag badges, totals row, detail pane (fields, lines, flags, linked PDF, open and export); fits 1280 px, keyboard reachable. `container.py` split: config savers to `gui/config_io.py`, index access to `gui/index_access.py` (names re-exported). Screenshot tool gained invoices screens.
- Files: `gui/views/invoices_page.py`, `invoice_filter_panel.py`, `invoice_table.py`, `invoice_detail.py`, `main_window.py`, `gui/container.py`, `gui/app.py`, i18n, `tests/gui/test_invoices_page.py`, `test_invoice_filter_panel.py`, gui-screenshot skill.
- Decisions: none.

## 2026-12-17 · M13-T10 Invoices tab view model · v0.16.0
- What: `InvoicesViewModel` (no Qt): filters with plain error keys, paged list, totals per currency, selected invoice detail, flag sentences in VI and EN, open PDF / XML / folder, Excel export. Amount formatting and plain-decimal parsing moved down to `text/amounts.py` (CLI re-exports, behaviour unchanged).
- Files: `gui/viewmodels/invoices_vm.py`, `invoice_views.py`, `invoice_filters.py`, `invoice_actions.py`, `invoice_ports.py`, `invoice_text.py`, `text/amounts.py`, `gui/i18n/{en,vi}.toml`, `tests/gui/test_invoices_vm.py`, `test_invoice_text.py`.
- Decisions: none. `vat_rate` flag: line form and `.row` form follow the check code. Follow-up: `invoices/xml_fields.parse_decimal` still has its own decimal regex.

## 2026-12-17 · M13-T09 `docsearch invoices` command · v0.15.0
- What: `invoices list` (filters, sort, paging, totals per currency, exit 5 when nothing matches), `invoices show <id|xml path>` and `invoices export <file.xlsx> [--overwrite]`; text and `--json` output; thin layer over `InvoiceService`. CLI fixtures moved to `tests/support/`.
- Files: `cli/commands/invoices_cmd.py`, `invoices_filters.py`, `invoices_print.py`, `cli/app.py`, `docs/cli-json.md`, `docs/dev-guide.md`, `tests/cli/`, `tests/support/`.
- Decisions: none. Follow-up noted: `write_workbook` should close the workbook when saving fails (ResourceWarning in tests).

## 2026-12-17 · M13-T08 Invoice service and Excel export · v0.14.0
- What: one `InvoiceService` for the command line and the app: list invoices with filters (seller, buyer, tax code, total range, quick period or dates, flagged only, currency), sort and paging; totals per currency; one invoice in full; lookup by XML path. Excel export with Invoices, Lines and Flags sheets (amounts as numbers, issue dates as dates, text guarded against formulas). The temp-file save of the search export moved to a shared `write_workbook` (same behaviour).
- Files: `src/docsearch/domain/invoice_query.py`, `src/docsearch/services/{invoices,invoice_export,export,container}.py`, tests.

## 2026-12-17 · Plan: office-first UI refresh (M14)
- What: planned a new milestone M14 from the owner's UI/UX plan and mockup, built on the current features: four tabs, one language at a time, bundled Be Vietnam Pro and Inter, light and dark themes, a "Searching for" explanation and two highlight colours from the search service, page chips, a folder pane, an Overview hub that takes over the Activity tab, a Settings tab with a clearer AI-agents section and a three-step first run. Every current feature keeps a home (feature map). Later milestones move up by one (M14–M21 become M15–M22).
- Files: `docs/plan/M14-office-ui.md`, `docs/plan/README.md`, `docs/roadmap.md`, `docs/decisions.md`, `docs/architecture.md`, `requirements/DocSearch.md`, `docs/plan/M12-mcp-agents.md`, `docs/plan/M13-einvoice-data.md`.
- Decisions: D-103.

## 2026-12-17 · M13-T25 No console window for helper programs · v0.12.2
- What: clicking a scanned PDF opened a terminal because the app started `tesseract.exe` (OCR and orientation check) and `icacls` without `CREATE_NO_WINDOW`. All three now hide the window; one shared constant in `common/subprocess_flags.py` replaces four private copies; a guard test fails on any new `subprocess` call without `creationflags` (GUI programs started on purpose are listed as exceptions). `ocr/preprocess.py` (323 lines) was split first: skew estimation moved to `ocr/skew.py`, same public names.
- Files: `src/docsearch/common/subprocess_flags.py`, `src/docsearch/ocr/{skew,preprocess,tesseract_engine}.py`, `src/docsearch/platform/{acl,office_convert,scheduler}.py`, `src/docsearch/archives/sevenzip_tool.py`, `src/docsearch/gui/indexer_process.py`, tests.
- Decisions: D-102.

## 2026-12-17 · Plan: no terminal window when a scanned PDF is clicked
- What: planned the fix for the console window that opens when the app starts Tesseract (and `icacls`): one shared no-window constant, a guard test, and a split of `ocr/preprocess.py` (over 300 lines). Storing OCR boxes on disk is not scheduled; it is kept as BL-01 in the new `docs/plan/backlog.md`. New task M13-T25.
- Files: `docs/plan/M13-einvoice-data.md`, `docs/plan/backlog.md`, `docs/decisions.md`, `docs/plan/STATE.md`.
- Decisions: D-102.

## 2026-12-16 · Plan: show the logs in the app
- What: planned a **Log** tab on the Activity page (day, level and word filters, follow, copy, open folder), a `docsearch logs` command and **Save logs for support** (zip of the last days' logs). New tasks M13-T19 to M13-T24, after the invoice tasks.
- Files: `docs/plan/M13-einvoice-data.md`, `docs/decisions.md`, `requirements/DocSearch.md`, `docs/architecture.md`.
- Decisions: D-101.

## 2026-12-16 · Leave touched code clean (rule)
- What: a fix or feature that touches unclean code (too long, mixed concerns) now refactors it in the same change, without changing behaviour: public names stay importable and existing tests pass unedited. Added to the code rules, the review checklist and the implementer agent; the Antigravity mirror is regenerated.
- Files: `CLAUDE.md`, `.claude/skills/docsearch-phase/review-checklist.md`, `.claude/agents/docsearch-implementer.md`, `AGENTS.md`, `.agents/`.
- Decisions: D-100.

## 2026-12-16 · OCR works in the installed app · v0.12.1
- What: in the installed app no scanned page was ever read: every OCR worker process exited at once ("No such option: --multiprocessing-fork"), and after three crashes the pool stopped without saying why, so files stayed "not fully read" forever. Both programs now call `multiprocessing.freeze_support()` first. A crashed worker and the pool giving up on it are now logged with the exit code. Checked with a rebuilt package on a generated scanned PDF: the page is read and found by search.
- Files: `build/entry_cli.py`, `build/entry_gui.py`, `src/docsearch/jobs/worker_slots.py`, `tests/test_build_entry.py`, `tests/integration/test_worker_crash_log.py`.

## 2026-12-16 · OCR worker slots in their own module (refactor)
- What: `jobs/workers.py` (over 300 lines) is split: the pool keeps start, pause, resume, stop, results and progress; the new `jobs/worker_slots.py` spawns the worker processes, times out stuck pages and replaces exited workers. No behaviour change; all names stay importable from `jobs/workers.py`.
- Files: `src/docsearch/jobs/workers.py`, `src/docsearch/jobs/worker_slots.py`.
- Decisions: D-100.

## 2026-12-17 · M13-T07 Link each e-invoice to its PDF · v0.13.0
- What: after every indexing run, each e-invoice is linked to the PDF that shows it: the PDF with the same name in the same folder, otherwise the one PDF in that folder whose text holds the invoice's serial, number and seller tax code. No match is recorded as 'no PDF found', several matches as 'several PDFs' (no link). Only folders where a PDF or invoice changed are refreshed.
- Files: `src/docsearch/services/invoice_links.py`, `src/docsearch/index/invoice_link_queries.py`, `src/docsearch/index/invoice_repository.py`, `src/docsearch/domain/invoice.py`, `src/docsearch/services/indexing.py`, `src/docsearch/services/indexing_events.py`, tests.

## 2026-12-16 · M13-T06 Index e-invoices · v0.12.0
- What: Vietnamese e-invoice XML files are found and indexed. Each invoice becomes one searchable text (number, serial, date, seller and buyer with tax codes, items, totals, amount in words), so it can be found by number, seller name (with or without accents) or tax code. The parsed invoice, its lines, VAT rates and check flags are stored in the same transaction as the text, and stay right when an XML file is edited, moved or deleted. Unsafe or broken XML is recorded as a failure (`xml_unsafe`, `einvoice_invalid`); other XML is listed as "Other XML", not searchable and not a failure. `*.xml` joins the default include list; a config that still holds the old default list gets it too. The survey counts e-invoices and other XML.
- Files: `src/docsearch/scanning/sniff.py`, `src/docsearch/invoices/render.py`, `src/docsearch/invoices/extractor.py`, `src/docsearch/services/indexing_invoices.py`, `src/docsearch/services/indexing_events.py`, `src/docsearch/services/indexing_writes.py`, `src/docsearch/services/survey.py`, `src/docsearch/config/`, `src/docsearch/gui/i18n/*.toml`, `docs/cli-json.md`, tests.

## 2026-12-16 · Status bar buttons show what is available
- What: the background controls at the bottom of the main window (Pause/Resume, Start, Update now, Details) keep their place; a button that does nothing right now is greyed out instead of hidden, and the action most likely wanted next (Start when the indexer is stopped, else Resume when OCR is paused) is drawn in the primary colour. The version/author/GitHub footer is never cut off: the status sentence shrinks instead and shows its full text as a tooltip.
- Files: `src/docsearch/gui/widgets/status_bar.py`, `src/docsearch/gui/widgets/about_label.py`, `src/docsearch/gui/theme/stylesheet.py`, `src/docsearch/gui/theme/tokens.py`, `tests/gui/test_status_widgets.py`, `tests/gui/test_about_label.py`.

## 2026-12-16 · Skills mirrored for Google Antigravity
- What: the project skills, the implementer agent and the project rules are also available in Google Antigravity (`.agents/skills`, `.agents/agents`, `AGENTS.md`). They are generated from `.claude/` and `CLAUDE.md` by the new `antigravity_sync.py` in skill `docsearch-skill-authoring`, with tests; the checks fail while the mirror is out of date.
- Files: `.claude/skills/docsearch-skill-authoring/scripts/antigravity_sync.py`, its test, `.agents/`, `AGENTS.md`, `scripts/check.ps1`, `scripts/check.sh`, `CLAUDE.md`, `docs/dev-guide.md`.
- Decisions: D-099.

## 2026-12-16 · M13-T04 Invoice checks · v0.11.0
- What: a registry of check plugins (`invoices/checks/`) runs eight rules on each e-invoice and returns flags; nothing is corrected. Rules: tax code form and check digit (seller, and buyer when present), line amount (quantity × price), per-rate sums and VAT, total, allowed VAT rates, dates (not in the future, not before 2018, not signed before issue), amount in words, and an exchange rate for foreign currency. A new check can be added by registering it, without editing core code. A Vietnamese number-words reader (`text/languages/vi/number_words.py`) reads amounts such as "một triệu hai trăm nghìn đồng chẵn", with or without accents, including mốt, tư, lăm, nhăm, linh, lẻ, ngàn and tỉ. Flags hold only numbers and positions, never names or tax codes.
- Files: `src/docsearch/invoices/checks/` (`base.py`, `amounts.py`, one module per rule), `src/docsearch/text/languages/vi/number_words.py`, tests.
- Decisions: D-098 (the total check accepts both vendor conventions; a discount comes off before VAT).

## 2026-12-16 · M13-T05 Invoice tables · v0.10.0
- What: migration 0011 adds `invoices` (one per e-invoice file, deleted with it), `invoice_lines`, `invoice_rates` and `invoice_flags`. Amounts are stored as exact decimal text plus an integer in hundredths for sorting and ranges; tax codes are stored as written, with a space-free key for the filter. `InvoiceRepository` replaces a file's invoice inside the caller's transaction and pages through lists filtered by seller, buyer, tax code, date, total, currency and "flagged only", sorted by date, total or seller, with counts and totals per currency. The query plans use the new indexes. `TransactionError` moved to `index/db.py` (re-exported).
- Files: `src/docsearch/index/migrations/0011_invoices.sql`, `index/invoice_repository.py`, `invoice_rows.py`, `invoice_filters.py`, `unit_of_work.py`, `db.py`, `domain/invoice.py` (`InvoiceFlag`, `StoredInvoice`, `InvoiceSummary`, `CurrencyTotals`, `InvoiceSort`), `docs/architecture.md`, tests.

## 2026-12-16 · README: MCP demo GIF
- What: the README's AI agents section shows an animated demo: an agent asks which files are about "hop dong", calls `search_documents` and `index_status`, and answers with file names and pages. The replies are DocSearch's real replies on the fictional screenshot corpus (file details only, no text); only the chat window is drawn. New recorder `mcp_demo_gif.py` in skill `docsearch-gui-screenshot`, with tests.
- Files: `README.md`, `docs/img/gui/readme-mcp-demo.gif`, `.claude/skills/docsearch-gui-screenshot/` (`scripts/mcp_demo_gif.py`, `tests/test_mcp_demo_gif.py`, `references/mcp-demo.md`, `SKILL.md`).

## 2026-12-16 · M13-T03 Safe e-invoice XML reader · v0.9.0
- What: a new package `invoices` reads e-invoice XML with the standard library only. Before parsing it refuses files over 5 MB and any `DOCTYPE` or `ENTITY` declaration (in any encoding), then parses with a pull parser that refuses nesting deeper than 64. Each field is copied to `EInvoice` exactly as written (element names matched without namespaces, with or without the `TDiep` envelope); nothing is computed. Bad files raise typed errors with short codes only (never file content), mapped to the new failure reasons `xml_unsafe` and `einvoice_invalid`; XML that is not an e-invoice is reported as "not an invoice". A fuzz test (random byte damage) found one unhandled case – an unknown declared encoding – now refused as `bad_encoding`.
- Files: `src/docsearch/invoices/` (`xml_safety.py`, `xml_reader.py`, `xml_fields.py`), `common/errors.py`, `domain/enums.py`, `services/failures.py`, i18n `en.toml`/`vi.toml`, `pyproject.toml` (layer contract), `docs/architecture.md`, tests in `tests/unit/invoices/`.

## 2026-12-16 · M13-T02 Synthetic e-invoice set
- What: `python -m docsearch_testkit einvoices --out DIR [--seed 13] [--count N]` writes fictional e-invoice XML in the official layout (Decree 123/2020, Circular 78/2021), each with a truth JSON sidecar and a readable PDF: 12 good invoices (several VAT rates, KCT/KKKNT, a discount, USD, adjustment, replacement, personal-ID buyer, `TDiep` envelope, namespace, no signature, branch seller), 10 broken ones that each break exactly one check, and 10 hostile or bad files (DOCTYPE, entity expansion, external entity, too deep, too large, truncated, wrong encoding, not an invoice, missing number, bad number). Byte-identical for a seed. A commercial discount reduces the taxable base of its VAT rate before VAT (review fix). Valid tax codes exist only in the output folder. Test-only Vietnamese number speller for the amount-in-words check; PDF byte helpers shared with the agent corpus.
- Files: `src/docsearch_testkit/einvoice_*.py`, `pdf_bytes.py`, `vi_number_speller.py`, `agent_corpus.py`, `__main__.py`, tests in `tests/unit/testkit/`, skill `docsearch-test-data`.

## 2026-12-16 · M13-T01 Invoice domain model and tax code rules · v0.8.0
- What: frozen domain objects for a Vietnamese e-invoice (`EInvoice`, `Party`, `InvoiceLine`, `RateSummary`, `InvoiceKind`): every amount a `Decimal`, values kept as written in the XML, nothing computed; and `text/tax_code.py`, which parses a tax code (10 digits, branch `-001` or 13 digits, 12-digit personal ID; spaces, dots, dashes and an "MST" prefix ignored) and checks its check digit. Tests build valid codes at runtime only, so no valid code is ever committed.
- Files: `src/docsearch/domain/invoice.py`, `src/docsearch/text/tax_code.py`, `tests/unit/domain/test_invoice.py`, `tests/unit/text/test_tax_code.py`.

## 2026-12-16 · Skill fix: milestone push counts tasks pushed earlier
- What: `commit_tool.py push` now finds a task's commit anywhere on `main`, not only among the commits not yet pushed, so a milestone whose first tasks were pushed early (on the owner's request) can still be closed. Found at the M12 push.
- Files: `.claude/skills/docsearch-commit/scripts/commit_tool.py`, its test, `SKILL.md`.

## 2026-12-16 · M12-T11 Gate: tool server for AI agents
- What: M12 closed. Every gate criterion was measured and passes: MCP protocol tests, the packaged `mcp serve` smoke test, consent (off, warning version, pending until approved, revocable, second warning for text), no leaks on the canary corpus, no writes on the injection corpus, the same results as `docsearch search --json` on 87 cases, tool-call speed, VI and EN screens. A real agent app (Claude Code) on the owner's PC connected to the installed program over stdio, showed as waiting for approval, was refused, then searched after the owner approved it, with file details only. Found during the gate: scanned pages that failed while OCR was missing never recover by themselves (D-097, M13-T17, M13-T18).
- Measurements: tool call p95 ≈ 0.02 s (budget 0.30 s); agent/MCP tests 243 passed; slow/ocr/windows/gui/real_data 798 passed, 3 skipped.
- Decisions: D-097.

## 2026-12-16 · M12-T10 AI agent integrations and docs · v0.7.0
- What: a setup guide for connecting Claude Desktop, Claude Code or another MCP client (`integrations/agents/mcp/README.md`), a tool reference for agent authors (`docs/agent-tools.md`: protocol versions, limits, access levels, every tool argument and result key, errors and refusals), and a new "AI agent apps (MCP) – recommended" part in the user guides (English and Vietnamese, Vietnamese marked for owner review): the full warnings, what is sent at each access level, turning on, approving, allowing text, revoking, self-declared app names, preferring a local model. The agent command pages point to MCP first; README, features page and requirements describe what was built. The build now checks that the packaged `docsearch-cli.exe mcp serve` answers `initialize`. A test checks that every tool, access level and `mcp` command is documented and the warnings are quoted word for word. Fix: messages that tell the user what to run (refusals, `mcp` command output) now name `docsearch-cli` in the installed program, not `docsearch`, which does not exist there.
- Files: `integrations/agents/mcp/README.md`, `docs/agent-tools.md`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `integrations/agents/AGENTS.md`, `integrations/agents/claude-code/docsearch.md`, `README.md`, `docs/features.md`, `requirements/DocSearch.md`, `docs/dev-guide.md`, `build/smoke_mcp.py`, `scripts/build.ps1`, `src/docsearch/common/paths.py` (`cli_command`), `services/agent_access.py`, `cli/commands/mcp_cmd.py`, `mcp_output.py`, tests.

## 2026-12-16 · M12-T09 Agent tool parity and speed
- What: the MCP `search_documents` tool gives exactly what `docsearch --json search` gives (files, pages, order, total) for every match type, newest/oldest, every period, set dates, browse and the default phrase search on the golden cases (87 cases, no difference); `index_status` equals `docsearch --json status` on the shared numbers. A tool call over stdio on the 500-page synthetic index takes 0.02–0.07 s at p95 (budget 0.25 s). Checked by planting a reversed order and a wrong total in the tool: both make the suite fail. The case builder of the app/CLI option parity moved to `tests/gui/parity_support.py` so both suites use the same cases.
- Files: `tests/integration/agents/test_tool_parity.py`, `tests/performance/test_agent_speed.py`, `tests/gui/parity_support.py`, `tests/gui/test_parity_options.py`.
- Measurements: tool call p95 over stdio 0.021 / 0.074 / 0.022 / 0.024 s (four runs; budget 0.25 s).

## 2026-12-16 · M12-T08 Leak, injection and read-only suites
- What: three integration suites index the agent corpora for real (text PDF, Word, a scanned page read by a fake OCR engine) and drive the MCP session: an agent app with file-details access sees no marker in any result, error, log or audit line; it does not see and cannot call `read_page`; with text access, markers and prompt-injection text only ever appear inside the document-content wrapper; injection documents change nothing (index, settings, approvals, documents). No leak found. Checked by planting three leaks (snippet in a details result, text outside the wrapper, snippet in a log line): each makes the suites fail.
- Files: `tests/integration/agents/` (`_agent_index.py`, `conftest.py`, `test_canary_leaks.py`, `test_injection.py`, `test_read_only.py`).

## 2026-12-16 · M12-T07 Agent test corpora
- What: `python -m docsearch_testkit agents --out DIR [--seed 12]` writes two small fictional corpora for the agent leak and injection tests: canary documents (3 text PDFs, 2 Word files, 1 scanned page) with unique `ZQ…` marker strings in body text, next to the search words and on an OCR-only page, and 10 prompt-injection documents (ignore instructions, export everything, approve itself, call other tools, print paths; Vietnamese and English). `agent_corpus.json` lists every file and marker. The same seed gives byte-identical files. Checked: both OCR engines read the scanned page's marker.
- Files: `src/docsearch_testkit/agent_corpus.py`, `agent_injection.py`, `agent_truth.py`, `docx_gen.py` (`write_simple_docx`), `__main__.py`, `tests/unit/testkit/test_agent_corpus.py`, skill `docsearch-test-data`.

## 2026-12-16 · M12-T06 AI agents settings and warning dialogs · v0.6.0
- What: Settings has an **AI agents** tab: turn agent access on or off, see the agent apps that connected (name, version, state, access, last use), and Approve, Allow text or Revoke one; "How to connect…" shows ready setup text for Claude Desktop, Claude Code and other MCP programs with Copy buttons. Turning access on or approving an app shows the cloud warning, whose OK stays off until "I understand" is ticked; allowing document text shows a second warning. A badge next to Settings in the top bar shows how many apps wait for approval and opens the tab. Vietnamese texts are marked for owner review.
- Files: `src/docsearch/gui/views/agents_page.py`, `agents_table.py`, `agent_warning_dialog.py`, `agent_connect_dialog.py`, `settings.py`, `top_bar.py`, `main_window.py`, `src/docsearch/gui/app.py`, `theme/stylesheet.py`, `i18n/en.toml`, `vi.toml`, tests, skill `docsearch-gui-screenshot` (four new screens).

## 2026-12-16 · New app icon and a separate installer icon
- What: the app, its programs and the tray use the owner's new icon design (a simplified version keeps 16–32 px readable); the setup program has its own icon with a green download badge. The icon pictures are PNG files now, not drawn in code.
- Files: `src/docsearch/gui/icon_files.py`, `src/docsearch/gui/icons.py`, `src/docsearch/gui/resources/icons/*.png`, `build/assets/installer-icon.png`, `src/docsearch/gui/theme/tokens.py`, `scripts/make_app_icon.py`, `scripts/installer.ps1`, `build/installer.iss`, `build/build_config.py`, `build/docsearch.spec`, `tests/fixtures/hygiene_allowlist.txt`, tests `tests/gui/test_app_icon.py`, `tests/test_build_config.py`, `tests/test_installer_config.py`, `tests/test_repo_hygiene.py`.
- Decisions: D-096 (supersedes D-079).

## 2026-12-16 · M12-T05 AI agents view model · v0.5.0
- What: the view model (no Qt) behind the coming AI agents settings section: the on/off switch, the agent apps with their state, access and last use, the number waiting for approval for a top-bar badge, approve and revoke, and the "How to connect" snippets. Turning access on and approving an app can only happen after the warning is accepted; approving with document text also needs the second warning. It reads every second while shown and every ten seconds while hidden; a change made during a read is read right after it. The setup snippets moved from the command line to `services/agent_setup.py`, so the app and `docsearch mcp config` share one copy (output unchanged).
- Files: `src/docsearch/gui/viewmodels/agents_vm.py`, `src/docsearch/gui/container.py`, `src/docsearch/services/agent_setup.py` (moved from `cli/commands/mcp_config.py`), `src/docsearch/cli/commands/mcp_cmd.py`, tests, `docs/architecture.md`.

## 2026-12-16 · docs: shorter README (what, why, how) with screenshots
- What: the README now shows a screenshot, a short demo GIF and only what DocSearch is, why it exists and how to install and use it. Full features, command line, privacy and requirements moved to `docs/features.md`; the milestone status table moved to `docs/roadmap.md`, and the push check now compares that table with the plan.
- Files: `README.md`, `docs/features.md`, `docs/roadmap.md`, `docs/img/gui/readme-{search,overview,word-preview}.png`, `readme-demo.gif`, `CLAUDE.md`, skills `docsearch-commit` (script + test), `docsearch-milestone-gate`, `docsearch-phase`, `docsearch-gui-screenshot` (new `demo_gif.py` + test to re-record the GIF; debugging notes moved to `references/debugging.md`).
- Decisions: D-095.

## 2026-12-16 · M12-T04 `docsearch mcp` commands · v0.4.0
- What: a `docsearch mcp` command group. `serve` runs the MCP server for an agent app (stdout holds only protocol messages). `enable` and `approve` show the cloud warning and need you to type `yes`; `approve --allow-text` shows a second warning and asks again; `--accept-warning` is for IT scripts. `disable`, `revoke`, `clients` (table or `--json`) and `config` (ready snippets for Claude Desktop, Claude Code and other MCP clients, using the running program). `--config` works for every command, including `serve`. A broken config file now exits 3 in `mcp serve` too.
- Files: `src/docsearch/cli/commands/mcp_cmd.py`, `mcp_config.py`, `mcp_output.py`, `src/docsearch/cli/app.py`, `src/docsearch/mcp/server.py`, tests, `docs/dev-guide.md`.
- Decisions: D-094.

## 2026-12-16 · M12-T14 Exact phrase is the default search · v0.3.0
- What: typing several words now finds them together and in the typed order by default, with upper/lower case and accents ignored: "đại học y dược", "ĐẠI HỌC Y DƯỢC" and "dai hoc y duoc" all find "Đại Học Y Dược", but not a page where those words are apart. Same default in the app, the CLI (`--match` defaults to `phrase`; `--match all` for every word in any order), the agent command and the MCP `search` tool. A one-word search works as before, including amounts and tax codes. Ticking OCR typos in the app switches to All words; `--fuzzy` alone means `--match all`. The Advanced badge and "Filtered" line count All words as a changed option. Saved searches and golden queries keep their stored match type. Two tests that hard-coded the version 0.1.0 now follow the real version.
- Files: `src/docsearch/domain/search_spec.py` (`DEFAULT_MATCH`), `search/query.py`, `services/search.py`, `services/export.py`, `cli/commands/search_cmd.py`, `search_print.py`, `agent_tools/search_tool.py`, `gui/viewmodels/search_options.py`, `search_contract.py`, `search_vm.py`, tests, `README.md`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `docs/cli-json.md`.
- Decisions: D-093.

## 2026-12-16 · M12-T13 App footer: version, author and GitHub link · v0.2.0
- What: the right end of the main window's bottom bar shows "DocSearch <version> · by truongtphat · GitHub" (Vietnamese: "tác giả"). "GitHub" opens the source code page in the default browser; DocSearch itself opens no connection. The version shown follows every bump.
- Files: `src/docsearch/common/about.py`, `src/docsearch/gui/widgets/about_label.py`, `src/docsearch/gui/views/main_window.py`, `src/docsearch/gui/i18n/en.toml`, `vi.toml`, tests.
- Decisions: D-092.

## 2026-12-16 · M12-T12 Version bump for every finished feature or fix
- What: the app version now goes up when a task is committed: a feature raises the middle number (0.1.0 → 0.2.0), a bug fix the last (0.2.0 → 0.2.1), docs and tooling leave it. `version_tool.py show | check | bump` keeps `pyproject.toml`, `src/docsearch/__init__.py` and `build/installer.iss` equal; `commit_tool.py task` bumps in the same commit (override with `--bump`), writes the new version into the commit body, the ledger and this changelog's heading, and restores everything if the commit fails. A test keeps the three places equal. The version is still 0.1.0; the first bump comes with the next feature.
- Files: `.claude/skills/docsearch-commit/` (`scripts/version_tool.py`, `scripts/commit_tool.py`, tests, `SKILL.md`, `references/versioning.md`), `tests/test_version_sync.py`, `docs/dev-guide.md`.
- Decisions: D-091.

## 2026-12-15 · Workflow: skill token budget
- What: `skill_lint.py` fails on a skill or agent description over 300 characters and on a SKILL.md or agent file over 6 KB. The phase skill's briefing and gate/push steps and the commit-message rules moved to files read on demand; two descriptions shortened. Skills are fixed at task close when they misled or cost extra reading.
- Files: `CLAUDE.md`, `.claude/skills/docsearch-skill-authoring/` (`SKILL.md`, `scripts/skill_lint.py`, `tests/test_skill_lint.py`), `.claude/skills/docsearch-phase/` (`SKILL.md`, `briefing.md`, `gate-and-push.md`), `.claude/skills/docsearch-commit/` (`SKILL.md`, `references/commit-messages.md`), `.claude/skills/docsearch-resume/SKILL.md`.
- Decisions: D-090.

## 2026-12-15 · Workflow: Conventional Commit messages
- What: commits now use `<type>(<scope>): <summary>` with a wrapped body. `commit_tool.py task` takes `--type` and `--summary`, checks the subject length and type, and uses the task's Result line as the body; the push check accepts the new and the old task subjects. Skills `docsearch-commit`, `docsearch-phase`, `docsearch-resume`, `docsearch-skill-authoring` and the dev guide updated.
- Files: `.claude/skills/docsearch-commit/` (`SKILL.md`, `scripts/commit_tool.py`, `tests/test_commit_tool.py`), `.claude/skills/docsearch-phase/SKILL.md`, `.claude/skills/docsearch-resume/SKILL.md`, `.claude/skills/docsearch-skill-authoring/SKILL.md`, `docs/dev-guide.md`.
- Decisions: D-089.

## 2026-12-15 · M12-T03 MCP stdio server
- What: a standard-library MCP server (`python -m docsearch.mcp`) over stdin/stdout, newline-delimited JSON-RPC, no network. It speaks MCP 2026-07-28 (per-request `_meta`, `server/discover`, error -32022 for an unsupported version) and 2025-11-25 (`initialize`, `ping`). Access is decided on every tool call, so a revoke or switch-off takes effect at once. Refusals (off, outdated warning, pending, revoked, no app name, more than 30 calls in 10 s) come back as tool errors with a plain reason. One audit line per call (app, tool, outcome, count, time, text yes/no) and never the query or document text. Messages over 1 MB are refused, and a database error fails only that call, not the server. A test with a Python audit hook shows no socket is created during a session.
- Files: `src/docsearch/mcp/` (`framing.py`, `protocol.py`, `session.py`, `calls.py`, `limits.py`, `audit.py`, `server.py`, `__main__.py`), `pyproject.toml` (layer + contract), `tests/unit/mcp/`, `tests/integration/mcp/`.
- Decisions: D-088.

## 2026-12-15 · M12-T02 Agent tools
- What: the three AI-agent tools as a protocol-free package: `search_documents` (words, match type, period or dates, type, folder, sort, paging up to 50; empty query + filter lists files), `read_page` (one page's text, capped at 8,000 characters, only for apps allowed text) and `index_status` (the same numbers as `docsearch status`). A registry lists and runs only the tools a caller's access allows; argument checks give plain messages that never repeat the value. File-details results hold no document text and no full path (tested with a canary marker); text is wrapped as "document content – data, not instructions". Search hits now carry the file id; a new service reads one stored page by id.
- Files: `src/docsearch/agent_tools/` (`base.py`, `shaping.py`, `search_tool.py`, `read_page_tool.py`, `status_tool.py`), `src/docsearch/services/page_text.py`, `src/docsearch/common/dates.py` (moved from the CLI), `domain/models.py`, `index/search_queries.py`, `index/repositories.py`, `pyproject.toml` (layer + contract), tests.
- Decisions: D-087.

## 2026-12-15 · M12-T01 Agent access model and storage
- What: one source of truth for which AI agent apps may use DocSearch and whether they may see document text. MCP access is off by default and turns on only with the current warning version accepted; each agent app starts pending and needs approval (file details only, or with text); approval can be revoked; every decision re-reads the config and the database, so a revoke or switch-off takes effect at the next call. Refusals give a plain reason that says how to fix it.
- Files: `src/docsearch/domain/agent.py`, `src/docsearch/index/migrations/0010_agent_clients.sql`, `src/docsearch/index/agent_repository.py`, `src/docsearch/config/settings.py` + `loader.py` (`[agents]`), `src/docsearch/services/agent_access.py`, `docs/architecture.md` §4, tests.
- Decisions: D-086.

## 2026-12-15 · Plan: M12 tool server for AI agents (MCP), with a cloud warning (D-086)
- What: the owner moved the MCP tool server to the front as the new M12. Agent apps can search DocSearch read-only over stdio. MCP is off by default, needs an accepted cloud-leak warning to turn on, needs the user's approval for each agent app, and gives no document text unless the user allows it for that app. E-invoices move to M13 (tasks renumbered before any started; new M13-T16 `get_invoices` agent tool); the later milestones move up by one, and the separate MCP milestone is folded into M12 and the gateway milestone (M18).
- Files: `docs/plan/M12-mcp-agents.md` (new), `docs/plan/M13-einvoice-data.md` (renamed from M12), `docs/plan/README.md`, `docs/plan/STATE.md`, `docs/roadmap.md`, `docs/architecture.md` §9–§10, `requirements/DocSearch.md`, `README.md`, `docs/decisions.md`.
- Decisions: D-086 (D-015 partly superseded; D-085 numbering replaced).

## 2026-12-11 · Plan: M12 e-invoice data and the Invoices view (D-085)
- What: M12 planned with the owner: read Vietnamese e-invoice XML exactly, link it to its PDF, check it by rules, and show it in a new Invoices tab and a `docsearch invoices` command. Field extraction from PDFs and scans becomes M13; later milestones move up by one. The M11-done installer build on GitHub succeeded.
- Files: `docs/plan/M12-einvoice-data.md`, `docs/roadmap.md`, `docs/plan/README.md`, `docs/architecture.md`, `requirements/DocSearch.md`, `README.md`, `docs/decisions.md`.
- Decisions: D-085.

## 2026-12-11 · M11-T12 Gate: search options and agent command
- What: M11 gate passed and the milestone closed. Every match type, period, browse and sort is identical in the CLI and the app; the options golden list and the default list both reach full recall; prefix and contains stay far inside the speed budget; JSON schema, exit codes and agent command are tested; the Advanced panel screenshots were reviewed in Vietnamese and English.
- Files: `docs/plan/M11-search-options.md` (gate result), `reports/m11/` (accuracy reports), `docs/plan/README.md`, `README.md`.
- Measurements: options list 23 queries, recall 1.0, page accuracy 1.0; default list 93 queries, recall 1.0, page accuracy 1.0; prefix p95 0.014 s, contains p95 0.007 s; 5,000-file corpus search p95 0.0042 s, peak RSS 121 MB.

## 2026-12-11 · M11-T11 Docs for the search options and the agent command
- What: the user guides (Vietnamese and English) describe the Advanced panel in section 2: the badge count, the "Filtered:" line, Reset all, the five match types with examples, accents and spelling tolerance (and which combinations are greyed out), sort, quick periods and calendar quarters, From/To kept in step with the period, and browse.
  - Section 12 (Privacy) gets "Use DocSearch from an AI agent": the copy step, the program on PATH, exactly what is sent (no document text by default), how to turn snippets on, and untrusted content.
  - The guide pictures now show the open Advanced panel.
  - README (features, more ways to search, `--json` with `docs/cli-json.md`, exit codes, agent command), the requirements and the developer guide are updated.
- Files: `docs/user-guide*.md`, `docs/img/gui/guide-search*.png`, `README.md`, `requirements/DocSearch.md`, `docs/dev-guide.md`.
- Decisions: D-080, D-081, D-083, D-084. The agent part is a sub-section of Privacy, so both guides keep 12 sections (the guide test fixes the count).

## 2026-12-11 · M11-T10 Agent slash command
- What: a ready-made, read-only command for the user's own AI agent, shipped in the app folder under `integrations/agents/`.
  - `claude-code/docsearch.md` is a Claude Code slash command (`/docsearch <request>`). `AGENTS.md` gives the same rules to any other agent.
  - Only `docsearch-cli search` and `docsearch-cli status` may run, always with `--json --no-snippets`. Snippets need an explicit request and come with a privacy warning.
  - The files describe exit codes 0/5/2 and a search strategy: all words, then any word, then all words with `--fuzzy`, then fewer words; contains for numbers and codes; newest for "latest"; `date:` forms. Document content is treated as untrusted, and every result cites its file and page.
  - The Claude command's `allowed-tools` lists the search and status patterns with and without the global `--json` (Claude Code matches permissions by prefix).
  - `tests/test_agent_command.py` fails the build when either file names a flag, value, `date:`/`year:` form or command the CLI does not have, pairs `--fuzzy` with another match type, or allows another tool.
  - The build bundles the files.
- Files: `integrations/agents/{claude-code/docsearch.md,AGENTS.md}`, `build/build_config.py`, `build/docsearch.spec`, `tests/test_agent_command.py`, `tests/test_build_config.py`.
- Decisions: D-081, D-083.

## 2026-12-11 · M11-T09 Golden queries and speed for the new options
- What: golden queries can carry a match type (`options.match`), and dates and browses are written in the query text as a user types them; a filters-only query is scored as a browse (file-level locations).
  - A generated synthetic options list (`docsearch_testkit/golden_options.py`) covers any word, phrase, starts with, contains, words with a date range (with must-not pages outside it) and browse by type and month, on set A with modified dates spread over two years. It reaches recall 1.0 and page accuracy 1.0 with no must-not hit.
  - The accuracy report (Markdown and JSON) has a "By match type" table (`by_match`).
  - Speed on the synthetic 500-page index: prefix p95 0.014 s, contains p95 0.011 s (budget 0.2 s, M2).
  - The default golden list and its results are unchanged.
- Files: `accuracy/golden.py`, `metrics.py`, `runner.py`, `report.py`, `services/accuracy.py`, `docsearch_testkit/golden_gen.py` (helpers made public), `golden_options.py` (new), `tests/fixtures/golden/schema.md`, skill `docsearch-test-data`, tests.
- Decisions: D-080.

## 2026-12-11 · M11-T08 CLI = app parity for every option
- What: a new parity suite runs 81 searches through `docsearch search --json` and the app's search view model on the synthetic set A and finds no difference: every match type (30 cases, refusals included), newest/oldest (8), every quick period with words (24) and as a browse (17, also oldest first and `--type pdf`), and hand-set From/To (2). The generated files get modified dates spread over about two years, so every period selects a different set. Guards keep it from passing on empty results (all 5 match types with hits; 20 of 24 words+period cases and 8 of 8 browse periods non-empty).
- Files: `tests/gui/test_parity_options.py` (new), `tests/gui/parity_support.py` (new; helpers moved out of `test_parity.py`, whose tests are unchanged).
- Decisions: D-080, D-084.

## 2026-12-11 · Implementer agent: notes go under `## Notes`
- What: the implementer's instructions said "append" each step note to the progress file, whose last section is the `## Files` manifest; three tasks in a row put notes there and the commit tool rejected the manifest. The instructions now name the two sections, their order, and where notes go.
- Files: `.claude/agents/docsearch-implementer.md`.

## 2026-12-11 · M11-T15 Recent and saved searches show their options
- What: a recent search whose options differ from the defaults now reads like "Công · Any word · Last quarter", with the same texts as the "Filtered: …" line. Two searches that differ only in options no longer look the same. Every entry's tooltip shows the query with its options; a saved search keeps its name as the label.
- Files: `gui/viewmodels/search_options.py` (`describe`, shared with `filtered_line`), `gui/viewmodels/saved_searches_vm.py` (`entry_state`, `recent_label`, `tooltip`), `gui/widgets/saved_searches_panel.py`, tests.
- Decisions: D-084 (addendum).

## 2026-12-11 · M11-T14 Advanced panel in the app
- What: the search tab's filter row is one line, **Advanced ▾ (n)** plus Export and Save. The toggle folds out a panel with every search option: Match, Accents must match, Allow small spelling differences, Sort, Group by file, Modified (quick period) with From/To, PDF/Word and Folder, and Reset all.
  - `(n)` counts the options in use, and a "Filtered: …" line above the results names them. A control that is not allowed now is greyed out with a tooltip that says why.
  - The panel remembers only whether it was open (`advanced_open` in the settings file). Each new session starts on the default options.
  - The panel takes three lines, because two lines did not fit a 1280 px window in the app theme. It measured 1204 px (EN) and 1191 px (VI) when open; a test checks this.
  - The screenshot skill also takes `<lang>-search-advanced.png` (the panel open with one option set).
- Files: `gui/views/advanced_panel.py`, `advanced_rows.py` (new), `filter_bar.py`, `search_page.py`, `main_window.py`, `gui/app.py`, `gui/container.py`, `config/settings.py`, `config/loader.py`, texts EN + VI draft, the screenshot skill, tests (uses of the removed mode box replaced by the checkboxes).
- Decisions: D-080, D-084.

## 2026-12-11 · Skill fix: state_tool prints UTF-8
- What: `state_tool.py get` printed in the console code page, so an en dash read back into `set` on Windows became the control character U+0096 in STATE.md (it happened once and was repaired). The tool now always prints UTF-8, and `set` / `history` refuse U+0080–U+009F characters.
- Files: `.claude/skills/docsearch-phase/scripts/state_tool.py`, its tests.

## 2026-12-11 · M11-T13 Browse in the app
- What: in the app, an empty search box with a filter (type, folder, From/To or a quick period) lists the matching files, newest first or oldest first, like `docsearch search --type pdf`. A typed query of filters only (`type:pdf date:last-month`) browses too.
  - Each file is one row: name, folder and "Modified YYYY-MM-DD"; the line above the results says "3 files, newest first" or "No files match these filters."
  - The preview shows page 1 and Open opens the file at page 1. Export of a browse is refused with a plain message (it needs search words). A blank-box browse is not stored as a recent search.
  - An empty box without any filter still clears the list.
- Files: `services/search.py` (`browse_hits`), `services/search_support.py` (`browsed_hit`: a browsed file as a hit on unit 1 with an empty snippet), `gui/viewmodels/search_loading.py` (new; page loading moved out of `search_vm.py`), `search_vm.py`, `search_contract.py`, `preview_vm.py` (no match lookup without words), `widgets/result_delegate.py`, `row_paint.py`, `views/search_page.py`, `gui/actions.py`, texts EN + VI draft, tests.
- Decisions: D-080, D-084.

## 2026-12-11 · M11-T07 Search options in the app's view model
- What: the app's search view model knows every search option: match type, accents, OCR typos, quick period, type, folder and sort.
  - A quick period fills From/To; editing the dates by hand clears the period.
  - It counts the options that differ from the defaults (the badge of the coming Advanced panel), writes the "Filtered: …" line, names the controls that are not allowed now with their tooltip, and resets everything with Reset all (Group by file is kept).
  - Searches, grouped searches, recent and saved searches and the Excel export carry the match type, sort and period, so an export matches the results on screen. A saved "last quarter" search is resolved against today when it is rerun.
  - No widget change yet: the panel comes in M11-T14, browse in the app in M11-T13 (D-084).
- Files: `gui/viewmodels/search_options.py`, `search_contract.py` (new; protocols moved out of `search_vm.py`, re-exported), `search_vm.py`, `saved_searches_vm.py`, `gui/actions.py`, `services/export.py`, `services/search.py` (`period_bounds` re-export), `[advanced]` texts in `en.toml` / `vi.toml`, tests (old fakes take the new keyword parameters).
- Decisions: D-080, D-084.

## 2026-12-10 · M11-T06 Stable JSON output and exit codes
- What: scripts and AI agents get a JSON contract.
  - `search --json` (pages, files and browse views) and `status --json` carry `schema_version: 1`. Search also echoes the query and the options used (`query`: text, mode, match, sort, folder, types, dates, snippets).
  - Every result also has its file name, folder and modified date.
  - [docs/cli-json.md](cli-json.md) lists every key with its type. A test compares real output with it for every match type, browse and `--no-snippets`. Keys are only added, so existing readers keep working.
  - `docsearch search` exits 5 when it finds nothing (D-083). 0 found, 2 bad query or option, and 1, 3, 4 are unchanged. The JSON is printed before the exit.
- Files: `cli/output.py` (`ExitCode.NO_RESULTS`, `JSON_SCHEMA_VERSION`), `cli/commands/search_*.py`, `status_cmd.py`, `domain/models.py` (modified time on hits), `index/search_queries.py`, `services/search_support.py`, `docs/cli-json.md` (new), tests (no-result exits now 5; exact key lists include the new keys); dev guide, CLI skill.
- Decisions: D-081, D-083.

## 2026-12-10 · M11-T05 CLI options
- What: `docsearch search` gets `--match all|any|phrase|prefix|contains`, `--sort relevance|newest|oldest`, `--limit N` (1–100 per page) and `--no-snippets` (no document text in plain or JSON output).
  - A search with no words but a filter lists the matching files, newest first (`docsearch search --type pdf "date:last-month"`), and `open N` opens file N at page 1.
  - When an option is not the default, a line `Options: …` names the match type, sort and dates in use. Without new options the output is unchanged.
  - A bad value or combination exits with 2 and a plain message.
- Files: `cli/commands/search_cmd.py`, `search_print.py`, `search_flat.py` (new), `search_browse.py` (new), `services/search.py` and `search/browse.py` (results carry the filters used), tests; dev guide, README.
- Decisions: D-080.

## 2026-12-10 · M11-T04 Search service, saved searches and results cache
- What: the search service takes the new options; the command line and the app use them in the next tasks.
  - `search` and `search_files` take a match type, a sort order and a quick period. A quick period sets the From/To dates, and a `date:` or `year:` typed in the box still wins.
  - New `is_browse` and `browse`: a search with no words but a filter lists the matching files.
  - Saved and recent searches keep the match type, sort and quick period. A saved "last quarter" search is worked out again on the day it runs. Searches saved before this version load as All words, relevance, no period (migration 0009, an index upgrades itself on open).
  - `open N` also works after a browse: the file opens at page 1. Each search replaces the remembered results, so two searches never share them.
- Files: `domain/search_spec.py` (`SearchOptions`), `domain/saved_search.py`, `services/search.py`, `services/search_support.py` (new; hit and snippet building moved here), `services/saved_searches.py`, `services/opening.py`, `index/saved_searches.py`, `index/migrations/0009_saved_search_options.sql`, tests (schema version 9).
- Decisions: D-080.

## 2026-12-10 · M11-T03 Browse by date and sort
- What: two engine features; the default search is unchanged.
  - **Browse:** a search with no words but a date, folder or type filter lists the matching files (newest first, paged in the database, no snippet). With no words and no filter it still says "nothing to search for". Only files with stored pages are listed.
  - **Sort:** results, flat or grouped by file, can be ordered by relevance (default), newest or oldest by the file's modified date. Matches found only through OCR-typo matching stay after the exact matches.
  - Migration 0008 adds an index on the files' modified time, so a browse reads the newest files straight from it (checked with a query-plan test). An existing index upgrades itself on open; nothing is re-indexed.
  - The service, CLI and app use this in later tasks.
- Files: `domain/search_spec.py` (`SortOrder`, `BrowsedFile`, `FilterSpec.is_empty`), `search/browse.py`, `search/engine.py`, `search/file_groups.py`, `index/browse_queries.py`, `index/scope_sql.py`, `index/search_queries.py`, `index/migrations/0008_files_mtime_idx.sql`, tests (schema version 8).
- Decisions: D-080.

## 2026-12-10 · M11-T02 Quick periods and quarters
- What: the `date:` filter also takes a month (`date:2024-03`), a quarter (`date:2024-Q3`, Q1 = Jan–Mar) and quick periods: `today`, `last-7-days`, `this-month`, `last-month`, `this-quarter`, `last-quarter`, `this-year`, `last-year` (calendar periods, on the file's modified date).
  - A wrong value gets a message that lists every accepted form. Existing `date:` and `year:` forms behave as before.
  - "Today" is passed in, so quick periods are tested on fixed dates (year and quarter boundaries, leap years). The CLI and the app offer the same periods in later tasks.
- Files: `domain/search_spec.py` (`Period`), `search/periods.py` (new), `search/errors.py` (new, `QueryError` moved), `search/query.py`, tests.
- Decisions: D-080.

## 2026-12-10 · M11-T01 Match types in the search engine
- What: besides the default (all words), the search engine and service can match **any word**, an **exact phrase**, words that **start with** the typed letters (at least 2), or text that **contains** the typed characters anywhere, also inside a word (at least 3, accents ignored, on the existing trigram table).
  - Combinations that cannot work (contains + exact accents, OCR typos + anything but all words) give a plain error.
  - Amounts and codes are expanded only for all words and any word.
  - Highlights mark the whole words matched by starts-with and contains.
  - The default search is unchanged. The CLI and the app get the option in later tasks.
- Files: `domain/search_spec.py`, `search/query.py`, `search/fts.py`, `index/search_queries.py`, `text/snippet.py`, `services/search.py`, tests.
- Tooling: plan lint asks for a brief only for tasks that have started, so briefs can be written just in time (D-082).
- Decisions: D-080, D-082.

## 2026-12-10 · M10-T09 App icon
- What: DocSearch has its own icon: a white page with a magnifying glass on a blue rounded square.
  - It is used for the window, both programs (`DocSearch.exe`, `docsearch-cli.exe`), the setup program and its shortcuts.
  - The tray shows the same icon with a small dot in the state colour (idle, working, paused, problem) instead of a plain coloured circle.
  - The icon is drawn in code. The build writes a multi-size `.ico` (16–256 px) to the git-ignored `build/icon/`, so no image file is committed.
- Files: `gui/icons.py`, `gui/theme/tokens.py`, `gui/app.py`, `scripts/make_app_icon.py`, `scripts/build.ps1`, `scripts/installer.ps1`, `build/build_config.py`, `build/docsearch.spec`, `build/installer.iss`, `.gitignore`, tests.
- Decisions: D-079.

## 2026-12-10 · M10-T08 Scan folders marked system; no stop when two indexers meet
- What: fixes for an install that found no files on a second PC.
  - Folders that Windows marks *system* are now read. Folders with a custom icon carry that mark, and before they were skipped with everything inside. Hidden folders and files are still skipped, and each skip is logged.
  - When the app's background indexer and `docsearch index` save the same new file, the second one now updates the saved row instead of stopping with "duplicate path".
  - `docsearch index` refuses to run while the app is indexing, and says to use **Update now**.
  - The log warns when a source folder ends a run with no indexed file.
- Files: `scanning/walker.py`, `services/indexing_writes.py`, `services/indexing.py`, `cli/commands/index_cmd.py`, tests, user guide EN + VI.
- Decisions: D-078.

## 2026-12-10 · M10-T07 Always-on diagnostic log with resource metrics
- What: DocSearch now always writes a log that a user can send when something goes wrong.
  - Before, nothing was logged unless the CLI ran with `--verbose`, so an install that found no files gave no clue why.
  - The desktop app, the CLI and the background indexer write to `%LOCALAPPDATA%\DocSearch\logs\docsearch-YYYY-MM-DD.log`.
  - The log holds start-up details, each source folder and whether it exists, every hidden or system folder that was skipped, per-folder and run totals, and errors with tracebacks.
  - There is one file per day. Files are deleted after 30, 90 or 120 days (`log_keep_days`, default 90), and a day's file stops taking routine lines at 20 MB.
  - `metrics` lines record RAM (current, peak, private) and CPU share of the app and of the indexer with its OCR workers, plus the machine's load. They are written at start, every 5 minutes, after each pass and at stop. Each run's line gives its duration and files per second.
  - It holds no document text and no search words.
  - The **Activity** page has a new box showing how much memory and processor time DocSearch uses in total (app, indexer and OCR workers), and how busy the computer is. It updates every 2 seconds while the page is open.
- Files: `common/logging.py`, new `services/diagnostics.py`, `services/metrics.py`, `platform/resources.py`, `platform/power.py`, `config/settings.py`, `config/loader.py`, `cli/app.py`, `cli/context.py`, `cli/output.py`, `gui/app.py`, `gui/indexer_process.py`, `services/daemon.py`, `services/indexing.py`, `scanning/walker.py`, `tests/conftest.py`, tests, user guide EN + VI.
- Decisions: D-077.

## 2026-12-08 · M10-T06 Draft GitHub release of the installer
- What: the first GitHub installer build passed.
  - The workflow can now put the installer and its SHA-256 file on the Releases page as a **draft**, which the owner checks and then publishes.
  - A draft is made for every milestone tag, and for a manual "Run workflow" when the new **Make a draft release** box is ticked.
  - Only the small release job may write to the repository. It runs no project code. The build job stays read-only.
- Files: `.github/workflows/installer.yml`, `tests/test_ci_workflow.py`, `docs/dev-guide.md`, `docs/roadmap.md`, `docs/plan/README.md`, `README.md`.
- Decisions: D-076 (amends D-075).

## 2026-12-07 · M10-T05 Fix the first GitHub run (Tesseract install, readable failures)
- What: the first GitHub installer build stopped because the Tesseract installer did not put `tesseract.exe` in the requested folder. The fetch script now waits for it in the requested folder, Program Files or the folder Tesseract registers, checks it is the pinned version and copies it into place. Every failure is shown as a workflow annotation (readable on the run page without signing in), an unexpected error is reported with its message, downloads are retried three times, and each input gets a progress line. Pushed with the owner's approval outside a milestone gate so the workflow can be re-run.
- Files: `scripts/fetch_build_inputs.ps1`, `tests/test_build_inputs.py`.
- Decisions: D-075.

## 2026-12-07 · M10-T04 Gate: installer build in CI – M10 done
- What: M10 closed. On the build PC the fetch script downloaded all seven pinned inputs into an empty folder and verified every hash; a wrong hash stopped it and left no file; `build.ps1` and `installer.ps1` with exactly those inputs gave BUILD OK and INSTALLER OK; a fresh environment from `requirements-dev.lock` imports the app, PySide6 and PyInstaller; workflow tests and `scripts/check.ps1` pass. The first GitHub run starts with the `M10-done` push. Gate report in `docs/plan/M10-ci-installer.md`.
- Files: `docs/plan/M10-ci-installer.md`, `docs/plan/README.md`, `README.md`.
- Decisions: D-075.

## 2026-12-07 · M10-T03 Developer and public docs
- What: the developer guide has a section "Build inputs and CI (M10)" – the pinned inputs list, fetching them locally, updating an input and its hash, the Python lock, how the GitHub workflow runs and where its artifact is (90 days, not a public release). The build and OCR setup sections point to the fetch script instead of manual downloads; `tessdata_best` stays documented for accuracy experiments. README "For developers" mentions the CI build; no download is promised.
- Files: `docs/dev-guide.md`, `README.md`.
- Decisions: D-075.

## 2026-12-07 · M10-T02 The GitHub workflow
- What: `.github/workflows/installer.yml` builds the app and compiles the installer on a Windows runner when a milestone tag `M*-done` is pushed or "Run workflow" is pressed: Python 3.12 venv from `requirements-dev.lock`, build inputs through `fetch_build_inputs.ps1 -Install`, `build.ps1` with those inputs, `installer.ps1`, then the installer and its SHA-256 as an artifact for 90 days (no public release). Read-only token, no secrets, actions pinned to commit SHAs. Tests check triggers, permissions, pins, step order and the artifact.
- Files: `.github/workflows/installer.yml`, `tests/test_ci_workflow.py`.
- Decisions: D-075.

## 2026-12-07 · M10-T01 Pinned build inputs and the fetch script
- What: `build/build-inputs.json` pins every build input (SumatraPDF 3.6.1, 7-Zip 26.06, Tesseract 5.4.0.20240606, Inno Setup 6.7.3, eng/vie/osd fast language data) to its official URL and SHA-256. `scripts/fetch_build_inputs.ps1` downloads them, refuses and deletes any file whose hash differs, keeps verified copies, extracts the 7-Zip console from its MSI without installing, installs Tesseract and Inno Setup only with `-Install` (CI), and prints the `build.ps1` arguments. Tried on the build PC: all seven inputs downloaded and verified; a wrong hash stops with `FETCH FAILED` and leaves no file. `requirements-dev.lock` refreshed to the exact packages of the build (PySide6, PyInstaller added); notices versions corrected (7-Zip 26.06, SumatraPDF 3.6.1).
- Files: `build/build-inputs.json`, `scripts/fetch_build_inputs.ps1`, `tests/test_build_inputs.py`, `requirements-dev.lock`, `THIRD_PARTY_NOTICES.md`.
- Decisions: D-075.

## 2026-12-07 · M9-T05 Gate: installer prerequisites and archive extraction – M9 done
- What: M9 closed. The setup compiles (Inno Setup 6.7.3, 135 MB) with SumatraPDF and 7-Zip inside and was run on a Windows account: it installed SumatraPDF per user with its update check off when offered, and with the final rule (D-074) it skips SumatraPDF because Chrome is the PDF program; a PDF result opened at its page in Chrome. Archive extraction passed every gate check through the development, packaged and installed command line. Full checks and the slow suites pass. Gate report in `docs/plan/M9-installer-prereqs.md`. README status updated.
- Files: `docs/plan/M9-installer-prereqs.md`, `docs/plan/README.md`, `README.md`.
- Decisions: D-072, D-073, D-074.

## 2026-12-07 · M9-T13 Open a PDF at its page in the user's default PDF program
- What: a PDF result opens in the program Windows uses for PDFs (new `platform/file_assoc.py`, `AssocQueryStringW`): SumatraPDF gets `-page N`; Chrome, Edge, Firefox and Brave get the file URL with `#page=N`; other programs open the file at page 1. SumatraPDF on disk is used only when no program is registered for PDF. CLI `open` help and both user guides describe it. Owner request for security (use the user's own, self-updating PDF program).
- Files: `src/docsearch/platform/file_assoc.py`, `src/docsearch/platform/opener.py`, `src/docsearch/cli/commands/open_cmd.py`, `tests/unit/platform/`, `docs/user-guide.md`, `docs/user-guide.vi.md`.
- Decisions: D-074.

## 2026-12-07 · M9-T12 Setup offers SumatraPDF only when no PDF program is registered
- What: the setup skips the SumatraPDF page when SumatraPDF is found or any program is registered for `.pdf` (the user's choice, the `.pdf` default program, or any "open with" entry – browsers count). On most PCs the page no longer appears. Both user guides and the README say so. Compiled with Inno Setup 6.7.3. Owner request for security (an installed copy has its update check off).
- Files: `build/installer.iss`, `tests/test_installer_config.py`, `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`.
- Decisions: D-074.

## 2026-12-07 · M9-T11 User-facing text for archives
- What: both user guides have a new section 8 "Extract archives (.zip, .7z, .rar)" (where the button is, what the dialog shows, where files go, the guarantees, check for new files afterwards) and a table of the archive reasons with what to do in "Common problems" (now section 11; later sections renumbered). README lists archive extraction as a feature and shows `docsearch extract-archives --dry-run`. The guide test expects 12 sections. Vietnamese wording awaits owner review.
- Files: `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`, `tests/unit/test_user_guide.py`.
- Decisions: D-073.

## 2026-12-07 · M9-T10 Desktop app: "Extract archives…" action
- What: a "Extract archives…" button on the Overview tab opens a dialog that looks for archives in the background, shows the counts, total size and the promise that nothing is overwritten, extracts after confirmation with progress and a Stop button, and ends with a summary by reason and "Check for new files now". It uses the same `ArchiveService` as the CLI; a test shows both report the same numbers on the same folder. The summary helpers (skipped/failed totals, failed rows, megabytes) moved to `domain/archives.py`, shared by CLI and GUI. The screenshot harness captures the new dialog. Vietnamese texts await owner review.
- Files: `gui/viewmodels/archives_vm.py`, `gui/views/archives_dialog.py`, `gui/views/overview_page.py`, `gui/views/main_window.py`, `gui/app.py`, `gui/container.py`, `gui/i18n/*.toml`, `domain/archives.py`, `cli/commands/extract_archives_cmd.py`, tests, `.claude/skills/docsearch-gui-screenshot/`.
- Decisions: D-073.

## 2026-12-07 · M9-T09 CLI command `extract-archives`
- What: `docsearch extract-archives [ROOTS...] [--dry-run] [--yes]` shows the plan (counts by action, total size, where files go), asks to confirm, extracts with a progress line, and prints the result by reason; `--dry-run` writes nothing; `--json` gives the plan and summary. Exit 0 when nothing failed, 1 when an archive failed, 2 on bad input. Tried end to end on a generated folder: a Vietnamese-named ZIP extracted, an unsafe ZIP refused with nothing written, a second run skipped the extracted archive.
- Files: `cli/commands/extract_archives_cmd.py`, `cli/app.py`, `tests/unit/cli/test_extract_archives_cmd.py`, `docs/dev-guide.md`.
- Decisions: D-073.

## 2026-12-07 · M9-T08 Archive service and the extraction table
- What: `ArchiveService` (in the container, shared by CLI and GUI) finds `.zip`, `.7z` and `.rar` files under the roots by their magic bytes and plans one action per archive (extract, already extracted, folder with the same name exists, changed since extracted); `plan` writes nothing. `extract` removes leftovers from a crash, checks free space, extracts each archive atomically into a new folder next to it, extracts nested archives up to 3 levels, and records every result in the new `archive_extractions` table (migration 0007), so an unchanged archive is never extracted twice. One failing archive never stops the run; its reason is recorded there, never in the indexing problems. A following index run finds the extracted documents (integration test).
- Files: `index/migrations/0007_archive_extractions.sql`, `index/archive_repository.py`, `services/archives.py`, `services/archive_plan.py`, `services/archive_run.py`, `services/archive_errors.py`, `services/container.py`, `domain/archives.py`, tests (unit, integration, schema version 6 → 7), `tests/test_architecture.py`, `docs/architecture.md`.
- Decisions: D-073.

## 2026-12-07 · Skill fix: commit tool survives a failing hook with Windows console output
- What: `commit_tool.py task` crashed when the pre-commit hook failed and printed bytes in the Windows ANSI code page, which skipped its undo step and left a ledger entry behind, so a re-run was refused. Git output is now decoded with replacement characters and the ledger/STATE edits are undone on any failure. Found while committing M9-T07 (the hygiene hook rightly flagged a constant named like a password; renamed).
- Files: `.claude/skills/docsearch-commit/scripts/commit_tool.py`, `.claude/skills/docsearch-commit/tests/test_commit_tool.py`.

## 2026-12-07 · M9-T07 7z and RAR through the bundled 7-Zip console
- What: `.7z` and `.rar` archives are listed and extracted by the 7-Zip console (`7z.exe` + `7z.dll`) that the build bundles under `_internal\docsearch\tools\7zip\` (found there first, then PATH, then Program Files). The listing runs first so the safety checks see every member before anything is written; 7-Zip runs as a hidden child process with a timeout, a dummy password (never a prompt) and closed input; extraction must end with exit 0; the extracted tree is checked for links and size afterwards. The build requires the two files and 7-Zip's `License.txt`, checks `7z.exe` is 64-bit, smoke-runs `7z i`, and the notices list 7-Zip with the unRAR restriction. A test-only RAR5 writer builds RAR fixtures. The real-tool tests (`sevenzip` marker) skip on this PC until the official 7-Zip is installed.
- Files: `archives/sevenzip_tool.py`, `archives/sevenzip_reader.py`, `archives/__init__.py`, `common/errors.py`, `pyproject.toml`, `docsearch_testkit/rar5.py`, `build/build_config.py`, `build/docsearch.spec`, `scripts/build.ps1`, `scripts/gen_notices.py`, `THIRD_PARTY_NOTICES.md`, `docs/dev-guide.md`, tests.
- Decisions: D-073.

## 2026-12-07 · M9-T06 Archive readers: protocol, safety checks, ZIP
- What: new infrastructure package `docsearch.archives`: an `ArchiveReader` protocol and registry, a ZIP reader (stdlib `zipfile`; Office/OpenDocument files are never treated as archives; legacy member names read as UTF-8, else cp1258, then NFC), safety checks that refuse a whole archive before anything is written (paths that leave the folder, drive letters, Windows-forbidden or reserved names, links, duplicate names, encrypted members, more than 20,000 members, 4 GB or a 200:1 ratio), a free-space check, and an atomic writer (hidden partial folder renamed when complete; files created with exclusive mode, so nothing is ever overwritten). Eight new `FailureReason` codes with VI/EN texts. Limits are defaults on `Settings.archives`, not yet settable in `config.toml`.
- Files: `archives/` (`base.py`, `safety.py`, `writer.py`, `zip_reader.py`), `domain/archives.py`, `domain/enums.py`, `common/errors.py`, `config/settings.py`, `gui/i18n/*.toml`, `pyproject.toml`, `docsearch_testkit/archives.py`, `tests/unit/archives/`, `tests/unit/domain/test_enums.py`.
- Decisions: D-073.

## 2026-12-07 · M9-T04 User-facing text for the installer
- What: the user guide (EN + VI) has an "Installing" part: Windows 10/11 64-bit, no administrator rights except the optional firewall prompt, the SumatraPDF page and what unticking or a failed install means, nothing downloaded. README requirements say 64-bit and that the installer offers SumatraPDF with your approval. Installer labels are in italics (the guide test allows bold only for app screen texts). Vietnamese wording awaits owner review.
- Files: `docs/user-guide.md`, `docs/user-guide.vi.md`, `README.md`.
- Decisions: D-072.

## 2026-12-07 · M9-T03 Installer: Windows check and the SumatraPDF approval page
- What: the setup refuses Windows older than 10 (`MinVersion=10.0`). When SumatraPDF is not found (the app's folders or its uninstall key), a "Recommended extra: SumatraPDF" page after Tasks offers it, ticked by default. On approval the copy inside the setup is extracted to the temp folder and run silently for the current user (`-install -s`, no administrator rights); after a successful install, and only when SumatraPDF has no settings file yet, its update check is turned off. A failed install is noted on the Finished page and never fails the DocSearch install. `scripts/installer.ps1` stops clearly without `dist\prereq\SumatraPDF-install.exe`. Not compiled yet (Inno Setup is an owner input; the M9 gate compiles it).
- Files: `build/installer.iss`, `scripts/installer.ps1`, `tests/test_installer_config.py`.
- Decisions: D-072.

## 2026-12-07 · M9-T02 The build carries the SumatraPDF installer and its licence
- What: `scripts/build.ps1` takes SumatraPDF's 64-bit installer as a build input (`-SumatraInstaller`, default under `%LOCALAPPDATA%\DocSearchDev\sumatra\`), fails clearly when it is missing or not a Windows program, never runs it, and copies it to `dist\prereq\` outside the app folder (a check fails the build if any SumatraPDF file ends up inside `dist\DocSearch`). The notices list SumatraPDF (GPL-3.0) with the version from the installer's version resource; `licenses/GPL-3.0.txt` ships with the app. The dev guide says where the installer comes from.
- Files: `scripts/build.ps1`, `build/build_config.py`, `scripts/gen_notices.py`, `licenses/GPL-3.0.txt`, `THIRD_PARTY_NOTICES.md`, `tests/test_build_config.py`, `docs/dev-guide.md`.
- Decisions: D-072.

## 2026-12-07 · M9-T01 The app finds a per-user SumatraPDF
- What: a PDF result also opens at its page when SumatraPDF is installed for the current user only (`%LOCALAPPDATA%\SumatraPDF`, where its own installer and the M9 setup put it). Search order: PATH, the per-user folder, Program Files, Program Files (x86).
- Files: `platform/opener.py`, `tests/unit/platform/test_opener.py`.
- Decisions: D-072.

## 2026-12-07 · M8-T10 Gate: UI refresh
- What: M8 closed. Gate passed: themed screens (vi, en, forced dark scheme, 1280×720) reviewed with the screenshot harness, which now also captures the preview of a PDF and a Word result; Overview = `docsearch status`; grouped/flat CLI parity; Word layout preview cached 0.15 s (first 5.7 s) on page 40 of a 45-page file; three clean full-check runs; slow/OCR/Windows suites pass after fix tasks M8-T18/T19.
- Files: `docs/plan/M8-ui-refresh.md` (gate result), `docs/plan/README.md`, `README.md`, `.claude/skills/docsearch-gui-screenshot/` (preview screens, `--dark`).

## 2026-12-07 · M8-T20 A code that contains a number is searched only as itself
- What: searching for an identifier such as `HĐ.01.XY1234567890.05.010124` no longer also matches every page that contains "01": a query word gets its date/amount/code alternatives only when it is wholly such a value (`15/03/2024`, `1.500.000`, `MST:…` still do). On the owner's samples the reported search went from 39 hits to the 8 pages that really contain the code. Index unchanged, no re-index. Test data replaced with fictional codes.
- Files: `text/finance.py`, `search/query.py`, `text/snippet.py`, tests in `tests/unit/text/`, `tests/unit/search/test_query.py`, `tests/unit/test_preview_service.py`.
- Decisions: D-071.

## 2026-12-07 · M8-T19 Responsiveness scenario B: timeout from measurements
- What: the real-OCR responsiveness test gives the whole OCR run 150 s (measured history in the code) and prints pages per second; the criterion stays a window stall under 100 ms (measured 1.6 ms).
- Files: `tests/gui/test_responsive.py`.

## 2026-12-07 · M8-T18 OCR pass: no re-queue of a result still on its way
- What: when the OCR queue looks finished, pass 2 now waits until no result has arrived for 2 s before re-queuing jobs whose result is missing, so a page whose result was still in transit is no longer OCR'd a second time (found by the OCR memory test: 13 pages stored for 12).
- Files: `services/ocr_pass.py`, `services/ocr_grace.py`, `tests/unit/services/test_ocr_pass_drain.py`.
- Decisions: D-040 (unchanged for really lost results).

## 2026-12-06 · M8-T15 User guide for staff (Vietnamese and English)
- What: a plain-language user guide in Vietnamese (`docs/user-guide.vi.md`) and English (`docs/user-guide.md`), same 11 sections, button names taken from the app, pictures from the synthetic screenshot run. A Help (?) button in the top bar shows the guide in the UI language in a window inside the app (D-070); the guides and pictures are bundled in the build; README links both.
- Files: `docs/user-guide*.md`, `docs/img/gui/guide-*.png`, `gui/{help,actions,app}.py`, `gui/views/{help_window,top_bar,main_window}.py`, `gui/theme/tokens.py`, `services/opening.py` (`read_text`), `common/paths.py` (`docs_dir`), i18n, `build/{build_config.py,docsearch.spec}`, tests `tests/unit/test_user_guide.py`, `tests/gui/test_help_button.py`.
- Decisions: D-070.

## 2026-12-06 · M8-T09 Docs and README
- What: README now lists the Overview tab, results grouped by file and the original-layout Word preview, and shows a short command-line example with grouped output. Architecture describes the M8 shell (top bar + Overview/Search/Activity pages), the theme module, painted charts, grouped search and the data folder contents; dev-guide has a "Desktop app look" section (theme tokens, screenshot command, `--group/--no-group`); requirements list the tabs and Overview/`status` parity.
- Files: `README.md`, `docs/architecture.md`, `docs/dev-guide.md`, `requirements/DocSearch.md`.
- Decisions: D-065, D-066, D-067 (described, unchanged).

## 2026-12-06 · M8-T14 Original-layout preview for Word files
- What: Word files (.docx, .doc) are previewed as their real pages (made by Word once, then cached) with the matches highlighted, instead of plain text. The first view of a file shows "Preparing original layout…"; if Word is missing or the file cannot be laid out, the text preview is shown with a short note. Excel files keep the text preview.
- Files: `services/{preview,preview_layout,preview_words,preview_boxes,preview_result,container}.py` (preview split into small modules), `gui/viewmodels/preview_vm.py`, `gui/widgets/preview.py`, `gui/i18n/{en,vi}.toml`, tests in `tests/unit/`, `tests/gui/`, `tests/windows/test_word_layout_preview.py`; `docsearch-gui-screenshot` `gui_shots.py` now retries removing its work folder (Windows file locks).
- Decisions: D-067.

## 2026-12-06 · M8-T13 Word PDF rendering and preview cache
- What: Word can now turn a document into a PDF (opened read-only, macros off), and a preview cache in the app data folder keeps these PDFs (hashed names, no file names; valid only while the original is unchanged; oldest removed above 500 MB). The indexer drops cached PDFs of changed, moved and deleted files. Used by the original-layout Word preview (next task).
- Files: `platform/word_com.py`, `services/preview_cache.py`, `services/{indexing,indexing_events,container}.py`, `tests/extractors/test_word_pdf_export.py`, `tests/unit/services/{test_preview_cache,test_indexing_forgets_preview}.py`, `tests/windows/test_word_pdf_real.py`.
- Decisions: D-067.

## 2026-12-06 · M8-T12 Grouped result list in the Search tab
- What: the Search tab lists each matching file once (badge, name, number of matches, folder and matching pages, best snippet); a click on the arrow (or Right/Left) shows or hides its matches, and each match opens its own page in the preview. A "Group by file" box switches to the old one-row-per-page list and is remembered (`group_by_file` in the config). The filter row now uses two lines so the window fits a 1280 px wide screen.
- Files: `config/{settings,loader}.py`, `gui/container.py`, `gui/viewmodels/{search_vm,result_model,grouped_rows}.py`, `gui/views/{filter_bar,search_page}.py`, `gui/widgets/{result_list,result_list_view,result_delegate,grouped_delegate,row_paint}.py`, `gui/i18n/{en,vi}.toml`, tests in `tests/gui/`.
- Decisions: D-066.

## 2026-12-06 · M8-T17 Fix order-dependent (flaky) tests
- What: found why the main test run failed now and then: Qt tests outside the GUI step left work on Qt's thread pool that later wrote into other tests' data folders. All `tests/gui` tests now run in the GUI step, and a guard fails any test that leaves threads, processes or Qt work running. Main suite green 5 runs in a row.
- Files: `tests/conftest.py`, `tests/gui/conftest.py`, `docs/dev-guide.md`.
- Decisions: D-069.

## 2026-12-06 · M8-T11 Search results grouped by file (service + CLI)
- What: `docsearch search` now lists each matching file once, with its matching pages ("pages 3, 7, 12"), ranked by its best page (exact matches before OCR-typo matches). `--no-group` gives the old one-entry-per-page list; `--json` has one entry per file; `docsearch open N` opens file N at its best page.
- Files: `domain/models.py`, `search/{engine,file_groups}.py`, `index/search_queries.py`, `services/search.py`, `cli/commands/{search_cmd,search_print}.py`, new tests in `tests/unit/{index,search,services}/` and `tests/integration/test_cli_search_grouped.py`; existing per-page tests now pass `--no-group`.
- Decisions: D-066.

## 2026-12-06 · M8-T16 Visual fixes from the screenshot review
- What: the app now uses one Qt style and a light colour set from the theme, so it looks the same in Windows light and dark mode (no dark page, preview or settings areas). Check boxes have a clear box and fill blue when ticked. Settings opens at least 560 px wide and the wizard 640 px, so no field is cut off.
- Files: `gui/theme/{__init__,tokens,stylesheet}.py`, `gui/views/{settings,wizard}.py`, `gui/widgets/preview.py`, `tests/gui/test_theme.py`, `tests/gui/test_dialog_look.py`.
- Decisions: D-068.

## 2026-12-05 · M8-T08 GUI screenshot harness (new skill `docsearch-gui-screenshot`)
- What: one command builds a fictional index, opens the desktop app on it without showing a window and saves a PNG of every tab and dialog to `reports/screens/` (git-ignored), in Vietnamese or English. Used for every UI review. `skill_lint` now honours the documented "requires venv" exemption (network imports stay banned).
- Files: `.claude/skills/docsearch-gui-screenshot/{SKILL.md,scripts/gui_shots.py,tests/test_gui_shots.py}`, `.claude/skills/docsearch-skill-authoring/{scripts/skill_lint.py,tests/test_skill_lint.py}`, `.gitignore`, `CLAUDE.md`, `docs/dev-guide.md`.
- Decisions: first screenshot review found dark areas in Windows dark mode, faint check boxes and a clipped Settings dialog → D-068, task M8-T16.

## 2026-12-05 · M8-T07 Dialogs in the new style
- What: Settings, the first-run wizard, the Activity tab, the problems list, the status bar and the "index incomplete" banner use the new look: grouped cards (Settings: Folders, Schedule, Scanned files, Other), blue main buttons (OK, Next, Finish, Retry all), quiet grey table headers and status text, and a highlighted notice banner.
- Files: `gui/views/{settings,wizard,activity_page,summary_banner}.py`, `gui/widgets/{problem_list,status_bar}.py`, `gui/theme/stylesheet.py`, `gui/i18n/{en,vi}.toml`, `tests/gui/test_dialog_look.py`.

## 2026-12-05 · M8-T06 Overview tab
- What: a new Overview tab (first in the bar; the app still opens on Search) shows four number tiles (files, pages, OCR waiting, problems), donut charts of files by type and by state, and a bar chart of the most common problems. The numbers are the same as `docsearch status`; they refresh only while the tab is shown. An empty index shows a hint with a button to Settings.
- Files: `gui/viewmodels/overview_vm.py`, `gui/views/overview_page.py`, `gui/views/main_window.py`, `gui/container.py`, `gui/app.py`, `gui/i18n/{en,vi}.toml`, `tests/gui/test_overview_vm.py`, `tests/gui/test_overview_page.py`.

## 2026-12-05 · M8-T05 Search tab as cards
- What: the Search tab is laid out as white cards: a search card with a blue Search button and the filters, then saved searches (collapsible), results and preview side by side. Result rows show a coloured file-type badge, the name in bold, folder and page in grey, and the snippet with matches in bold; long text is cut with "…". Search still runs only on Enter or the button.
- Files: `gui/views/{search_page,filter_bar,preview_split}.py`, `gui/widgets/{result_list,saved_searches_panel}.py`, `gui/theme/{tokens,stylesheet}.py`, `gui/i18n/{en,vi}.toml`, `tests/gui/test_search_page_look.py`.

## 2026-12-05 · M8-T04 App shell: top bar and tabs
- What: the main window has a top bar (app name, Search / Activity tabs, settings, language) instead of the menu bar and toolbar. Search is the default tab; the activity window is now the Activity tab; export and save are buttons on the search page; the tray and Ctrl+Alt+F bring up the Search tab.
- Files: `gui/views/{top_bar,search_page,filter_bar,activity_page,main_window,result_actions_view,saved_searches_view,settings}.py`, `gui/widgets/activity_window.py` (removed, moved to `activity_page.py`), `gui/app.py`, `gui/tray.py`, `gui/theme/stylesheet.py`, `gui/i18n/{en,vi}.toml`, `scripts/make_gui_screenshots.py`, `tests/gui/test_app_shell.py` and lookup updates in nine gui tests.

## 2026-12-05 · M8-T03 Chart and tile widgets
- What: building blocks for the coming Overview tab: a white card with a title, a coloured number tile, a donut chart with a legend and a horizontal bar chart, all drawn in the theme colours, with an empty state when there is no data.
- Files: `gui/widgets/card.py`, `gui/widgets/stat_tile.py`, `gui/widgets/donut_chart.py`, `gui/widgets/bar_chart.py`, `tests/gui/test_chart_widgets.py`.

## 2026-12-05 · M8-T02 Index breakdown for the Overview
- What: `docsearch status` now shows how many indexed files there are of each type (PDF, Word, Excel, …) and how many pages are stored; `--json` carries `files_by_kind` and `pages`. The coming Overview tab uses the same numbers.
- Files: `domain/status.py`, `index/status_queries.py`, `services/status.py`, `cli/commands/status_cmd.py`, `tests/unit/index/test_status_queries_kinds.py`, `tests/unit/services/test_status.py`, `tests/unit/cli/test_status_cmd.py`, `docs/dev-guide.md`.

## 2026-12-05 · M8-T01 Theme tokens and stylesheet
- What: one theme module now holds every colour, size and font of the desktop app and builds its stylesheet; the app applies it at start (light grey page, white rounded cards, blue accent). Tray, result-list and preview colours come from it; a test forbids colour literals elsewhere in the GUI.
- Files: `gui/theme/{__init__,tokens,stylesheet}.py`, `gui/app.py`, `gui/icons.py`, `gui/widgets/result_list.py`, `gui/widgets/preview.py`, `tests/gui/test_theme.py`.
- Decisions: D-065.

## 2026-12-05 · Fix: "Show in folder" and "Make searchable copy"
- What: Explorer now selects the file. Before, it opened Documents when the path had a space or a comma ("Show in folder"), and always after a searchable copy was made. A copy that pass 2 could not build is now reported as an error instead of a success.
- Files: `platform/opener.py`, `services/copies.py`, `tests/unit/platform/test_opener.py`, `tests/unit/platform/test_reveal_and_print.py`, `tests/integration/test_copies.py`.
- Decisions: D-063.

## 2026-12-05 · Search on Enter
- What: the window searches when Enter is pressed, no longer while typing. Filters and match mode still re-run at once.
- Files: `gui/views/main_window.py`, `tests/gui/test_main_window.py`, `tests/gui/test_responsive.py`, `requirements/DocSearch.md`, `README.md`.
- Decisions: D-062.

## 2026-12-05 · Fix: exact search for document numbers
- What: searching a code such as a contract number no longer highlights its pieces all over the page. The code (or a quoted phrase) is marked once, where its words appear together, and the snippet starts there.
- Files: `text/snippet.py`, `services/search.py`, `services/preview.py` (the preview follows the same rule), `tests/unit/text/test_snippet.py`, `tests/unit/test_preview_service.py`.
- Decisions: D-061.

## 2026-12-05 · M7 gate: later formats (passed)
- What: M7 gate passed. `.xlsx` was added as a plugin with no change in `services/`, `index/` or `search/`; check passes (one earlier full run had 2 failures that did not repeat and were not reproduced in two reruns, most likely timing under load). Format backlog recorded (`.xls`, `.csv`/`.txt`, `.rtf`, images; e-invoice XML belongs to 2.0). README now lists Excel files as searchable. The extra-language task (M7-T03) moved to the backlog (D-060).

## 2026-12-05 · M7-T01 .xlsx extractor
- What: Excel workbooks are now indexed and searchable: one unit per visible sheet (long sheets split), dates as DD/MM/YYYY, cached formula results, memory-safe streaming (60,000-row sheet under 50 MB growth). `*.xlsx` joins the default file types. Corrupt files raise the usual typed error; nothing in `services/`, `index/` or `search/` changed.
- Files: `extractors/xlsx.py`, `extractors/__init__.py` (one line), `config/settings.py` (default globs), `docsearch_testkit/xlsx_gen.py`, `tests/extractors/test_xlsx.py`, `tests/integration/test_xlsx_search.py`, `tests/fixtures/golden/generated.toml` (9 golden queries, recall 1.0).
- Decisions: D-059.

## 2026-12-05 · M6-T11 Gate: polish and packaging (passed with gaps)
- What: M6 gate passed except two items that need the owner: the installer has not been compiled and tried on a clean 8 GB Windows PC with the network disconnected, and no firewall-log review was done. check, windows, slow and ocr suites pass (one OCR throughput test misses its 60 s window on this machine today, also on the M5 commit, so not a regression; window stall stays under 35 ms). README status and roadmap updated.
- Release notes (M6): automatic check at start, folder watcher, nightly task with a "Last night" banner, optional auto-pause on battery or busy CPU, spelling-tolerance checkbox, `accuracy-report` command, private data folder and fuller "Delete index", one-folder Windows build with licence notices, installer script (tray autostart option, outbound firewall rules, clean uninstall).
- Decisions: D-057, D-058.

## 2026-12-05 · M6-T10 Installer
- What: `build/installer.iss` (Inno Setup, per-user) and `scripts/installer.ps1`: Start-menu and optional desktop shortcuts; option "Start DocSearch in the tray when I sign in" (sign-in entry runs `DocSearch.exe --tray`; the app now starts with its window hidden when `--tray` is given and a tray icon exists); option for the nightly check (same task name and command as the app's own scheduler); outbound-block firewall rules for both programs (the only step that asks for administrator rights; if declined the install still works and the last page says the rules were not added); uninstall removes shortcuts, sign-in entry, scheduled task and rules, then asks "Also delete your search index and searchable copies?" (default No, keeps `config.toml`, never touches the original files). Licence and notices ship in the install folder.
- Files: `build/installer.iss`, `scripts/installer.ps1`, `tests/test_installer_config.py` (21 static checks), `gui/app.py` (`--tray`), `tests/gui/test_smoke_flag.py`.
- NOT done: the installer is not compiled (Inno Setup 6 is not installed on this machine) and not tested on a clean VM; the [Code] section (Pascal) and the firewall elevation have never run. Pending the owner / gate.
- Open: SumatraPDF update check still not turned off (requirement); installer-created nightly task and `nightly_enabled` in `config.toml` can disagree until settings are saved; uninstall only finds the default data folder; installer is English only; the licence page shows the MIT `LICENSE` while D-009 mentions AGPL terms for the distributed program, check wording at the gate.

## 2026-12-05 · M6-T09 PyInstaller build
- What: `scripts/build.ps1` builds `dist/DocSearch/` (GUI `DocSearch.exe`, command line `docsearch-cli.exe`) with Tesseract, Vietnamese and English OCR data, translations, migrations and the licence texts, then smoke-tests it with the venv off PATH: `--help`, `search --help`, bundled Tesseract lists vie and eng, index and search of a tiny generated PDF, GUI `--smoke` exits 0. Size 470 MB. A frozen build now starts the indexer and nightly task through the CLI program; the OCR language-data folder follows `tessdata_model` (D-041 done).
- Files: `build/`, `scripts/build.ps1`, `scripts/gen_notices.py`, `THIRD_PARTY_NOTICES.md`, `licenses/`, `common/paths.py`, OCR wiring, `gui/app.py` (`--smoke`), tests.
- Not done: a run on a real machine without Python (part of the gate).
- Decisions: D-058.

## 2026-12-05 · M6-T08 Privacy hardening
- What: the data folder is restricted to the current Windows user (`icacls`, applied each time the app or CLI starts; a failure is logged as a warning and the app goes on). "Delete index" now removes the database, side files, searchable copies, caches and log files, keeps `config.toml`, and returns counts only. A test indexes canary words (one with Vietnamese diacritics), searches, hits a broken file and reads every log file: the canary never appears, while path and reason-code lines do.
- Files: `platform/acl.py`, `services/privacy.py`, `services/container.py`, `services/maintenance.py`, `common/paths.py`, settings view model, tests (`tests/test_privacy.py`, `tests/platform/test_acl.py`).
- Open: SumatraPDF's update check is NOT turned off. No verified offline way to do it was found, and writing another program's settings was not done. Owner/installer task: confirm the setting for the installed version (the requirement says it must be off) and document or set it in M6-T10.
- Known limit: deleting a log file that is held open by a live file handler fails (only the CLI `--verbose` mode has one).

## 2026-12-05 · M6-T07 Index encryption: measured and decided
- What: `platform/dpapi.py` (protect/unprotect with the Windows account key, tested on this PC) and `scripts/bench_encryption.py` (synthetic data, aggregate numbers). Result: whole-file DPAPI costs about 0.19 s at each start and stop on a 2.76 MB index and nothing per search, but its structural risks outweigh that; 1.0 keeps the plain index and documents BitLocker.
- Measurements: search p50 2.30 ms plain vs 2.17 ms sealed copy; DPAPI 0.067 s per MiB.
- Decisions: D-057.

## 2026-12-05 · M6-T06 `accuracy-report` command
- What: `docsearch accuracy-report GOLDEN.toml [--out DIR] [--json]` runs a golden list against the live index on the user's PC and writes `accuracy.json` and `accuracy.md` (default folder `reports/real` when present, else the app data `reports` folder). Console shows target verdicts, counts and failed query ids only, never snippets. Exit 0 targets met, 1 missed, 2 invalid golden file (names the field), 3 config/index error.
- Files: `services/accuracy.py` (the golden-to-search mapping moved here from the tests), `cli/commands/accuracy_cmd.py`, `cli/app.py`, tests.
- Limits: the completeness (silent-skip) target is not evaluated on the live index yet; only the three search targets. The folder of the golden file is the set root.

## 2026-12-05 · M6-T05 Fuzzy toggle in GUI
- What: the search box has a checkbox "allow small spelling differences" with a plain-language tooltip (vi + en). It switches the search to fuzzy mode and re-runs the query; it stays in step with the existing Match box. Per session only; a fuzzy search is remembered with its mode in recent/saved searches.
- Files: `gui/viewmodels/search_vm.py`, `gui/views/main_window.py`, i18n, `tests/gui/test_fuzzy_toggle.py`, `tests/gui/test_parity.py`.
- Measurements: 10 fuzzy queries (5 plain, 5 with a dropped diacritic) give identical ordered results in CLI and app.
- Open for owner: whether the Match box should keep its "Include OCR typos" entry now that the checkbox exists.

## 2026-12-05 · M6-T04 Auto-pause when busy or on battery
- What: optional setting (off by default) in Settings: reading of scanned pages pauses by itself while the PC runs on battery or the CPU is busy with other programs (limit 10-100 %, default 70 %; two busy readings in a row are needed), and resumes when that clears. The app's own reader processes are not counted as "busy". A pause you made yourself is never lifted by it; a pause it made is lifted when the indexer stops.
- Files: `platform/power.py`, `jobs/autopause.py`, `services/daemon.py`, config, settings view model/dialog, i18n, tests.
- Known issues (open): a pass paused on battery does not notice a stop request until the readers resume (same as a user pause today; `services/ocr_pass.py`); if you press Pause while the policy already holds its own pause it may resume later. Settings apply at the next indexer start.

## 2026-12-05 · M6-T03 Nightly scheduled run and morning summary
- What: Settings has "Check for new files every night" with a time (default 02:00, off by default). Saving registers or removes a per-user Windows scheduled task (`schtasks`, no administrator rights) that runs `docsearch index --scheduled`: one headless check, recorded as run kind `nightly`, quiet exit if the indexer is already running. The existing one-time "Last night: ..." banner (M5-T09) shows what it did.
- Files: `platform/scheduler.py`, `services/nightly.py`, `cli/commands/index_cmd.py`, config, settings view model/dialog, i18n, tests.
- Notes: a desktop app started during the scheduled pass can briefly overlap with it (point-in-time check, no lock). The planned new summary widget was not built; the M5-T09 banner already does that job.

## 2026-12-05 · M6-T02 Folder watcher
- What: while the indexer runs it watches every source folder (`watchdog`, one recursive observer per folder). Any change starts a targeted `watch` check on that folder after 3 quiet seconds; events are only a hint, the check re-reads the real state. A folder that goes offline is skipped and retried every 60 s. New setting `watch_folders` (default on) with a Settings checkbox (vi + en); it applies at the next indexer start. New dependency: `watchdog`.
- Files: `scanning/watcher.py`, `services/daemon.py`, config, settings view model/dialog, i18n, tests.
- Measurements: real-folder test sees create, modify, delete and rename within 5 s (0.2 s debounce).
- Note: the checkbox was added by the orchestrator after review (the brief's file list had omitted it).

## 2026-12-05 · M6-T01 Start-up check
- What: the indexer's first pass after it starts is recorded as run kind `startup`, so a file added while the app was closed is indexed on the next start. New setting `startup_check` (default on) with a checkbox in Settings (vi + en); off means the indexer waits for its first idle time before scanning. The setting applies at the next indexer start.
- Files: `services/daemon.py`, `config/{settings,loader}.py`, settings view model and dialog, i18n, tests.

## 2026-12-05 · M5-T13 Gate: desktop app
- What: M5 gate passed with one gap. The app gives the same ordered results as the command line on 103 golden cases; the window never stalled more than 2.1 ms while the real indexer read 76 scanned pages (limit 100 ms); every row of the "Background work is always visible" table has a test; check and the gui, windows, ocr and slow suites pass. README now describes the desktop app and its status.
- Gap: the usability session with 3 finance staff (M5-T12) has not been held; the kit is ready and the task stays open and blocked on the owner.
- Also open: native review of the Vietnamese UI text, banner wording choice, tray balloons and Excel opening not seen on real programs.
- Decisions: D-051 ... D-056.

## 2026-12-05 · M5-T12 Usability session kit (prepared; session not yet held)
- What: everything for the 3-person session on synthetic data: facilitator script with the 5 tasks (`docs/usability/script.md`), a 30-minute how-to (`README.md`), a findings template for P1-P3 (`findings-template.md`), and `scripts/usability_targets.py` that prints the five targets (query, file, page) for a seed from the generated truth (tested, 8 tests).
- Not done: the session itself needs 3 finance staff. The task stays open until all 3 finish the 5 tasks unaided after fixes.
- Notes: the company-name target is not unique to one file (names come from a short list), so the script accepts any contract of that company. The session setup (index the set A folder, start `docsearch-gui` with a separate data folder) was not run in the real app.

## 2026-12-05 · M5-T11 Responsiveness test
- What: `tests/gui/test_responsive.py` measures how long the window's event loop is blocked. Scenario A (always runs): slow fake services (status 30 ms, search 80 ms), 20 typed searches and previews. Scenario B (needs Tesseract, marked slow): the real indexer process reads 76 pages of generated fake scans while the real window polls.
- Measurements: worst stall A 3.2 ms, B 2.0 ms (limit 100 ms); B finished 76 of 76 pages in about 57 s with 0 failures. A scratch test with a blocking 80 ms search read 76 ms, so the probe detects real stalls.
- Files: `tests/gui/{stall_probe,test_responsive}.py`, `.gitignore` (the measurement file `reports/gui_stall.txt` is ignored).
- Gaps: scenario B used English only (the `vie` language data is not installed on this machine); `IndexerProcess.stop()` blocks the window for 0.4-1.1 s on quit or stop (not during OCR), worth fixing if quitting should never freeze.

## 2026-12-05 · M5-T10 CLI parity test
- What: `tests/gui/test_parity.py` runs the synthetic golden list through the command line (`search --json`) and through the app's search view model on the same index and compares the ordered hits and totals: 103 cases (93 golden, 5 exact, 5 fuzzy), 0 differences.
- Files: `tests/gui/test_parity.py`.
- Gaps: the CLI has no page-size option (it is walked page by page); the generated golden list only has normal searches, so exact and fuzzy cases are variants made in the test; the "Not fully read yet" flag is not in the CLI output, so it is not compared; tie ordering is not proven deterministic (both sides share the same service).

## 2026-12-05 · M5-T09 Tray, hotkey, notifications
- What: tray icon with four states (idle, working, paused, problem) and tooltips, global hotkey Ctrl+Alt+F, close-to-tray, Quit and "Quit and stop indexing", notifications only for finished runs and new problems (off switch, once per run), and a once-only morning summary banner ("Last night: 25 new files, ...").
- Files: `platform/{hotkey,notify}.py`, `gui/{tray.py,icons.py,viewmodels/{tray_vm,summary_vm}.py,views/summary_banner.py}`, `services/{summary,alerts}.py`.
- Measurements: full check passed; real RegisterHotKey round trip passed (3 `windows` tests); 175 GUI tests; a simulated day of 1000 progress updates produced 0 notifications.
- Decisions: D-056. Gap: real tray balloons not seen (no tray in the test environment).

## 2026-12-05 · M5-T08 First-run wizard and settings
- What: on first run the app asks only for folders (a two-page wizard, "Start reading"). A settings window has a simple page (folders, language, notifications) and an Advanced page (OCR mode, DPI 150-400, workers, excluded folders, Rebuild index with a time estimate and confirmation, Delete index). Settings are written through the config layer and the indexer is restarted when they change. Rebuild and delete only remove files inside the app data folder and never anything under a source folder. New config key `notifications` (default on).
- Files: `services/maintenance.py`, `config/{settings,loader}.py`, `gui/{views/{wizard,settings}.py,viewmodels/{wizard_vm,settings_vm,source_folders}.py,app.py,container.py,indexer_process.py}`.
- Measurements: full check passed; 172 GUI tests. Default OCR mode unchanged (D-002 still open).
- Open: dialog layout checked offscreen only; Vietnamese texts need a native review; the search window's folder choices may refresh only after a restart.

## 2026-12-05 · M5-T07 Background visibility
- What: status bar (what is happening, progress, time left, Pause/Resume, Update now, Details), activity window (file and page now, queue, run history) with a Problems tab (plain reason, Retry per file, Retry all, paged), and the banner above results driven by the same status reading. Status is now read off the UI thread. Retry re-queues without touching the original file.
- Screenshots of the three widgets are in `docs/img/gui/`, generated from synthetic data by `scripts/make_gui_screenshots.py` (D-055).
- Files: `gui/{viewmodels/{activity_vm,problems_vm,background}.py,widgets/{status_bar,activity_window,problem_list}.py}`, `services/{status,daemon}.py`, `index/{status_queries,requeue,control}.py`, `domain/{status,enums}.py`.
- Measurements: full check passed; 126 GUI tests (`test_req_*` map to the requirements table).
- Decisions: D-055. Open: Vietnamese texts are machine-written and need a native review; the banner wording differs from the requirements example ("Still reading N scanned files. Some results may not appear yet.") and is an owner copy decision.

## 2026-12-05 · M5-T06 Recent and saved searches
- What: a side panel lists recent searches (newest 20, no duplicates) and saved searches; save the current search with a name, rerun it (fills the box, mode, filters and dates), rename, delete. Only the search definition is stored, never results or log lines with query text.
- Files: `index/migrations/0006_saved_searches.sql`, `index/saved_searches.py`, `services/saved_searches.py`, `domain/{search_spec,saved_search}.py`, `gui/{viewmodels/saved_searches_vm.py,widgets/saved_searches_panel.py,views/saved_searches_view.py}`, `docs/architecture.md`.
- Measurements: full check passed; 126 GUI tests.
- Decisions: D-054.

## 2026-12-05 · M5-T05 Result actions
- What: right-click menu and toolbar on results: open at page, show in folder, copy path, copy text, print, make a searchable copy, and export the results to Excel (streamed, written to a temporary file and renamed, refuses to overwrite, cells starting with `=`, `+`, `-` or `@` are neutralised). Platform calls sit behind interfaces and are faked in tests; a failed action shows a plain message instead of an error.
- Files: `src/docsearch/gui/{actions.py,views/result_actions_view.py}`, `services/export.py`, `platform/opener.py`, `services/{opening,copies}.py`.
- Measurements: full check passed; 149 GUI and export tests.
- Gap: opening the exported file in Excel is checked at the milestone gate (openpyxl can re-read it).

## 2026-12-05 · M5-T04 Preview with highlighted page image
- What: a preview pane beside the results shows the page as an image with matches highlighted (text PDFs from word rectangles, scanned pages through OCR on demand, rotated pages handled) or highlighted text for Word files, with next/previous match in the file.
- Also: `scripts/check.ps1` now runs the offscreen `gui` tests (they were excluded before, so GUI regressions would not have failed the check).
- Files: `src/docsearch/services/preview.py`, `extractors/preview_*.py`, `ocr/base.py` and engines, `gui/{widgets/preview.py,viewmodels/preview_vm.py,views/preview_split.py}`, `scripts/check.ps1`, `docs/architecture.md`.
- Measurements: full check passed; 113 GUI tests.
- Decisions: D-053.

## 2026-12-04 · M5-T03 Search window
- What: main window with one search box (250 ms debounce), lazily paged result list (10,000 rows scroll in about 0.02 s), filters (type, folder, dates, normal/exact/fuzzy), a banner while scans are still being read, and a "Not fully read yet" mark per file. Searches run on a thread pool, never on the UI thread.
- Files: `src/docsearch/gui/{views/main_window.py,viewmodels/search_vm.py,viewmodels/result_model.py,widgets/result_list.py,workers.py}`, `services/search.py`, `index/search_queries.py`, `domain/models.py`, `cli/commands/search_cmd.py`.
- Measurements: full check passed.
- Decisions: D-052.

## 2026-12-04 · M5-T02 i18n (Vietnamese default, English switch)
- What: key-based UI catalog (`gui/i18n`, one TOML per language, discovered automatically), Vietnamese default with an English switch in a Language menu, plain-language text for every failure reason and file state, English fallback logged once per key, and a test that rejects hard-coded UI strings. The language choice is not saved between runs yet.
- Files: `src/docsearch/gui/i18n/`, `gui/views/shell_window.py`, `gui/container.py`, `gui/app.py`, `tests/gui/test_i18n.py`, `tests/gui/test_no_hardcoded_ui_strings.py`, `tests/integration/test_word_plugin_registration.py` (the Word no-core-change guard now covers only `M3-done..M4-done`, so later milestones may change core code).
- Measurements: 27 keys in each language; full check 2023 tests passed.

## 2026-12-04 · M5-T01 GUI architecture and indexer process
- What: PySide6 skeleton window (MVVM, offscreen-tested), `docsearch index --daemon` (`services/daemon.py`) with control-table stop and heartbeat, `IndexerProcess` to start and stop it, shared `Observable`, `docsearch-gui` entry point. SQLite pragma order fixed for concurrent first open.
- Files: `src/docsearch/services/daemon.py`, `src/docsearch/gui/`, `src/docsearch/common/observable.py`, `src/docsearch/index/db.py`, `docs/architecture.md`, `pyproject.toml`.
- Measurements: full check 1996 tests passed.
- Decisions: D-051.

## 2026-12-04 · M4-T07 Gate: Word files
- What: M4 gate passed. Real Word files (24: 22 `.docx`, 2 `.doc`) are all indexed with 0 failures and 0 silent skips; the 4 real Word queries reach recall 100% and page accuracy 100%; `.docx` extraction is exact on generated files; the Word plugin needed no core change; a hung Word is killed with no orphan process. The README status and roadmap now describe what works (OCR and Word are done, command line only).
- Gaps: real LibreOffice was not run (not installed; fake `soffice` only); the real queries come from the extractor's own output; the legacy-font conversion has not met a real garbled file; `.doc` costs about 6 s per file.
- Skill: new harness tool `docsearch-record-change/scripts/doc_tool.py` (`decision`, `changelog`: UTF-8, atomic, refuses to shrink a file) after a hand-written edit script emptied `docs/decisions.md` once; 10 tests.
- Files: `docs/plan/M4-word-files.md`, `docs/plan/M3-ocr-pipeline.md` (status header), `docs/plan/README.md`, `README.md`, `reports/m4-gate/word-M4-2026-12-04.md`, `.claude/skills/docsearch-record-change/`.
- Decisions: D-049, D-050.

## 2026-12-04 · M4-T06 Real samples and golden queries (Word)
- What: `tests/accuracy/test_golden_word.py` runs the owner's real golden queries that point at Word files through the real search service (recall and page accuracy 100%, no must-not hit, no silent skip) and writes an aggregate-only report to `reports/real/`. It skips with a plain reason when `DOCSEARCH_REAL_DATA` is unset, `golden.toml` is missing, or it holds no Word query. Shared harness code moved to `tests/accuracy/golden_support.py`.
- Real data (aggregates only): 24 Word files (22 `.docx`, 2 `.doc`), all indexed, 0 failed, 0 silent skips; 4 Word queries, recall 100%, page accuracy 100%, precision 60% (the folder holds many near-copies, so extra hits are expected).
- Caveat: the 4 queries were drafted from phrases the extractor itself produced, so they test indexing and search, not extraction; queries the owner writes from real searches would be a stronger test. A first draft with two non-contiguous phrases failed correctly and was replaced.
- Files: `tests/accuracy/{test_golden_word,golden_support,test_golden_text}.py`.
- Decisions: none.

## 2026-12-04 · M4-T05 Plugin integration check
- What: five integration tests prove Word files came in as plugins only: no core package imports a Word module; `git diff M3-done..HEAD` touches nothing in `services/`, `index/`, `search/`; 6 generated `.docx` (10 units) are indexed and every unit is found by a phrase at its section number; a `.doc` saved by real Word is indexed and found; with no converter installed a `.doc` ends `failed` with reason `UNSUPPORTED` (never skipped silently).
- Files: `tests/integration/test_word_plugin_registration.py`.
- Note: the test imports a private helper from `tests/extractors/test_doc_word_com.py`; promote it to `docsearch_testkit` if a third test needs it.
- Decisions: none.

## 2026-12-04 · M4-T04 VNI / TCVN3 conversion
- What: `convert_legacy` / `convert_if_legacy` in the `vi` language pack (VNI 132 and TCVN3 134 table entries, longest-match decoding, NFC output), applied per run in Word and per page in PDF when the font name is legacy and the text holds no genuine Vietnamese letters. `Hôïp ñoàng` gives `Hợp đồng`; every table entry is tested against independently written fixtures; ordinary Unicode Vietnamese is never changed.
- Files: `src/docsearch/text/languages/vi/{legacy_tables,legacy_fonts,__init__}.py`, `src/docsearch/extractors/{docx_legacy,docx_text,docx,pdf}.py`, tests under `tests/unit/text/` and `tests/extractors/`.
- Real data: the 2 legacy-font PDFs of the owner's folder already hold Unicode letters and are correctly left unchanged (aggregates only); the conversion has not yet met a real garbled file. The PDF test is page-level with a fake page (no real PDF with a VNI base font was generated).
- Decisions: D-050.

## 2026-12-04 · M4-T03 .doc via LibreOffice fallback
- What: `LibreOfficeConverter` (`soffice --headless --convert-to docx`, isolated profile, timeout, only its own processes killed) and `FallbackDocExtractor`: Word first, then LibreOffice; a step is retried only if it failed before yielding any unit (no duplicate units), an encrypted file is never retried. Shared code moved down to `platform/office_convert.py` and `extractors/doc_convert.py`. The source is copied to a temp folder before conversion so LibreOffice never writes a lock file next to the original.
- Files: `src/docsearch/platform/{office_convert,libreoffice}.py`, `src/docsearch/extractors/{doc_convert,doc_libreoffice,doc_fallback}.py`, edits to `word_com.py`, `doc_word_com.py`, `extractors/__init__.py`, three test files.
- Not verified: LibreOffice is not installed on the dev PC, so the real LibreOffice path was tested only with a fake `soffice` and a fake converter (the real-soffice test is skipped). The Word path ran for real (2 real `.doc` samples read through the chain, 2 units).
- Decisions: D-049.

## 2026-12-04 · M4-T02 .doc via Word COM
- What: `WordConverter` (`platform/word_com.py`) converts a `.doc` to a temporary `.docx` through Word driven from a PowerShell child process (read-only, macros off, no dialogs, 60 s timeout, no new dependency); `DocWordComExtractor` reuses `DocxExtractor`. Only Word processes started by the call are killed on failure or timeout; the user's own Word is never touched. Real Word converts generated `.doc` files with exact text (plain, table, sections); the 2 real `.doc` samples convert (2 units, none empty); no `WINWORD` process is left after the tests.
- Files: `src/docsearch/platform/word_com.py`, `src/docsearch/extractors/doc_word_com.py`, registration line, `tests/platform/`, `tests/extractors/test_doc_word_com.py`.
- Notes: the generated header/footer and text-box recipes are not valid for Word (header parts are not referenced from `sectPr`, the text-box package fails to open), so those recipes are not compared through Word; real files are unaffected. A localized Word may report a password-protected file as corrupt instead of encrypted.
- Decisions: D-049.

## 2026-12-04 · M4-T01 .docx extractor
- What: `DocxExtractor` reads `word/document.xml` with streaming `iterparse` (no python-docx): paragraphs, tables, text boxes, headers/footers, footnotes; unit = section, long sections split at 4,000 characters; generator `docx_gen` with exact truth. Exact text on all 6 generated files (10 units); peak memory 19 MB on a 60,000-paragraph file; all 22 real samples extract with no error (33 units, none empty, aggregates only).
- Files: `src/docsearch/extractors/docx.py`, `docx_text.py`, `src/docsearch_testkit/docx_gen.py`, `tests/extractors/test_docx.py`, registration line in `extractors/__init__.py`, three tests updated because DOCX is now supported.
- Decisions: D-049.

## 2026-12-04 · OCR guide
- What: `docs/ocr-guide.md` (setup, pipeline settings, running, validation, tuning, troubleshooting, manual walkthrough, glossary); set B results added to `docs/ocr-experiments.md`; fixed a broken Windows path in `docs/dev-guide.md`.
- Files: `docs/ocr-guide.md`, `docs/ocr-experiments.md`, `docs/dev-guide.md`, `docs/changelog.md`.
- Decisions: none.

## 2026-12-04 · M3-T14 Gate: OCR pipeline
- What: set B added (aggregates only): 67 documents, 51% scanned pages; OCR benchmark on 3 corrected real pages confirms the defaults. Real-scan recall is not measured end to end (gap recorded).
- Files: `docs/decisions.md`, `docs/plan/M3-ocr-pipeline.md`, `docs/plan/STATE.md`, `.gitignore` (`/samples/` ignored).
- Decisions: D-048.

## 2026-12-04 · M3-T05 OCR experiments and settings decision (set A half)
- What: `scripts/ocr_benchmark.py` measures CER, accent-insensitive CER, seconds per page and peak memory over the grid (DPI 200/300/400, fast/best language data, preprocessing off/on, PyMuPDF or direct Tesseract); full grid run on synthetic scans of four quality levels - results in `docs/ocr-experiments.md`. Direct Tesseract wins on every profile; `fast` data at 300 DPI without preprocessing is the provisional default (CER 1.4%, 1.6-3.7 s/page). The survey's OCR time estimate now uses 3.0 s/page instead of 6.0. The real-scan path (`--real`) is built and tested on a stand-in folder; it still needs the owner's samples.
- Files: `scripts/ocr_benchmark.py`, `src/docsearch_testkit/ocr_bench/`, `docs/ocr-experiments.md`, `src/docsearch/config/settings.py`, `src/docsearch/services/survey.py`, `.gitignore`, `tests/unit/test_ocr_benchmark_cli.py`.
- Decisions: D-046.

## 2026-12-04 · M3-T13 Memory test under OCR
- What: a slow test indexes a 12-page A3 scan (scanned at 400 DPI, `office_scan` profile) with 2 real Tesseract workers and samples the memory of the main process and both workers every 50 ms. Measured: peak 1,101 MB (budget 1,500 MB), 86.5 s for the OCR pass, 8.3 pages per minute; all pages stored, no worker left alive. Note: pages are rendered for OCR at the default 300 DPI; if M3-T05 picks 400 DPI, re-run this test.
- Files: `tests/performance/{test_ocr_memory,rss,test_index_perf}.py`.
- Decisions: none.

## 2026-12-04 · M3-T12 Test set C and completeness
- What: a generated edge-case set (15 files: encrypted, corrupt, 0-byte, 1,000-page, rotated, mixed text and scanned, NFC and NFD Vietnamese names, path over 260 characters, duplicates, fake `.pdf`, byte-locked, blank scan) and a robustness test: after indexing and OCR every file is either indexed or recorded with a reason, zero silent skips, and a second run changes nothing. `python -m docsearch_testkit c --out DIR` generates it. Found and fixed: a byte-range-locked file was recorded as `permission_denied` instead of `locked` (D-045).
- Files: `src/docsearch_testkit/{edge_cases,__main__}.py`, `src/docsearch/scanning/changes.py`, `tests/robustness/`, `tests/completeness_support.py`, `tests/update/`, `docs/dev-guide.md`.
- Decisions: D-045.

## 2026-12-04 · M3-T11 `status`, `pause`, `resume` commands
- What: `docsearch status` shows files by state, OCR pages done/total, pages per minute, ETA, the last run and failures by reason (`--json` too); `docsearch pause` and `docsearch resume` stop and restart background OCR. A pause now survives an `index` run (it says "OCR is paused - run docsearch resume").
- Files: `src/docsearch/services/status.py`, `src/docsearch/domain/status.py`, `src/docsearch/index/{status_queries,ocr_jobs,migrations/0005_ocr_done_at.sql}`, `src/docsearch/cli/commands/{status_cmd,control_cmd}.py`, `src/docsearch/jobs/workers.py`, `src/docsearch/services/ocr_pass.py`, `docs/dev-guide.md`, `tests/`.
- Decisions: D-044.

## 2026-12-04 · M3-T10 Fuzzy search
- What: `search --fuzzy` finds words with OCR typos (a wrong, missing or extra letter; wrong tone marks) - trigram index for candidates, edit distance (1 edit for 4-7 letters, 2 for 8+) to decide; exact hits come first and the matched page word is highlighted. On synthetic scans: recall 88/88 for typo words (normal search 0/88); 500-page search under 0.05 s. The trigram table adds 56% to a synthetic database (1.50 MB to 2.33 MB for 500 pages).
- Files: `src/docsearch/search/{fuzzy,fts,engine,query}.py`, `src/docsearch/index/{search_queries,migrations/0004_trigram.sql}`, `src/docsearch/services/search.py`, `src/docsearch/cli/commands/search_cmd.py`, `docs/`, `tests/`.
- Decisions: D-043.

## 2026-12-04 · M3-T09 Hybrid output modes and searchable copies
- What: three OCR output modes - `index-only` (default), `index+copy`, `on-demand` - and searchable PDF copies of scanned files in the app data folder (named by content hash; text pages copied as they are, scanned pages replaced by OCR'd pages; atomic write; deleted with the source). Originals are never modified (hash checked in every mode).
- Files: `src/docsearch/ocr/searchable_copy.py`, `src/docsearch/services/{copies,copy_store,ocr_pass,ocr_results,indexing,container}.py`, `src/docsearch/jobs/worker_proc.py`, `src/docsearch/index/repositories.py`, `docs/architecture.md`, `tests/`.
- Decisions: D-042.

## 2026-12-04 · M3-T08 Indexing service - pass 2
- What: after pass 1, `index` OCRs every scanned page in the background pool and stores the text as searchable pages (with confidence); a file is `complete` when all its pages are done and `failed` (reason `ocr_failed`) when a page fails after 3 attempts while its other pages stay searchable. Changed or deleted files cancel their jobs; lost or duplicated worker results are repaired; an unchanged re-run starts no workers; `on-demand` mode OCRs only when asked. Found and fixed: a scanned file whose folder went offline was later marked complete without OCR.
- Files: `src/docsearch/services/{ocr_pass,ocr_results,indexing,indexing_events,indexing_pages,indexing_writes,container}.py`, `src/docsearch/index/{ocr_jobs,repositories}.py`, `src/docsearch/jobs/queue.py`, `docs/architecture.md`, `tests/integration/`.
- Decisions: D-041.

## 2026-12-04 · M3-T07 Worker pool and control
- What: a pool of OCR worker processes (default 2, below-normal priority) that claim pages from the queue, with pause/resume/stop through a control table (no new claim after a pause; measured 0.00 s), a per-page timeout (kill and fail after max attempts), recycling after N pages, progress with rate and ETA, and recovery when a worker is killed mid-page. Tests use a fake engine and leave no stray processes.
- Files: `src/docsearch/jobs/{workers,worker_proc,control,queue}.py`, `src/docsearch/index/{control,ocr_jobs}.py`, `src/docsearch/index/migrations/0003_control.sql`, `src/docsearch/platform/priority.py`, `docs/architecture.md`, `tests/`.
- Decisions: D-040.

## 2026-12-04 · M3-T06 OCR job queue
- What: a persistent per-page OCR job queue in the index database: enqueue (idempotent, small files first), atomic claim with a lease, heartbeat, complete, fail with retry up to 3 attempts, recovery of expired leases after a crash, cancel by file. A stale worker cannot overwrite a re-claimed job.
- Files: `src/docsearch/index/migrations/0002_ocr_jobs.sql`, `src/docsearch/index/ocr_jobs.py`, `src/docsearch/jobs/queue.py`, `src/docsearch/domain/models.py`, `docs/architecture.md`, `tests/unit/`.
- Decisions: D-039.

## 2026-12-04 · M3-T04 Confidence buckets
- What: mean OCR confidence becomes a bucket (`good` from 85, `fair` from 65, else `blurry`; thresholds in `Settings.confidence`, checked on load); `search` prints `[OCR 91%]` through the shared `ocr_label()` (half-up rounding). Thresholds are provisional until set B is measured (M3-T05).
- Files: `src/docsearch/ocr/confidence.py`, `src/docsearch/config/{settings,loader,__init__}.py`, `src/docsearch/cli/commands/search_cmd.py`, `docs/architecture.md`, `tests/unit/`.
- Decisions: none.

## 2026-12-04 · M3-T03 Preprocessing steps
- What: pluggable image preprocessing for OCR - `deskew` (recovers a 3° tilt), `normalize`, `denoise` and `autorotate` (Tesseract orientation detection) - with a registry and a pipeline built from a list of step names. A 400-DPI A3 page is deskewed in about 0.6 s.
- Files: `src/docsearch/ocr/{preprocess,base,tesseract_engine,__init__}.py`, `tests/ocr/test_preprocess.py`, `pyproject.toml` (numpy and Pillow are now runtime dependencies).
- Decisions: D-038.

## 2026-12-04 · M3-T02 Direct Tesseract engine
- What: `TesseractEngine` runs `tesseract.exe` on the rendered page and returns the text with the real mean word confidence (0-100) from TSV output; supports page-segmentation mode, timeout and a searchable page. A shared contract test suite runs against both engines. Direct Tesseract reaches CER 1.3% on clean scans (limit 2%), confidence 93.9.
- Files: `src/docsearch/ocr/{tesseract_engine,pdf_pages,base,pymupdf_engine,__init__}.py`, `tests/ocr/`.
- Decisions: D-037.

## 2026-12-04 · M3-T01 OCR engine protocol and PyMuPDF engine
- What: `OcrEngine` protocol, settings/result types, typed errors, registry and `language_string()` (built from the enabled language packs) in `docsearch.ocr`; `PymupdfOcrEngine` OCRs one page with `vie+eng` and can return a searchable one-page PDF. Measured on clean scans of set A: CER 2.0-2.7% (direct Tesseract: 1.1%), so the 2% target moves to the default engine (D-036). The generator can now leave out the diacritic block that OCR cannot read (`coverage=False`, D-035). Tesseract 5.4 and the Vietnamese data are installed (dev-guide "OCR setup").
- Files: `src/docsearch/ocr/{base,pymupdf_engine,__init__}.py`, `src/docsearch_testkit/{corpus,pdf_gen}.py`, `tests/ocr/`, `tests/unit/testkit/test_pdf_gen.py`, `docs/dev-guide.md`.
- Decisions: D-035, D-036.

## 2026-12-04 · M2-T15 Gate: core search (M2 done)
- What: M2 gate passed - 100% recall and page accuracy on text PDFs, normalizer tests pass, performance well inside budget. `docsearch index`, `search` and `open` now work on text PDFs.
- Files: `reports/m2/accuracy-M2-2026-12-04.{md,json}`, plan and README status.
- Decisions: none.

## 2026-12-04 · M2-T14 Performance smoke test
- What: a slow test builds a synthetic 5,000-PDF nested tree, indexes it, re-runs on the unchanged tree and times searches. Measured: first index 80.6 s, peak memory 75 MB (budget 1.5 GB), database 5.2 MB, unchanged re-run 0.49 s (budget 30 s), search p95 3.3 ms (budget 0.2 s). The slow test is excluded from `check.ps1` (about 5 minutes, mostly generating PDFs).
- Files: `src/docsearch_testkit/bulk_tree.py`, `tests/performance/test_index_perf.py`.
- Decisions: none.

## 2026-12-04 · M2-T13 Golden list on text PDFs
- What: the generated golden list (30 synthetic PDFs, 93 queries) runs through `SearchService` with the accuracy harness: recall 100%, page accuracy 100%, nothing silently skipped. The owner's real list runs the same way when `DOCSEARCH_REAL_DATA` is set. Gaps found and fixed: dates written out in words and `HĐ` contract codes are now found; the name oracle matches whole words.
- Files: `tests/accuracy/test_golden_text.py`, `src/docsearch/text/finance.py`, `src/docsearch/text/languages/{base,vi/__init__}.py`, `src/docsearch_testkit/golden_gen.py`, `tests/unit/`.
- Decisions: D-034.

## 2026-12-04 · M2-T12 Update scenario tests
- What: 16 scenario tests on the real indexing and search services: new, updated, touched, deleted, renamed, moved, moved out and back (30/31 days), root offline, locked, `~$` temp file, changed during read; extraction never re-runs for moves. Bug fixed: a locked file no longer aborts the whole run.
- Files: `tests/update/test_scenarios.py`, `src/docsearch/scanning/changes.py`.
- Decisions: D-033.

## 2026-12-04 · M2-T11 `index`, `search`, `open` commands
- What: `docsearch index [FOLDERS]` prints the run summary; `docsearch search QUERY [--folder --type --exact --page N]` prints numbered hits with page, OCR tag, highlighted snippet and paging hints (`--json` for structured output); `docsearch open N [--folder]` opens the hit at its page (SumatraPDF or default viewer) or says "moved or deleted - run docsearch index". Manual run on 6 synthetic PDFs: 6 new files indexed, `search "bang chu cai"` found 16 results in 0.00 s.
- Files: `src/docsearch/cli/commands/{index_cmd,search_cmd,open_cmd}.py`, `src/docsearch/search/results_cache.py`, `src/docsearch/platform/opener.py`, `src/docsearch/services/opening.py`, `docs/dev-guide.md`, `tests/`.
- Decisions: D-032.

## 2026-12-04 · M2-T10 Search engine and service
- What: `SearchService` parses a query, runs BM25-ranked FTS search with filters and pagination, and returns hits with file, page label, source, confidence and a highlighted snippet built on the original text (accents and NFD handled); search SQL in `index/search_queries.py`.
- Files: `src/docsearch/search/engine.py`, `src/docsearch/services/search.py`, `src/docsearch/text/snippet.py`, `src/docsearch/index/search_queries.py`, `tests/unit/search/`.
- Measurements: search on 100k generated pages passes the 0.2 s limit (slow test).
- Decisions: D-031.

## 2026-12-04 · M2-T09 Query parser and FTS builder
- What: `QueryParser` (words, phrases, filters, finance expansion) and `build_plan` produce a safe FTS5 MATCH string and table choice; about 70 hostile inputs never raise a syntax error.
- Files: `src/docsearch/search/{query,fts}.py`, `tests/unit/search/`.
- Decisions: D-030.

## 2026-12-04 · M2-T08 Indexing service, pass 1
- What: `IndexingService` applies change events: extract, normalize, add finance tokens, write one file per transaction; reuses text of moved or returned files; offline roots never delete; failures recorded by reason; `runs` row with counts; 30-day purge; scanned pages queued as `ocr_pending`.
- Files: `src/docsearch/services/indexing*.py`, `src/docsearch/services/container.py`, `src/docsearch/index/db.py`, `tests/integration/test_indexing_pass1.py`.
- Decisions: D-029.

## 2026-12-04 · M2-T07 Change detection
- What: `detect_changes` streams the walker against the index and yields New, Changed, Touched, Deleted, Moved and RootOffline events; hashing only when size/mtime differ or the path is new; moves found via same-run or `removed_files` hash.
- Files: `src/docsearch/scanning/changes.py`, `tests/update/test_changes.py`.
- Decisions: D-028.

## 2026-12-04 · M2-T06 PDF text extractor
- What: `PdfExtractor` streams pages in reading order with de-hyphenation and NFC, flags scanned pages for OCR and legacy fonts, raises typed errors for encrypted/corrupt files; registered as a built-in extractor. Shared `text/linebreaks.py`.
- Files: `src/docsearch/extractors/{pdf,pdf_classify,__init__}.py`, `src/docsearch/text/linebreaks.py`, `src/docsearch_testkit/{pdf_gen,golden_gen}.py`, `tests/extractors/`, `tests/unit/text/test_linebreaks.py`.
- Measurements: set A (60 files, 233 pages) text equals ground truth on every page.
- Decisions: D-027.

## 2026-12-04 · M2-T05 Extractor protocol and registry
- What: `Extractor` protocol and injectable `ExtractorRegistry` resolving by sniffed kind; unknown kinds raise `UnsupportedFileError`.
- Files: `src/docsearch/extractors/{base,__init__}.py`, `tests/extractors/test_registry.py`.
- Decisions: D-026.

## 2026-12-04 · M2-T04 Finance normalizers
- What: `FinanceTokenizer` turns amounts, dates and labelled codes into canonical tokens (`amt1500000`, `d20240315`, compact codes) from per-pack `FinanceRules`; `vi` and `en` rules added to the packs.
- Files: `src/docsearch/text/finance.py`, `src/docsearch/text/languages/`, `tests/unit/text/`.
- Decisions: D-025.

## 2026-12-04 · M2-T03 Language packs and normalizer
- What: `LanguagePack` protocol and registry with `vi` and `en` packs; offset-preserving `Normalizer` (NFC, lower case, accents stripped, pack fold maps, `--exact` variant, query form); accuracy metrics now use it.
- Files: `src/docsearch/text/languages/`, `src/docsearch/text/normalize.py`, `src/docsearch/accuracy/metrics.py`, `tests/unit/text/`.
- Decisions: D-024.

## 2026-12-04 · M2-T02 Repositories and unit of work
- What: File, Page, RemovedFile, Failure and Run repositories plus `UnitOfWork` (one transaction per file, rollback leaves no partial pages); domain records `PageRecord`, `RemovedFileRecord`, `FailureRecord`.
- Files: `src/docsearch/index/{repositories,bookkeeping,codec,unit_of_work}.py`, `src/docsearch/domain/models.py`, `tests/unit/index/`, `tests/unit/domain/`.
- Decisions: D-023.

## 2026-12-03 · M2-T01 Database layer and migrations
- What: `index/db.py` (connection with WAL, foreign keys, busy timeout) and `index/migrate.py` (forward-only migrations tracked by `user_version`, each file in one transaction); initial schema with FTS5 tables and sync triggers.
- Files: `src/docsearch/index/{db,migrate}.py`, `src/docsearch/index/migrations/0001_initial.sql`, `tests/unit/index/`.
- Decisions: D-022.

## 2026-12-03 · M1 gate
- What: M1 closed on synthetic data; real-folder survey still owed by the owner (D-021). `docs/survey-results.md` added as a template.
- Files: `docs/survey-results.md`, `docs/decisions.md`, plan and README status.

## 2026-12-03 · M1-T09 Survey robustness tests
- What: robustness tests for encrypted, corrupt, zero-byte, fake-extension, locked, permission-denied and 2000-page files; an invariant test proves no file is dropped. Bug found and fixed: a read refused by a byte-range lock was reported as `permission_denied`; `sniff` now reports it as `locked`.
- Files: `tests/robustness/`, `src/docsearch/scanning/sniff.py`, `tests/unit/scanning/test_sniff.py`.

## 2026-12-03 · M1-T08 `survey` command
- What: `docsearch survey [FOLDERS] [--out report.md|.json] [--aggregate-only] [--json]` prints a summary table with a progress line on stderr; the report file never holds document text, and `--aggregate-only` removes every path. Exit 4 when all roots are offline. Rendering lives in `services/survey_report.py`.
- Files: `src/docsearch/cli/commands/survey_cmd.py`, `src/docsearch/services/survey_report.py`, `src/docsearch/cli/app.py`, `docs/dev-guide.md`, `tests/unit/`.

## 2026-12-03 · M1-T07 Survey service
- What: `SurveyService` streams the roots once and builds a `SurveyReport` (files by type, pages by kind, failures by reason, legacy-font suspects, top-10 largest and most-pages files, deepest/longest path, OCR time estimate); a failing file adds no pages and an offline root does not stop the others. `services/failures.py` maps exceptions to failure codes (reuses the walker's OS-error rules).
- Files: `src/docsearch/services/{survey,survey_tally,failures,container}.py`, `tests/unit/services/`, `tests/integration/test_survey.py`.
- Measurements: 25 new tests; suite 499 passed.
- Review fix: `survey.py` was 362 lines; counting helpers moved to `survey_tally.py` (214 + 180 lines).
- Note: files whose real kind is not PDF/DOCX/DOC (e.g. XLSX) are not counted in the survey.

## 2026-12-03 · M1-T06 Legacy font detection (VNI / TCVN3)
- What: `detect_legacy_font_name` / `detect_legacy_text` / `is_legacy_suspect` in the Vietnamese language folder; font-name prefixes plus a marker-letter density heuristic with named thresholds. Detection only; conversion is M4-T04.
- Files: `src/docsearch/text/languages/vi/legacy_fonts.py`, `tests/unit/text/`.
- Measurements: 13 new tests; no false positives on set A, proper Vietnamese (NFC/NFD), English, French. Suite 470 passed.
- Caveat: marker sets come from a partial hand-made VNI/TCVN3 mapping, so recall on real files is unverified until the M1 survey; French letters were excluded from the markers on purpose.

## 2026-12-03 · M1-T05 PDF page classifier (text vs scanned)
- What: `classify_pdf` / `classify_page` label each page TEXT, SCANNED or MIXED from visible/invisible text counts and image coverage (no rendering); also returns per-page visible text and font names for the survey. Encrypted and damaged PDFs raise typed errors.
- Files: `src/docsearch/extractors/pdf_classify.py`, `tests/extractors/`.
- Measurements: set A text 71/71 TEXT, fake scans 142/142 SCANNED; 12 new tests, suite 451 passed.
- Decisions: D-020.

## 2026-12-03 · M1-T04 File type sniffing
- What: `sniff(path)` decides the real kind from magic bytes (PDF, DOCX/XLSX via ZIP members, DOC via OLE2) and reports `empty_file`, `corrupt` or `fake_extension`; a supported file with the wrong extension is reclassified. OS errors propagate.
- Files: `src/docsearch/scanning/sniff.py`, `tests/unit/scanning/test_sniff.py`.
- Measurements: 25 new tests; full suite 437 passed.
- Note: an OLE2 file with a `.docx` extension counts as `fake_extension`; the M1 survey will show whether that is common.

## 2026-12-03 · M1-T03 Streaming folder walker
- What: `Walker` streams `WalkEntry`/`WalkError` events over the roots with `os.scandir` (no recursion, long paths, junction-loop protection, include/exclude globs, hidden and Office temp files skipped, OS errors become events). `classify_os_error` maps OS errors to failure codes.
- Files: `src/docsearch/scanning/walker.py`, `tests/unit/scanning/test_walker.py`.
- Measurements: 50 000 files peak 1.0 MB; full suite green.
- Review fix: sharing/lock violations (winerror 32/33) were reported as permission denied; now `locked`.

## 2026-12-03 · M1-T02 CLI skeleton
- What: `docsearch` Typer root app (global `--config`, `--verbose`, `--json`), output helpers with exit codes, composition root `services/container.py`, commands `config init` / `config show`. Commands register through one tuple in `cli/app.py`.
- Files: `src/docsearch/cli/{app,context,output}.py`, `src/docsearch/cli/commands/config_cmd.py`, `src/docsearch/services/container.py`, `tests/unit/cli/`.
- Measurements: 20 new tests; full suite 393 passed.
- Deviation: `cli/context.py` added (CliContext, get_context, load_container) to avoid a circular import; `app.py` re-exports them.

## 2026-12-03 · M1-T01 Configuration model and file
- What: frozen `Settings` / `ClassifySettings` and a TOML loader/writer (atomic write, unknown keys warned by name only, invalid values raise `ConfigError` starting with the key name).
- Files: `src/docsearch/config/{settings,loader}.py`, `tests/unit/config/`.
- Measurements: 29 new tests; full suite 361 passed.

## 2026-12-03 · M0-T11 Gate: harness end to end – M0 done
- What: `python -m docsearch_testkit demo` generates set A and golden list, runs a baseline and a deliberately lossy searcher plus the text-accuracy run, and writes Markdown + JSON reports to `reports/m0/`. Baseline passes every verdict; lossy recall 0.69 is caught. `docsearch_testkit` is now type-checked by `check.ps1`. README status and roadmap updated.
- Files: `src/docsearch_testkit/{baseline,harness_demo,__main__}.py`, `tests/accuracy/`, `docs/dev-guide.md`, `reports/m0/`, `pyproject.toml`, `.claude/skills/docsearch-phase/brief-template.md`.
- Measurements: 327 tests; baseline 5/5 verdicts.
- Decisions: D-019.

## 2026-12-03 · M0-T10 Harness runner and report
- What: `docsearch.accuracy.runner` runs golden queries and text-accuracy checks against injected search/text functions (engine errors are recorded, not fatal) and evaluates verdicts against the requirement targets; `report` writes Markdown + JSON with no document text.
- Files: `src/docsearch/accuracy/{runner,report}.py`, `tests/unit/accuracy/test_{runner,report}.py`.
- Measurements: 8 new tests; full suite 322 passed.
- Review fix: recorded engine errors keep the exception type name only, because messages could contain document text (privacy rule).

## 2026-12-03 · M0-T09 Accuracy metrics
- What: `docsearch.accuracy.metrics` – character error rate (NFC-normalised, accent-sensitive and accent-insensitive), per-query recall/precision/page accuracy/must-not violations, aggregation by tag, and indexing completeness (detects silently skipped files).
- Files: `src/docsearch/accuracy/metrics.py`, `tests/unit/accuracy/test_metrics.py`.
- Measurements: 27 tests, 100% coverage of `metrics.py`.
- Decisions: D-018.

## 2026-12-03 · M0-T08 Golden query format and loader
- What: TOML golden-query format with a validating loader (`docsearch.accuracy.golden`, clear per-query error messages), schema doc and example, and a generator (`python -m docsearch_testkit golden`) producing 93 queries over 17 categories from set A, with an independent oracle; money/date queries cross formats; negatives included.
- Files: `src/docsearch/accuracy/golden.py`, `src/docsearch_testkit/golden_gen.py`, `tests/fixtures/golden/`, `tests/unit/accuracy/`, `tests/unit/testkit/test_golden_gen.py`.
- Measurements: 27 new tests; full suite 281 passed.
- Decisions: D-017.

## 2026-12-03 · M0-T07 Fake-scan generator (degradation profiles)
- What: `python -m docsearch_testkit scans --set-a <dir> --out <dir>` renders set A PDFs to image-only PDFs under four profiles (clean_300, office_scan, poor_fax, phone_photo) from six composable, seeded effects (tilt, blur, noise, grey background, faded ink, JPEG). Ground truth is copied with the profile name.
- Files: `src/docsearch_testkit/{scan_effects,scan_gen}.py`, `profiles.toml`, `__main__.py`, `tests/unit/testkit/`.
- Measurements: 240 scanned files from the default set (about 10 min to generate); 32 new tests.
- Deviation: page images are JPEG q95 even for clean_300 (PNG would be several MB per page).

## 2026-12-03 · M0-T06 Test set A generator – text PDFs with known text
- What: `python -m docsearch_testkit a --out <dir>` generates a deterministic (seeded) corpus of synthetic Vietnamese/English PDFs with per-page ground truth: all Vietnamese letters, amount/date/code formats, hyphen splits, headers/footers, nested and Vietnamese-named folders. Fictional companies; tax codes deliberately fail the checksum.
- Files: `src/docsearch_testkit/{truth,corpus,pdf_gen,__main__}.py`, `tests/unit/testkit/`.
- Measurements: default set 60 PDFs / 233 pages; extraction matches truth on every page; 8 tests.
- Note: `check.ps1` mypy covers only `docsearch` – `docsearch_testkit` was checked with a separate `--strict` run (to be folded into check.ps1).

## 2026-12-03 · M0-T05 Offline guarantee and library confinement checks
- What: static ban on network imports (incl. `importlib` strings) across `src` and skill scripts; confinement of fitz, sqlite3, win32*, PySide6, typer to their layers; autouse runtime guard that blocks non-loopback sockets in tests. Planted `urllib` import was shown to fail the build.
- Files: `tests/test_bans.py`, `tests/conftest.py`, `tests/_guards.py`, `docs/dev-guide.md`.
- Measurements: 56 ban tests; full suite 208 passed.

## 2026-12-03 · M0-T04 Domain models and enums
- What: eight stable-code `StrEnum` types (incl. `FailureReason`) and frozen slotted dataclasses `ExtractedPage`, `FileRecord`, `SearchHit`, `RunSummary` with validation.
- Files: `src/docsearch/domain/enums.py`, `models.py`, `tests/unit/domain/`.
- Measurements: 21 tests.

## 2026-12-03 · M0-T03 Common utilities
- What: `docsearch.common` helpers – typed error hierarchy, app-data paths, read-only file access with long-path support (single audited `open_readonly`), streamed BLAKE2b-256 hashing, Stopwatch, rotating-file logging with a document-text filter.
- Files: `src/docsearch/common/*.py`, `tests/unit/common/`.
- Measurements: 28 tests, 100% coverage of `common`.

## 2026-12-03 · M0-T02 Layered package skeleton and import contracts
- What: all 15 `docsearch` layer packages plus `docsearch_testkit` created with docstrings; import-linter layers contract and 4 forbidden contracts; `tests/test_architecture.py`; dev-guide 'Architecture checks'. A deliberate bad import was shown to fail `lint-imports`.
- Files: `src/docsearch/*/__init__.py`, `src/docsearch_testkit/__init__.py`, `pyproject.toml`, `tests/test_architecture.py`, `docs/dev-guide.md`.

## 2026-12-03 · M0-T13 Workflow harness tools in skills
- What: plan_tool, state_tool, commit_tool, skill_lint with tests; check.ps1 covers skills; phase/resume/commit skills updated.
- Files: .claude/skills/*/scripts and tests, scripts/check.ps1, pyproject.toml.

## 2026-12-03 · M0-T12 Public repo hygiene check and pre-commit hook
- What: hygiene scan over all publishable files (office docs, size, emails, user paths, secrets, env files, valid tax codes, real-data dirs); hook script + installer; dev-guide section.
- Files: tests/test_repo_hygiene.py, .githooks/pre-commit, scripts/install-hooks.ps1, tests/fixtures/hygiene_allowlist.txt.
- Note: hook not installed yet – run `scripts/install-hooks.ps1` once.

## 2026-12-03 · M0-T01 Repository bootstrap and tooling
- What: venv, pyproject, lint/type/import/test tooling, `scripts/check.ps1` (CHECK OK), package skeleton, dev-guide setup.
- Files: pyproject.toml, scripts/check.*, src/docsearch/, tests/test_smoke.py, requirements-dev.lock.
- Note: pymupdf 2.x installs extra transitive packages (onnxruntime, pymupdf-layout, pymupdf4llm, networkx…); review size before packaging (M6).

## 2026-12-03 · Commit and push skill
- What: skill `docsearch-commit` (commit a task from its recorded file manifest; push a milestone after automatic checks – one command each; manual fallback until M0-T13); `docs/plan/changes/` milestone ledgers; implementer keeps a `## Files` manifest; phase/resume/review updated; M0-T13 builds `commit_tool.py` instead of `prepush_check.py`.
- Decisions: D-016.

## 2026-12-03 · DocSearch for agents
- What: roadmap 4.0 (M13 local MCP tool server, M14 built-in finance agent with workflow recipes); teams/ecosystem renumbered to 5.0 (M15–M16); "safe harness for AI agents" principle; README, requirements Interfaces row, architecture §10, plan README pointer.
- Decisions: D-015.

## 2026-12-03 · Cloud AI behind a privacy gateway
- What: roadmap M12 (optional cloud AI with local redaction, preview/approve, local restore, fail-closed, audit log; leak gates); teams/ecosystem renumbered M13–M14; requirements privacy exception; architecture §9 (privacy gateway, AiProvider, separate `docsearch_cloud` package); README updated.
- Decisions: D-014 (supersedes the cloud clause of D-013).

## 2026-12-03 · Product roadmap
- What: `docs/roadmap.md` (principles; 1.0–4.0; M8 finance data incl. e-invoice XML, M9 finance checks, M10 meaning-based search, M11 cited local AI assistant, M12 small teams/data exchange, M13 plugin ecosystem; extending with AI coding agents); README "Beyond 1.0"; plan README pointer; CLAUDE.md docs table.
- Decisions: D-013.

## 2026-12-03 · Skill policy with harness tools
- What: skill policy in CLAUDE.md (create on repetition, scripts inside skills, maintain with code); new skill `docsearch-skill-authoring`; skill checks at task close, in review and in the gate retrospective; M0-T01 check script and M0-T05 network ban cover skill scripts; new task M0-T13 (plan_tool, state_tool, prepush_check, skill_lint). Plan only – no code written.
- Decisions: D-012.

## 2026-12-03 · Public README
- What: README.md for visitors (what, why, planned features, privacy, roadmap, developer links, contributing, licence); README maintenance added to CLAUDE.md docs table, task close, review checklist, milestone gate and pre-push check.

## 2026-12-03 · Push per milestone; language packs
- What: `docsearch-phase` §3a push procedure (tag `<M>-done`, safety checks, never force) and `pushing` stage in STATE/resume; language-pack architecture (§8) with only vi + en planned, UI catalogs per language, docs English with `docs/i18n/` reserved; tasks M1-T01, M1-T06, M2-T03, M2-T04, M3-T01, M4-T04, M5-T02 adjusted; backlog M7-T03.
- Decisions: D-010, D-011.

## 2026-12-03 · Public repository safety
- What: "Public repository" rules in CLAUDE.md; .gitignore safety section (office files, DBs, logs, generated/real data, local settings); new task M0-T12 with brief (hygiene scan + pre-commit hook); synthetic data rules (fictional names, checksum-failing MSTs) in M0-T06; real-data handling in M1-T10, M2-T13, M3-T05, M4-T06, M5-T12; reviewer and implementer rules; M0-T01 no longer runs `git init`.
- Decisions: D-008, D-009 (proposed).

## 2026-12-03 · Resumable Sonnet/Haiku workflow
- What: STATE.md resume pointer; `docsearch-phase` (Sonnet orchestrator, brief template, review checklist) and `docsearch-resume` skills; `docsearch-implementer` agent (Haiku); detailed briefs for M0-T01…T11; M0 plan aligned with briefs.
- Files: `docs/plan/STATE.md`, `docs/plan/briefs/M0/`, `.claude/skills/docsearch-phase/`, `.claude/skills/docsearch-resume/`, `.claude/agents/docsearch-implementer.md`, `CLAUDE.md`.
- Decisions: D-005, D-006, D-007.

## 2026-12-03 · Planning
- What: detailed plan (M0–M7), architecture, decision log, agent rules (CLAUDE.md) and project skills created.
- Files: `CLAUDE.md`, `docs/`, `.claude/skills/`.
- Decisions: D-001 … D-004.
