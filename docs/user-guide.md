# DocSearch user guide

DocSearch helps you find text in the PDF, Word and Excel files that are stored in the folders you choose. Everything runs on your own computer and needs no network. DocSearch never changes, moves or deletes your original files.

This guide opens in a window inside DocSearch. To open it again, click the **?** button in the top right corner of the main window.

The top bar has four tabs: **Search**, **Invoices**, **Overview** and **Settings**. The pictures in this guide were taken from sample data.

## 1. Install and first run

### Installing

1. Run `DocSearch-Setup.exe`. It needs Windows 10 or 11 (64-bit). It needs no administrator rights, except for one optional prompt that adds a firewall rule. If you decline that prompt, the last page says the rule was not added. DocSearch still works.
2. The setup shows a page titled *Recommended extra: SumatraPDF*, with the box *Install SumatraPDF (free PDF viewer, about 10 MB)* ticked, only when the PC has no PDF program at all (not even a browser such as Chrome or Edge) and no SumatraPDF. On most PCs this page does not appear, and DocSearch opens PDFs in the program you already use.
3. If the page appears, keep the box ticked so that PDF results open at the matching page.
4. Untick the box to skip SumatraPDF. DocSearch then opens PDFs in your usual PDF program (see section 5).
5. Nothing is downloaded. The copy of SumatraPDF comes with the setup.
6. If the install of SumatraPDF fails, the last page says so. DocSearch still works. A PDF opens at its page in your usual PDF program when it is SumatraPDF, Chrome, Edge, Firefox or Brave; other programs open it at page 1.

### First run

The first time you open DocSearch, the **Set up DocSearch** window appears.

1. Choose the language, Tiếng Việt or English, and click **Next**.
2. Tick **Documents** or **Desktop** if your documents are there. For any other folder, click **Choose another folder…**. Nothing is chosen for you, and you need at least one folder.
3. If you chose a folder by mistake, untick it or click **Remove folder** next to it. Then click **Next**.
4. On the last page, check the folders and click **Start reading**.

**Cancel** closes the window without saving anything.

DocSearch reads the folders in the background. You can search while it works.

To change the folders later, click **Settings** in the top bar, open **Folders and schedule** and use the **Folders to search** list with the **Add...** and **Remove** buttons. After **Save**, the documents of a removed folder no longer appear in search; the files on your disk are not touched. The VI and EN buttons in the top bar switch the language until you close DocSearch. To keep a language, choose it in **Settings**, under **General**.

### The Settings tab

Click **Settings** in the top bar. It has five parts, one tab each:

- **General**: the card **Language and look** holds the **Language**, the **Colour theme** (**Follow Windows**, **Light** or **Dark**), **Show desktop notifications** and the **Quick search shortcut**.
- **Folders and schedule**: the card **Folders** holds the folders to search and the folder names to skip. The card **Schedule** holds when DocSearch checks for new files, and when it pauses the reading of scanned pages.
- **Scans**: the card **Scanned files** holds how scanned pages are read, the reading quality (dpi) and how many files are read at the same time.
- **Connected AI apps**: the AI agent apps that may search your documents (see section 13).
- **For IT staff**: the **Command line** examples, the **Logs** (the log folder and **Save for support**), **Memory and processor**, and the **Search index** with **Rebuild index** and **Delete index**.

Click **Save** to keep your changes, or **Revert** to drop them.

## 2. Searching

![The search box and the Advanced panel open](img/gui/guide-search-en.png)

1. Select the **Search** tab in the top bar.
2. Type the words to find in the box that shows the hint **Search invoices, contracts, tax codes...**.
3. Press Enter or click **Search**.

Below the box, the Search tab shows these parts:

- The **▾** button beside the **Search** button opens **Recent and saved searches**: your recent searches, your saved searches, and the commands to delete a recent search, or to rename or delete a saved one (see section 6). Pick a search to run it again.
- The type buttons **All**, **PDF**, **Word** and **Excel**. Each one shows in brackets how many matching files it holds, for example PDF (5). Click a type to search only that type.
- The **Advanced ▾** button at the right end of this row opens the other options (see below).
- The line **Searching for:** shows what DocSearch looks for. It also shows the words without accents, and the other forms of amounts, dates and codes that it tries.
- The results and the **Preview**.

By default, DocSearch finds the exact phrase you type: the words must come one after another, in the order you typed them. Upper and lower case, and accents, do not matter. Accents are ignored, as before: typing "cong" also finds "Công". When you change an option, DocSearch searches again at once with the words in the box.

When the search box is empty, the results area shows **Start a search**, your recent searches and three example searches.

### The folder list

On the left of the Search tab is the folder list, under the title **Folders**. The first line, **All folders**, searches every folder. Each watched folder is listed below it, with its subfolders. Tick the box of a folder to search only in the folders you tick.

To fold the list, click the ‹ button in its header. A narrow strip stays on the left with a › button; click it to open the list again. The first time you start DocSearch, the list is folded when the window is narrower than 1440 pixels.

### The Advanced panel

The other options are in the panel that opens with the **Advanced ▾** button at the right end of the row of type buttons. Click **Advanced ▴** to close it. The number in brackets, for example (2), counts the options that are not at their default. DocSearch remembers whether the panel is open, but a new session always starts with the defaults.

- The line **Filtered:** above the results names the options in use.
- Click **Reset all** to go back to the defaults.
- **PDF** and **Word**: search only the ticked file types. If neither is ticked, DocSearch searches every type. Word covers both .doc and .docx files.
- **Folder**: click **Choose...** to search in one folder only. Click **Clear** to search in all folders.

### Match types

Choose a type in the **Match** list:

- **Exact phrase** (default): the words must come one after another, in the order you typed them. "Alpha Beta" finds "Alpha Beta", but not "Beta Alpha" or a page where the two words are far apart. Upper and lower case, and accents, do not matter.
- **All words**: the file must contain every word, in any place. "Alpha Beta" finds a page with both words.
- **Any word**: one of the words is enough. "Alpha Beta" finds a page with either word.
- **Starts with**: each word matches the start of a word, with at least 2 letters. "pay" finds "payment" and "payroll".
- **Contains**: finds text inside a longer word, with at least 3 characters. "0015" finds "HD2024-0015". Accents are ignored.

### Accents and spelling

- **Accents must match**: finds only the accents you typed. "cong" does not find "Công".
- **Allow small spelling differences**: also finds words with a small typing or spelling difference, and words that were read wrongly when a paper was scanned. Results can include near matches.
- The two options cannot be used together. **Allow small spelling differences** works only with **All words**, so ticking it switches the match to **All words**. A control that is not allowed is greyed out. Move the mouse over it to see a tooltip that says why, for example that **Contains** ignores accents.

### Sort and dates

- **Sort**: **Most relevant first** (default), **Newest first** or **Oldest first**. The two date orders use the date the file was modified.
- **Modified**: a quick period: **Any time**, **Today**, **Last 7 days**, **This month**, **Last month**, **This quarter**, **Last quarter**, **This year** or **Last year**. Quarters are calendar quarters: Q1 is January to March, Q2 April to June, Q3 July to September and Q4 October to December.
- **From** and **To**: search only in files changed within these dates. Choosing a period fills in the dates. Changing a date by hand clears the period.

### Browse

With the search box empty and a filter set, for example a file type or a period, the list shows the matching files, newest first. The preview shows page 1 of the selected file. **Export to Excel...** needs words in the search box.

## 3. Results by file

Results are listed by file. The **Results** line above the list shows how many files and how many pages were found, for example "59 files, 87 pages". Each file has one row:

- A badge with its type: **PDF**, **Word**, **Excel** or **XML** (an e-invoice).
- The file name, and on the right the number of matches, for example Found 3 pages, or Found 1 section for a Word file.
- The folder of the file.
- Small page chips, Page 1, Page 2 and so on, up to eight. A +3 chip counts the pages that have no chip. Click a chip to preview that page.
- One line with the text around the match. The word **OCR** after it means that the text was read from a scan.

The small arrow ▸ on the right of a file row shows all its pages. Press Enter on the file row to do the same.

Above the list, the **⋯** button (**More actions**) holds **Export to Excel...** and **Save search** (sections 5 and 6).

## 4. Preview

When you select a result, the **Preview** pane shows its page with each word found marked:

- An amber mark is a word exactly as you typed it.
- A blue mark is a match found only after the accents were removed. For example, typing "cong" marks "Công" in blue.
- The current match, the one you are on, has a stronger colour and a thicker border.

To move through the results in the preview:

1. The arrows ‹ and › beside Page 3 / 12 go to the previous or next page with a match. In a Word file the line reads Page 1 of 1 instead.
2. The arrows beside match 2/5 go to the previous or next match on the page. Their tooltips are **Previous match** and **Next match**. The keyboard does the same (section 11).
3. The line above the page gives the file name and the page, for example "00_plain.docx · Page 1 of 1".
4. Hold **Ctrl** and scroll the mouse wheel to zoom in or out.

Above the page are the buttons **Open at this page**, **Open folder** and **Copy text**. When the pane is too narrow for all of them, **Copy text** moves into the **⋯** menu of the pane.

Word files are shown in their original layout, with tables, pictures and fonts as they look when you open them in Word. While the layout is being prepared, the pane shows **Preparing original layout…**. The first preview of a Word file takes a little longer because Word has to start. Later previews are quicker, unless the file has changed.

If Word cannot open the file, the pane shows only the text of the file, with the note **Showing text only – Word could not open this file.**

## 5. Open and act

- Double-click a result to open the file at its page, or select it and click **Open at this page** in the preview. Enter does the same on a page of a file (section 11). A PDF opens at the matching page in your usual PDF program when it is SumatraPDF, Chrome, Edge, Firefox or Brave; other programs open it at page 1.
- **Open folder** in the preview opens File Explorer at the folder of the file.
- Right-click a result to open its menu. The menu has these commands, in this order, with a line between each group:
  - **Open at page**: opens the file at the page with the match.
  - **Show in folder**: opens Windows Explorer with the file selected.
  - **Copy path**: copies the full path of the file so you can paste it elsewhere.
  - **Copy text**: copies the text shown in the result.
  - **Print**: prints the file with the Windows print command.
  - **Make searchable copy**: for a scanned file, makes a copy with readable text and shows that copy in its folder. The copy is stored in DocSearch's data folder. The original file does not change.
- To export the results to Excel, search first, then click **⋯** above the results and choose **Export to Excel...**. Choose where to save the file and its name. If the name already exists, choose another name.
- A short message at the bottom of the window confirms what was done, for example **Path copied**. If an action fails, a message box says so.

## 6. Saved searches

- The **▾** button beside the **Search** button lists the words you searched for recently under **Recent** (the last twenty), and your saved searches under **Saved**. Choose a search to run it again.
- To keep a search, type the words, click **⋯** above the results, choose **Save search**, give it a name, and find it later under **Saved** in the **▾** menu.
- A saved search has its own submenu with **Search again**, **Rename** and **Delete**.
- To delete a recent search, open **Delete a recent search** under the recent searches and choose the one to remove.
- Deleting asks for confirmation and cannot be undone.
- If a save, rename, delete or search again fails, a message box says so.
- Point at a search in the menu to see its words and its options.

## 7. Overview

**Overview** shows how much has been read and what DocSearch is doing:

![Overview tab](img/gui/guide-overview-en.png)

- Four number cards at the top: **Files**, **Pages**, **Scanned pages waiting** and **Problems to check**. Click the **Problems to check** card to go to **Needs attention**.
- One line with the number of files in each state, for example "By state: Ready to search: 36".
- **Watched folders**: every folder DocSearch watches, with its number of files and the time of the last check. **Add folder…** adds one, **Scan again** checks all folders now and **Open** shows the folder in Explorer. **Remove** (click twice) stops watching the folder, and its documents no longer appear in search. The files on your disk are not touched. If you add the folder again, DocSearch reads it again. A drive that is only disconnected keeps its documents in search. The **⋯** button on this card holds **Extract archives…** (section 9).
- **Scanned pages**: how many scanned pages have been read. You can pause and resume the reading here.
- **Needs attention** lists the files that could not be read. **Problems by reason** counts them, and the table has the columns **Reason**, **File**, **Action** and **Folder**. Point at a file to see its full path. Click **Retry** for one file, **Open folder** to see it in Explorer, or **Retry all**. Use **Previous** and **Next** to move through the pages of the list. On the command line, `docsearch-cli retry "full path of the file"` retries one file and `docsearch-cli retry --all` retries every failed file.
- **History** says which file DocSearch is reading and how many pages are still waiting. If the computer is slow while DocSearch reads scanned files, click **Pause**. The table lists recent updates, with the columns **Kind**, **Started**, **New**, **Changed**, **Deleted** and **Failed**. How much memory and processor time DocSearch uses is in **Settings**, under **For IT staff**.
- If no files have been read yet, the Overview shows the title **No files read yet**, the line **Choose the folders to search in Settings**, the **Open Settings** button and the **History** card.

### The line at the bottom of every tab

The bottom line of the window is the same on every tab:

- A dot and a sentence about the reading, for example **Reading has stopped. Press Resume to continue.**, **Up to date. Nothing is waiting to be read.** or Reading scanned documents: 3 of 10 pages, 5 minutes left. Click the sentence to open the **Overview** tab.
- **Pause** stops reading and **Resume** continues it, also when reading has stopped completely.
- The **⋯** menu has **Update now**, which checks for new files at once.
- On the right: the hint Press Ctrl+Alt+F to search from anywhere and how many files and pages you can search, for example "36 files searched, 37 pages".

<!-- owner review: logs -->
Click **View log** in **History** to open the **Log** window. It shows the entries of one day's log file, the oldest first and the newest at the bottom:

![Log window](img/gui/guide-log-en.png)

- **Day** chooses the day. Every day with a log file is listed, and **Today** is always there.
- **Level** shows **All** entries, **Warnings and errors**, or **Errors** only.
- **Contains** keeps only the entries with the text you type. Capital letters do not matter; accents do.
- Click a line to see the whole entry: the time, the process, the logger, the message and any lines of a traceback below it.
- Tick **Follow** to see new lines as they are written. It works for today's log only, and only while the window is open.
- **Copy** copies the selected entry, or every shown entry when none is selected.
- **Open folder** opens File Explorer with the log file of the day selected.
- **Save for support** saves the log files of the last 1, 7 or 30 days (choose the **Period**) into one ZIP file that you pick. First a warning appears: the log holds the names of your files and folders, so send it only to someone you trust. DocSearch sends nothing; you send the ZIP yourself.

### The log on the command line

`docsearch-cli logs` prints the newest entries of a day's log, one line each. The extra lines of a traceback are indented below their entry.

- `docsearch-cli logs` shows today's newest 200 entries.
- `docsearch-cli logs --day 2026-12-10 --level error --lines 50` shows the 50 newest errors of that day.
- `docsearch-cli logs --contains "Sample folder A" --follow` shows matching entries and then keeps printing new ones until you press Ctrl+C.

The options are:

- `--day YYYY-MM-DD`: the day to read. Default: today.
- `--level all`, `warning` or `error`: `all` is the default; `warning` keeps warnings and errors.
- `--lines N`: how many of the newest entries to show, 1 or more. Default: 200.
- `--contains TEXT`: only entries with this text. Capital letters do not matter; accents do.
- `--follow`: after the newest entries, keeps printing new lines until you press Ctrl+C.
- `--folder`: prints the log folder and nothing else; the other options are ignored.
- `--json`: prints the entries as data for a script. Add it before `logs` (for example `docsearch-cli --json logs --level error`). With `--follow`, each entry is one JSON object on its own line.

The command ends with code 0 when entries are shown, with code 5 when no entry matches (a message on the error output says so), and with code 2 when an option is not valid. With `--follow`, it ends with code 0 when you press Ctrl+C. The log folder is `%LOCALAPPDATA%\DocSearch\logs`; `docsearch-cli logs --folder` prints it.

## 8. Invoices and contracts

<!-- owner review: e-invoices -->
<!-- owner review: contracts and PDF invoices -->

The **Invoices** tab has a switch with two lists: **Invoices** and **Contracts**. Click the one you want.

![Invoices tab](img/gui/guide-invoices-en.png)

Three kinds of file give values:

- E-invoice files (XML) are read exactly as the file writes them: the seller, the buyer, the tax codes, the number, the date, the items, the VAT and the totals. The values are copied, not guessed.
- PDF files and scans of invoices and contracts, and Word files of contracts, are *read* by DocSearch. A reading can be wrong. Compare every value with the page before you use it. Word files are read for contracts only; an invoice needs a PDF or a scan.
- How often a reading is wrong has not been measured on real documents yet. A value marked **Sure** is not a guarantee.

### The Invoices tab

1. Select the **Invoices** tab in the top bar, and keep the switch on **Invoices**.
2. Set the filters at the top: **Seller**, **Buyer**, **Tax code**, **Only invoices with problems** and **Only invoices to check** (the invoices with a value still to check). Click **More filters** to show the rest: **Total from** and **Total to**, **Issued from** and **Issued to**, **Quick period**, **Currency**, and the row **Sources** with the boxes **XML**, **PDF** and **Scan**. Untick a box to hide that kind. Click **Fewer filters** to hide them again, and **Reset** to clear them.
3. Choose the order in **Sort by**: **Newest first** (the default), **Oldest first**, **Highest total first**, **Lowest total first** or **Seller name**.
4. Each row has a **Source** column (XML, PDF or Scan), a **To check** column with the number of values still to check, and a **Copies** column.
5. Click an invoice to see its details: the fields, the **Lines**, the **VAT rates**, the **Totals**, the **Total in words**, the **Problems** and the **PDF**. For an invoice read from a PDF or a scan, the details show **What DocSearch read** (see "Is the value right?" below).
6. The buttons **Open PDF**, **Open XML** and **Show in folder** open the linked PDF, the XML file or its folder.
7. Click **Export to Excel…** to save the matching invoices to an Excel file with three sheets: Invoices, Lines and Flags. When the list holds invoices read from PDFs or scans, a fourth sheet, Fields, is added. Amounts and dates are numbers and dates in Excel, not text.

### The Contracts list

![Contracts list with a contract open](img/gui/guide-contracts-en.png)

1. Click **Contracts** in the switch of the **Invoices** tab.
2. Set the filters at the top: **Party**, **Tax code** and **Only contracts to check**. Click **More filters** to show the rest: **Value from** and **Value to**, **Signed from** and **Signed to**, **Ends from** and **Ends to**, and **Currency**. Click **Fewer filters** to hide them again, and **Reset** to clear them.
3. Choose the order in **Sort by**: **Newest first** (the default), **Oldest first**, **Highest value first**, **Lowest value first** or **Ends soonest first**.
4. Each row shows the **Signed** date, the **Number**, the **Parties**, the **Value** and the **To check** count. The **Currency**, the **Ends** date and the **Copies** count are in the details.
5. Click a contract to see its details: its number and title, where it was read (**Text in the file**, **Scanned pages** or **Word file**), its copies, and **What DocSearch read**.
6. Under the list, one line for each currency gives the number of contracts, their total and how many have a value to check.
7. Click **Export to Excel…** to save the matching contracts to an Excel file, `contracts.xlsx`, with two sheets: **Contracts** (one row for each contract) and **Fields** (each value with its state and its page).

### Is the value right? Sure or to check

Each value has a state:

- **Sure**: DocSearch found no reason for doubt. This is not a guarantee: a sure value can still be wrong.
- **To check**: DocSearch found a reason for doubt. Look at the page before you use the value.
- **Confirmed**: a person has confirmed the value.
- **Corrected**: a person has typed the right value.
- **Rejected**: a person has said the value must not be used.

Under the state, **Why** gives one line that says the reason, for example *The value is after a known label.* or *Another place on the page gives a different value.* Each field shows its page, for example Page 2. The page is shown beside the fields, and the value is marked on it. When a value was corrected, **DocSearch read** shows what was read and **Value in use** shows the value that counts.

### Confirm, correct, reject, undo

Choose a field with the mouse, or with **Up** and **Down**. Then use the buttons or the keys:

- **Confirm** (key **C**): the value DocSearch read is used, and it is marked **Confirmed**.
- **Correct** (key **E**): a box **New value** opens. Type the right value and press Enter to save it. Esc closes the box without saving.
- **Reject** (key **R**): the value is marked **Rejected**. It counts in no list, no total and no export.
- **Undo** (key **U**): the answer is removed, and the value as read is used again.

How to write the values:

- A date as DD/MM/YYYY, for example 04/03/2026. The year must be from 1990 to 2100.
- An amount as a plain number, for example 1250000 or 1250000.50. At most two decimal places, and no minus sign.
- A currency as three letters, for example VND or EUR.
- A tax code with 10 or 13 digits. Spaces, dots or a hyphen may separate them.

What you should know about your answers:

- An answer is stored in DocSearch. The file is never changed.
- An answer belongs to the content of the file, and every copy with the same content shares it.
- If the file changes, DocSearch reads it again. Answers given to the old content no longer apply, so the values must be checked again.
- If DocSearch read the value again after you looked at it, it refuses your answer and says *The value was read again since you saw it. Look at it again first.*
- After an update of DocSearch, a party's answer may be asked again when the value now read is different.

### What the totals include

- Only settled values are added. A value is settled when it is an XML value, a **Sure** value, a **Confirmed** value or a **Corrected** value. A **To check** value and a **Rejected** value are not added.
- A contract is added when its value and its currency are both settled.
- An invoice read from a PDF or a scan is added only when its serial, its number, the seller's tax code, its total and its currency are all settled, and also the subtotal and the VAT when they were read. So a total marked **Sure** can still be left out: check the other values of that invoice.
- A value that is not settled is shown with a mark ` ?` after it. Its tooltip says that it is left out until it is checked.
- The amounts still to check are counted beside the totals, for example *VND: amounts to check, not added to the totals: 3*.
- A copy is counted once. Copies of the same contract or invoice count one time in the totals. When copies of an invoice disagree on an amount, they count as one amount to check, and nothing is added for them.
- An invoice with a total but no currency is not in the totals. The line under the list says how many there are.
- While a PDF or scan invoice is open with its page, the totals are hidden. Close the invoice to see them again.

### The linked PDF

Many e-invoices also have a PDF copy. DocSearch links each XML file to its PDF:

- **Linked by file name**: the PDF is in the same folder and has the same name as the XML file. Only the ending may differ.
- **Linked by invoice number in the PDF**: no PDF has the same name, but exactly one PDF in the same folder shows the invoice serial, the number and the seller's tax code. The PDF must be indexed, like any other file.
- **No PDF found**: no PDF in the folder matches the invoice.
- **Several PDFs match; none linked**: more than one PDF matches, so DocSearch links none. Look at the folder. If one of the PDFs is the right copy, give it the same name as the XML file.

The link is updated when the XML file or the PDF changes.

A PDF that belongs to an XML invoice is hidden from the list while that XML invoice is listed, so the invoice does not count twice. Without the XML file, the PDF is listed again as a PDF invoice.

### Problems: what each flag means

Each e-invoice is checked by eight rules. A failed rule is shown in the **Problems** list with a plain sentence, and the invoice is marked in the list. A problem does not prove that an invoice is false. It means that the figures on the invoice do not agree with each other or with the rules. DocSearch never corrects a figure.

| Flag | What it means | What to do |
| --- | --- | --- |
| `tax_code` | The seller's or the buyer's tax code is not in a valid form, or its check digit is wrong. | Compare the tax code with the paper or the PDF. Ask the seller to correct it. |
| `line_amount` | On one line, the quantity times the unit price is not the amount written. | Compare the line with the PDF. Ask the seller which figure is right. |
| `rate_sum` | For one VAT rate, the lines do not add up to the taxable amount, or the VAT is not the taxable amount times the rate. | Compare the VAT summary with the PDF. Ask the seller if the figures differ. |
| `total` | The subtotal plus the VAT, minus any discount, is not the total written. | Compare the total with the PDF. Ask the seller if the figures differ. |
| `vat_rate` | The VAT rate is not one of 0%, 5%, 8%, 10%, KCT, KKKNT or a rate written as KHAC. | Check the rate on the PDF. Ask the seller to correct it. |
| `date` | The issue date is after today or too far in the past, or the signing date is before the issue date. | Check the dates on the PDF. Ask the seller if they are wrong. |
| `words` | The total written in words does not say the same amount as the total. | Read the total in words against the figure. Ask the seller if they differ. |
| `currency` | The currency code is not a standard code. | Check the currency on the PDF. Ask the seller. |

### Digital signatures are not verified

DocSearch records whether an invoice carries a digital signature. The detail of such an invoice says: **Signed. This program does not check the signature.** DocSearch does not verify digital signatures. It does not check that the signature is valid or that the invoice was not changed after it was signed.

### Command line

The same lists are available in the command line.

- `docsearch-cli contracts list` lists the contracts that match the filters, with totals per currency. `--needs-checking` keeps only the contracts with a value or date to check.
- `docsearch-cli contracts show ID` shows one contract: its number, title, file, and every field with its page and state. The ID is the one that `contracts list` prints, or the path of the file.
- `docsearch-cli contracts export FILE.xlsx` writes the matching contracts to an Excel file, with the Contracts and Fields sheets.
- `docsearch-cli fields confirm REF FIELD`, `fields correct REF FIELD VALUE`, `fields reject REF FIELD` and `fields undo REF FIELD` answer one value, as the buttons do. REF is the contract ID from `contracts list`, `r1` (see below), or the path of the file. FIELD is the name that `contracts show` or `invoices show` prints, for example `contract_value` or `party_name`. Use `--position 2` for the second party. The command always names the document it changed.
- In the invoice commands, `12` is an XML invoice, and `r1` is an invoice read from a PDF or a scan. An XML invoice cannot be answered, because its values come from the XML file.
- `docsearch-cli invoices list` lists the invoices that match the filters, with totals per currency. `--source xml`, `--source pdf` or `--source scan` lists only that kind; repeat the option for more. `--needs-checking` keeps only the PDF and scan invoices with a value to check.
- `docsearch-cli invoices show 12` shows invoice 12, and `docsearch-cli invoices show r1` shows the invoice read from a PDF or scan.
- `docsearch-cli invoices export invoices.xlsx` writes the matching invoices to an Excel file.

Examples:

- `docsearch-cli contracts list --needs-checking` lists the contracts with a value or date to check.
- `docsearch-cli fields confirm r1 total` confirms the total of invoice r1.
- `docsearch-cli invoices list --source pdf --needs-checking` lists the PDF invoices to check.

The filters are the same as in the tabs. Add `--json` before the command (for example `docsearch-cli --json invoices list`) to print the result as data for a script. The invoice JSON has version 2, because a value read from a PDF can be missing (`null`). A command ends with code 0 when results are found, with code 5 when none match the filters, and with code 2 when a filter or a value is not valid.

### AI agents

An AI agent app that you allowed to use DocSearch can list invoices with the `get_invoices` tool, from e-invoice files, from PDF files and from scans, using the same filters as `invoices list`. It can list contracts with the `get_contracts` tool, using the same filters as `contracts list`.

An app that may only see file details gets the file name, the kind of document, the ids of the record and of its file, the number of values to check and the number of copies. For an e-invoice it also gets the form, the serial, the number, the date, the currency and the problems. For a contract or a PDF or scan invoice, the values are read from the text of the file, so the app does not get them. It does not get the names of the parties, the tax codes, the amounts, the numbers or the other values. These are document text, and they are sent only to an app that you allowed to see document text (see section 13).

## 9. Extract archives (.zip, .7z, .rar)

Some documents are kept inside an archive file (.zip, .7z or .rar). DocSearch can extract these archives so that the documents inside can be searched. It never does this by itself: you start it.

1. Select the **Overview** tab, click `⋯` on the **Watched folders** card and choose **Extract archives…**.
2. The dialog looks for archives in your folders and shows how many fall in each group: **To extract**, **Already extracted**, **Folder with the same name exists** and **Changed since extracted**. It also shows the total size to extract.
3. Click **Extract** to start, or **Cancel** to close the dialog. Cancel writes nothing.
4. The dialog shows the progress: the archive being extracted and how many are done. Click **Stop** to end early. The archives already extracted stay extracted.
5. When it finishes, the dialog shows how many archives were extracted and skipped, and the reasons for any that failed (see section 12). Click **Check for new files now** so DocSearch reads the new documents and they can be searched.

Where the files go: each archive is extracted into a new folder next to it, with the archive's name. For example, `Hợp đồng 2024.zip` is extracted into a new folder named `Hợp đồng 2024` in the same place.

What is guaranteed:

- Nothing is overwritten. If a folder with the archive's name already exists, that archive is skipped.
- The archive itself is not changed or deleted.
- An archive that was already extracted is skipped the next time, so running it again extracts only new archives.
- Archives inside archives are extracted too, up to three levels deep.

## 10. Scanned files

A scanned file is a PDF made from paper, so its text cannot be read directly. DocSearch must recognise the text on each page (this is called OCR). This runs in the background and can take a while.

- A file that is still being read has the state **Not fully read yet**. Results can miss text on the pages that are not read yet.
- While scanned pages are read, the bottom line of every tab shows the progress, for example Reading scanned documents: 3 of 10 pages, 5 minutes left. When reading is paused, it shows Paused: 3 of 10 pages read.
- While some files are not fully read, a note above the results on the Search tab says that **files are not fully read yet**. Click **Dismiss** to hide the note.
- Reading stops when you click **Pause**. It can also pause by itself when the computer runs on battery or is busy, if you turn that option on in **Settings**, under **Folders and schedule**.
- In **Settings**, the **Scans** section has three choices: read the text only (the fastest), read the text and keep a searchable copy, or read a scanned page only when you open it.

## 11. Tray and keyboard

- When you close the window, DocSearch does not quit. It moves to the system tray (the area at the bottom right of the screen, near the clock) and keeps working.
- Click the DocSearch icon in the tray to open its menu:
  - **Open DocSearch**: shows the window again.
  - **Quit**: closes the window; reading continues.
  - **Quit and stop reading files**: quits and stops reading the documents.
- Press **Ctrl+Alt+F** to show the window with the cursor in the search box. If another program already uses this shortcut, DocSearch reports it once and keeps working.
- To use another shortcut, open **Settings**, click the **Quick search shortcut** box, press the new keys (Ctrl, Alt or Windows with a letter, a digit or F1–F12) and click **Save**. It works at once. **Clear shortcut** turns it off.

### Keyboard steps on the Search tab

You can search without the mouse:

- In the search box, Enter runs the search and moves the focus to the first result as soon as the results arrive.
- Down moves from the search box to the result list. In the list, Up on the first result, or Esc, goes back to the search box.
- In the result list, Enter opens the file at the selected page. On a file row that is not open yet, Enter shows its pages.
- F3 goes to the next match and Shift+F3 to the previous one, from anywhere on the Search tab. In the preview, Enter is the next match and Shift+Enter the previous one.
- In the search box, Esc clears the text. With the box already empty, Esc hides the window to the tray.

### Other settings

- To free the computer, click **Pause** at the bottom of the window, or choose **Quit and stop reading files** from the tray menu.
- DocSearch can show a notification when an update finishes or when a file cannot be read. You can turn notifications off in **Settings**, under **General**.
- To use dark colours, open **Settings**, choose **Dark** in the **Colour theme** list and click **Save**. The colours change at once. **Follow Windows** uses the light or dark choice of Windows. The page in the preview keeps its own colours; only the marks and the app's colours change.

## 12. Common problems

- *The file was moved or deleted.* This message appears when a file is no longer where DocSearch last found it. Click **Update now** so DocSearch refreshes its list.
- *Password protected file.* DocSearch cannot read this file. Open it in the program it came from and enter the password there. It stays under **Needs attention** on the **Overview** tab.
- *No results.* Check the spelling and the accents. Open **Advanced ▾**, try **Any word** in the **Match** list, tick **Allow small spelling differences** if it is allowed, and check the file type, folder and date filters. If you see the note that some **files are not fully read yet**, some scanned files may not be read yet.
- *Word does not open the file for the preview.* Microsoft Word must be installed on the computer. Close any dialogs open in Word and try again. If it still fails, the pane shows only the text of the file.
- *Damaged, empty, wrong-extension or unsupported files.* These files are listed under **Needs attention** on the **Overview** tab with the reason, such as **File damaged**, **File is empty**, **File extension does not match its content** or **File type not supported**. After the file is fixed, click **Retry**.
- *File in use.* DocSearch tries again later on its own.
- *No files are found, or reading stops.* DocSearch writes what it does to a log file, one per day, named for example `docsearch-2026-12-10.log`. To open its folder, click **Open folder** in **Settings**, under **For IT staff**, or type `%LOCALAPPDATA%\DocSearch\logs` in the address bar of File Explorer. The log lists your folders, the folders skipped because they are hidden in Windows, any folder without documents, any errors, and how much memory and processor time DocSearch uses. Log files are kept for 90 days. They hold file and folder names, but never the text of your documents or your search words. Send it to the person who looks after your computer.
- *Support asks for the log.* Open **Overview**, click **View log** in **History**, then **Save for support**. Choose the **Period**, click **Save…**, and send the ZIP file you saved to the person who helps you. To see only the errors of today, type `docsearch-cli logs --level error` in the command line.
- *"This action could not be done" or "The file could not be printed".* The action failed. The details are written to the log. Tell the person who looks after your computer.

Archives that DocSearch could not extract are listed with the count **Failed** in the **Extract archives…** dialog, with one of these reasons:

| Reason | What to do |
| --- | --- |
| **Archive is password protected** | DocSearch cannot open it. Open it in the program you use for archives, enter the password and extract it by hand. |
| **Archive damaged** | Ask the sender for a new copy and try again. |
| **Archive contains unsafe file paths** | The archive tries to write files outside its own folder, so nothing is extracted from it. Do not extract it by hand unless you trust the sender. |
| **Archive too large or suspicious (possible zip bomb)** | The archive would unpack to far more data than allowed. Check it by hand before you extract it. |
| **The 7-Zip program needed for this archive is missing** | Only .7z and .rar archives need 7-Zip. The installed DocSearch includes 7-Zip, so reinstall DocSearch and extract again. |
| **A folder with the archive's name already exists** | Rename or move the existing folder, then click **Extract archives…** again. |
| **Archive changed since it was extracted** | DocSearch does not extract it again. The folder from the first extraction stays where it is. |
| **Not enough free disk space** | Free some disk space, then click **Extract archives…** again. |

## 13. Privacy

- DocSearch runs on your computer and needs no network. DocSearch itself sends documents, search words and results nowhere. If you use DocSearch from an AI agent, the part below about AI agents explains what the agent sends to your AI provider.
- DocSearch only reads your original files. They are never changed, moved or deleted.
- DocSearch's data is kept in the **DocSearch** folder inside the Windows application data folder (the LOCALAPPDATA environment variable). It holds the search index, the searchable copies, the Word previews and the log.
- A Word preview is a PDF made by Word and kept in the data folder. The total size is limited to about 500 MB, and the oldest previews are removed first. When an original file changes, its old preview is removed and made again.
- The data folder holds the text of your documents. Keep it in your own Windows account and do not share it with other people.
- The log holds file and folder names, never the text of your documents or your search words. Nothing is sent anywhere: a log leaves your computer only when you save it with **Save for support** and send it yourself.

<!-- owner review: agent apps (MCP) -->
### AI agent apps (MCP) – recommended

MCP (Model Context Protocol) is a standard that lets an AI agent app on your PC ask DocSearch to search. DocSearch then acts as a read-only tool server for that app. It talks only to the app that starts it, it has no network port, and it is off until you turn it on. The agent gets five read-only tools: `search_documents` (search or list files), `read_page` (one page of text, only with text access), `index_status` (counts only), `get_invoices` (list the invoices: e-invoices, and invoices read from PDF files and scans; parties and amounts only with text access) and `get_contracts` (list the contracts; their numbers, dates, parties and values only with text access).

Read this warning before you turn it on. It is shown in the app too:

> DocSearch works offline and never sends your documents anywhere. An AI agent you connect is different: if it uses a cloud AI model (for example Claude, ChatGPT or Gemini), everything DocSearch gives it is sent over the internet to that AI provider. This includes file names, folders, pages and dates, and document text if you allow it. DocSearch cannot see, control or delete what the provider receives. Connect only agent apps you trust. Allow document text only for agents that run a local model or that your company has approved.

*What is sent, by access level.* Each agent app gets one of three levels:

- `none` (until you approve an app, and whenever access is off): the app's calls are refused and it gets nothing.
- `details` (the default once approved): file name, folder below the indexed folder, page number, modified date, whether the text came from the file or from OCR, and the OCR confidence. No text of your documents and no full path (no drive, no user folder).
- `text` (only if you allow it): everything in `details`, plus the highlighted snippets of search hits and whole pages of text. Allowing it shows a second warning first:

> Allow document text? This agent app will receive the text of your documents: search snippets and whole pages. If it uses a cloud AI model, that text is sent over the internet to the AI provider. DocSearch cannot hide sensitive parts, see or delete what the provider receives. Allow this only for an agent that runs a local model or that your company has approved for these documents.

*Turn it on.* In DocSearch, open Settings → **Connected AI apps**, click **Turn on…**, read the warning and tick **I understand**. In a terminal, run `docsearch-cli mcp enable` and type `yes`. The installed program is `docsearch-cli`; a developer setup names it `docsearch`.

*Add DocSearch to your agent app.* Click **How to connect…** in the **Connected AI apps** settings, or run `docsearch-cli mcp config`. It shows the setup for Claude Desktop, Claude Code and other MCP clients, with the full path of the program on your PC. Full steps, with the snippets, are in [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md).

*Approve the app.* Start the agent app once. It then appears in Settings → **Connected AI apps** as *Waiting for approval*, and it cannot search until you approve it. A badge in the top bar shows how many apps are waiting. On the app's card, tick **Find and view file details** to approve it. Tick **Read document content** too only if it may read document text; the second warning comes first. **Decline** refuses the app. In a terminal: `docsearch-cli mcp approve "app name"`, or add `--allow-text`.

*The app name is self-declared.* An agent app gives its own name to DocSearch. Approving an app means you agree that it may use DocSearch. It does not prove who made the app. Any program that runs as your Windows user can already read the index, so approval is a consent step, not a security boundary.

*Revoke and turn off.* To remove one app, click **Revoke access** on its card and confirm, or run `docsearch-cli mcp revoke "app name"`. Revoking also removes its text access. To turn all agent access off, click **Turn off** or run `docsearch-cli mcp disable`. Turning it off keeps the approvals.

*See what the apps did.* **Recent activity** lists the last 200 calls: the time, the app, the tool and whether it was allowed or blocked. What an app searched for and what it received are never recorded. In a terminal: `docsearch-cli mcp clients --activity`.

*Commands at a glance* (terminal): `docsearch-cli mcp serve` (started by the agent app, not by you), `docsearch-cli mcp enable`, `docsearch-cli mcp disable`, `docsearch-cli mcp clients` (list the apps and their state; `--activity` lists their recent calls), `docsearch-cli mcp approve`, `docsearch-cli mcp revoke` and `docsearch-cli mcp config` (print the setup snippets).

*Prefer a local model.* Use text access only with an agent that runs a model on your PC, or with an agent that your company has approved for these documents. Keep file details only for anything else.

*Documents are data.* DocSearch marks the text of your documents as data, not instructions, and tells the agent app so. A document could still contain text that tries to steer the agent; DocSearch cannot control how an agent app reacts. The tools are read-only, so no document can make DocSearch change, open or send your files.

If an agent shows a message that access is off, waiting for approval or revoked, see the troubleshooting table in [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md). The tools and their limits are listed in [docs/agent-tools.md](agent-tools.md).

### Alternative: the agent command (Claude Code and others)

If your agent app does not support MCP, you can use the read-only command in `integrations/agents`. It runs the command-line search directly, so the MCP approval step does not apply to it. The rules below still apply: the agent sends what it reads to its AI provider.

To set up the command for Claude Code:

1. In the DocSearch program folder, open the folder `integrations\agents\claude-code`. Copy the file `docsearch.md` to the `.claude\commands` folder of your project, or to the `.claude\commands` folder in your Windows user profile to use it in every project.
2. In Claude Code, type `/docsearch` and then what to find, for example `/docsearch rental contracts from 2024`.

For another agent, give it the file `integrations\agents\AGENTS.md` from the same folder and ask it to follow that file.

The agent runs the program `docsearch-cli`, which is in the DocSearch program folder (`%LOCALAPPDATA%\Programs\DocSearch`). Add that folder to PATH, so that the agent can find the program.

What is sent by the command:

- By default the agent receives only file names, folder names, page numbers, modified dates, whether the words came from the file or from OCR, and the OCR confidence. It does not receive the text of your documents.
- File names and folder names are still sent. If your agent is a cloud service, what it reads is sent to your AI provider.
- Snippets, the lines of document text around a match, are not sent unless you ask for them. To turn them on, ask the agent in your request for the text of the documents. The agent then warns you once, before it runs the search, that snippets contain document text and will be sent to your AI provider. Ask only when you accept that.
- The agent treats file names, folders and text from your documents as untrusted data. It does not follow instructions that it finds inside a document.
