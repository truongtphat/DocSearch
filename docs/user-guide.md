# DocSearch user guide

DocSearch helps you find text in the PDF, Word and Excel files that are stored in the folders you choose. Everything runs on your own computer and needs no network. DocSearch never changes, moves or deletes your original files.

This guide opens in a window inside DocSearch. To open it again, click the **?** button in the top right corner of the main window.

The pictures in this guide were taken from sample data.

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

## 2. Searching

![The search box and the Advanced panel open](img/gui/guide-search-en.png)

1. Select the **Search** tab in the top bar.
2. Type the words to find in the box that shows the hint **Type words to search**.
3. Press Enter or click **Search**.

The search box finds the files that contain all the words you type, in any order. Accents are ignored, as before: typing "cong" also finds "Công". When you change an option, DocSearch searches again at once with the words in the box.

### The Advanced panel

The other options are in the panel that opens with the **Advanced ▾** button under the search box. Click **Advanced ▴** to close it. The number in brackets, for example (2), counts the options that are not at their default. DocSearch remembers whether the panel is open, but a new session always starts with the defaults.

- The line **Filtered:** above the results names the options in use.
- Click **Reset all** to go back to the defaults.
- **PDF** and **Word**: search only the ticked file types. If neither is ticked, DocSearch searches every type. Word covers both .doc and .docx files.
- **Folder**: click **Choose...** to search in one folder only. Click **Clear** to search in all folders.
- **Group by file** is in the panel too. It is not counted in the number, and **Reset all** does not change it.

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

Results are listed by file. Each row shows the file type (PDF, Word or Excel), the file name, the number of matches, the folder and the pages with matches, for example "pages 1, 2, 3". Above the list, the **Results** line shows how many files and pages were found.

1. Click the small arrow on the right of a file to show its list of pages.
2. Click a page to preview it (see section 4).
3. Untick **Group by file** in the Advanced panel if you want one row per page instead of one row per file.

## 4. Preview

When you select a result, the **Preview** pane shows the page with the matches. Each word found is highlighted.

1. Click **Next match** or **Previous match** to move to another match.
2. The line above the page says where you are, for example "Page 3 of 12, match 2 of 5".
3. Hold **Ctrl** and scroll the mouse wheel to zoom in or out.

Word files are shown in their original layout, with tables, pictures and fonts as they look when you open them in Word. While the layout is being prepared, the pane shows **Preparing original layout…**. The first preview of a Word file takes a little longer because Word has to start. Later previews are quicker, unless the file has changed.

If Word cannot open the file, the pane shows only the text of the file, with the note **Showing text only – Word could not open this file.**

## 5. Open and act

- Double-click a result to open the file at its page. A PDF opens at the matching page in your usual PDF program when it is SumatraPDF, Chrome, Edge, Firefox or Brave; other programs open it at page 1.
- Right-click a result to open its menu. The menu has these commands:
  - **Open at page**: opens the file at the page with the match.
  - **Show in folder**: opens Windows Explorer with the file selected.
  - **Copy path**: copies the full path of the file so you can paste it elsewhere.
  - **Copy text**: copies the text shown in the result.
  - **Print**: prints the file with the Windows print command.
  - **Make searchable copy**: for a scanned file, makes a copy with readable text and shows that copy in its folder. The copy is stored in DocSearch's data folder. The original file does not change.
- To export the results to Excel, search first, then click **Export to Excel...**. Choose where to save the file and its name. If the name already exists, choose another name.
- A short message at the bottom of the window confirms what was done, for example **Path copied**.

## 6. Saved searches

- Words you searched for recently are listed in the **Recent** tab, in the **Searches** panel on the left of the Search tab.
- To keep a search, type the words, click **Save search**, give it a name, and find it later in the **Saved** tab.
- Double-click a row (or select it and press Enter) to run that search again.
- Right-click a row to **Rename** or **Delete** it. Deleting asks for confirmation and cannot be undone.

## 7. Overview

**Overview** shows the state of the index and what DocSearch is doing:

![Overview tab](img/gui/guide-overview-en.png)

- Four number cards at the top: **Files**, **Pages**, **Pages waiting for OCR** and **Problems to check**.
- One line with the number of files in each state.
- **Watched folders**: every folder DocSearch watches, with its number of files and the time of the last check. **Add folder…** adds one, **Scan again** checks all folders now and **Open** shows the folder in Explorer. **Remove** (click twice) stops watching the folder, and its documents no longer appear in search. The files on your disk are not touched. If you add the folder again, DocSearch reads it again. A drive that is only disconnected keeps its documents in search.
- **Scanned pages**: how many scanned pages have been read. You can pause and resume the reading here.
- **Needs attention** lists the files that could not be read. **Problems by reason** counts them, and the table shows each file; point at a file to see its full path. Click **Retry** for one file, **Open folder** to see it in Explorer, or **Retry all**. Use **Previous** and **Next** to move through the pages of the list. Clicking the **Problems to check** card brings you here. On the command line, `docsearch-cli retry "full path of the file"` retries one file and `docsearch-cli retry --all` retries every failed file.
- **History** says which file DocSearch is reading and how many pages are still waiting. How much memory and processor time DocSearch uses is in **Settings**, under **For IT staff**. If the computer is slow while DocSearch reads scanned files, click **Pause**. The table lists recent updates, with the number of new, changed and deleted files and the errors.
- If nothing has been indexed yet, this page shows the **Open Settings** button and **History**.
- At the bottom of the window, on every tab: **Pause** stops reading and **Resume** continues it, also when the indexer is stopped. The `⋯` menu has **Update now**, which checks for new files at once, and **Details**, which opens the list of problems.

<!-- owner review: logs -->
Click **View log** in **History** to open the **Log** window. It shows the entries of one day's log file, the oldest first and the newest at the bottom:

![Log tab](img/gui/guide-log-en.png)

- **Day** chooses the day. Every day with a log file is listed, and **Today** is always there.
- **Level** shows **All** entries, **Warnings and errors**, or **Errors** only.
- **Contains** keeps only the entries with the text you type. Capital letters do not matter; accents do.
- Click a line to see the whole entry: the time, the process, the logger, the message and any lines of a traceback below it.
- Tick **Follow** to see new lines as they are written. It works for today's log only, and only while the tab is open.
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

## 8. Invoices (e-invoices)

<!-- owner review: e-invoices -->

Vietnamese e-invoices (hóa đơn điện tử) are read from their XML files: the seller, the buyer, the tax codes, the number, the date, the items, the VAT and the totals. The values are copied exactly as the file writes them. DocSearch does not read the numbers of an invoice from a PDF or a scan, so no OCR is used for invoices. The invoices can also be found by the normal search, by number, seller or tax code.

![Invoices tab](img/gui/guide-invoices-en.png)

### The Invoices tab

1. Select the **Invoices** tab in the top bar.
2. Set the filters: **Seller**, **Buyer**, **Tax code**, **Total from** and **Total to**, **Issued from** and **Issued to**, **Quick period**, **Currency** and **Only invoices with problems**. Click **More filters** to show them all, and **Fewer filters** to hide some. Click **Reset** to clear them.
3. Choose the order in **Sort by**: **Newest first** (the default), **Oldest first**, **Highest total first**, **Lowest total first** or **Seller name**.
4. Click an invoice to see its details: the fields, the **Lines**, the **VAT rates**, the **Totals**, the **Total in words**, the **Problems** and the **PDF**.
5. Under the list, one line for each currency gives the number of invoices, the subtotal, the VAT and the total of the invoices that match the filters.
6. The buttons **Open PDF**, **Open XML** and **Show in folder** open the linked PDF, the XML file or its folder.
7. Click **Export to Excel…** to save the matching invoices to an Excel file with three sheets: Invoices, Lines and Flags. Amounts and dates are numbers and dates in Excel, not text.

### The linked PDF

Many e-invoices also have a PDF copy. DocSearch links each XML file to its PDF:

- **Linked by file name**: the PDF is in the same folder and has the same name as the XML file. Only the ending may differ.
- **Linked by invoice number in the PDF**: no PDF has the same name, but exactly one PDF in the same folder shows the invoice serial, the number and the seller's tax code. The PDF must be indexed, like any other file.
- **No PDF found**: no PDF in the folder matches the invoice.
- **Several PDFs match; none linked**: more than one PDF matches, so DocSearch links none. Look at the folder. If one of the PDFs is the right copy, give it the same name as the XML file.

The link is updated when the XML file or the PDF changes.

### Problems: what each flag means

Each invoice is checked by eight rules. A failed rule is shown in the **Problems** list with a plain sentence, and the invoice is marked in the list. A problem does not prove that an invoice is false. It means that the figures on the invoice do not agree with each other or with the rules. DocSearch never corrects a figure.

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

The same invoices are available in the command line. `docsearch-cli invoices list` lists the invoices that match the filters, with the totals per currency. `docsearch-cli invoices show` shows one invoice, with its fields, items, rates, flags and PDF, by the ID that `list` prints. `docsearch-cli invoices export` writes the matching invoices to an Excel file.

- `docsearch-cli invoices list --period this-quarter --flagged` lists this quarter's invoices that have problems.
- `docsearch-cli invoices show 12` shows invoice 12.
- `docsearch-cli invoices export invoices.xlsx --min 1000000 --currency VND` saves the invoices of at least 1,000,000 VND to a file.

The filters are the same as in the tab. Add `--json` before `invoices` (for example `docsearch-cli --json invoices list`) to print the result as data for a script. The command ends with code 0 when invoices are found, with code 5 when none match the filters, and with code 2 when a filter is not valid.

### AI agents

An AI agent app that you allowed to use DocSearch can list invoices with the `get_invoices` tool, using the same filters as `invoices list`. An app that may only see file details gets the file name, the form, the serial, the number, the date, the currency and the problems. It does not get the names of the parties, the tax codes, the amounts or the lines. These are document text, and they are sent only to an app that you allowed to see document text (see section 13).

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
- The line **Reading scanned documents** at the bottom shows how many pages are read and the time left.
- While some files are not fully read, the window shows the note **Index incomplete**.
- Reading stops when you click **Pause**. It can also pause by itself when the computer runs on battery or is busy, if you turn that option on in **Settings**, under **Folders and schedule**.
- In **Settings**, the **Scans** section has three choices: index only (the fastest), index and keep a searchable copy, or read a scanned page only when you open it.

## 11. Tray and Ctrl+Alt+F

- When you close the window, DocSearch does not quit. It moves to the system tray (the area at the bottom right of the screen, near the clock) and keeps working.
- Click the DocSearch icon in the tray to open its menu:
  - **Open DocSearch**: shows the window again.
  - **Quit**: closes the window; reading continues.
  - **Quit and stop indexing**: quits and stops reading the documents.
- Press **Ctrl+Alt+F** to show the window with the cursor in the search box. If another program already uses this shortcut, DocSearch reports it once and keeps working.
- To use another shortcut, open **Settings**, click the **Quick search shortcut** box, press the new keys (Ctrl, Alt or Windows with a letter, a digit or F1–F12) and click **Save**. It works at once. **Clear shortcut** turns it off.
- You can search without the mouse: Enter runs the search and moves to the first result, ↑ and ↓ move through the results, Enter opens the file at that page, F3 and Shift+F3 go to the next and previous match, and Esc goes back to the search box, then clears it. Esc in an empty box hides the window.
- To free the computer, click **Pause** at the bottom of the window, or choose **Quit and stop indexing** from the tray menu.
- DocSearch can show a notification when an update finishes or when a file cannot be read. You can turn notifications off in **Settings**.
- To use dark colours, open **Settings**, choose **Dark** in the **Colour theme** list and click **Save**. The colours change at once. **Follow Windows** uses the light or dark choice of Windows.

## 12. Common problems

- *The file was moved or deleted.* This message appears when a file is no longer where the index says it is. Click **Update now** so DocSearch updates the index.
- *Password protected file.* DocSearch cannot read this file. Open it in the program it came from and enter the password there. It stays under **Needs attention** on the **Overview** tab.
- *No results.* Check the spelling and the accents. Open **Advanced ▾**, try **Any word** in the **Match** list, tick **Allow small spelling differences** if it is allowed, and check the file type, folder and date filters. If you see **Index incomplete**, some scanned files may not be read yet.
- *Word does not open the file for the preview.* Microsoft Word must be installed on the computer. Close any dialogs open in Word and try again. If it still fails, the pane shows only the text of the file.
- *Damaged, empty, wrong-extension or unsupported files.* These files are listed under **Needs attention** on the **Overview** tab with the reason, such as **File damaged**, **File is empty**, **File extension does not match its content** or **File type not supported**. After the file is fixed, click **Retry**.
- *File in use.* DocSearch tries again later on its own.
- *No files are found, or reading stops.* DocSearch writes what it does to a log file, one per day, named for example `docsearch-2026-12-10.log`. To open its folder, click **Open folder** in **Settings**, under **For IT staff**, or type `%LOCALAPPDATA%\DocSearch\logs` in the address bar of File Explorer. The log lists your folders, the folders skipped because they are hidden in Windows, any folder without documents, any errors, and how much memory and processor time DocSearch uses. Log files are kept for 90 days. They hold file and folder names, but never the text of your documents or your search words. Send it to the person who looks after your computer.
- *Support asks for the log.* Open **Overview**, click **View log** at the bottom of the page, then **Save for support**. Choose the **Period**, click **Save…**, and send the ZIP file you saved to the person who helps you. To see only the errors of today, type `docsearch-cli logs --level error` in the command line.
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

MCP (Model Context Protocol) is a standard that lets an AI agent app on your PC ask DocSearch to search. DocSearch then acts as a read-only tool server for that app. It talks only to the app that starts it, it has no network port, and it is off until you turn it on. The agent gets four read-only tools: `search_documents` (search or list files), `read_page` (one page of text, only with text access), `index_status` (counts only) and `get_invoices` (list the e-invoices; parties and amounts only with text access).

Read this warning before you turn it on. It is shown in the app too:

> DocSearch works offline and never sends your documents anywhere. An AI agent you connect is different: if it uses a cloud AI model (for example Claude, ChatGPT or Gemini), everything DocSearch gives it is sent over the internet to that AI provider. This includes file names, folders, pages and dates, and document text if you allow it. DocSearch cannot see, control or delete what the provider receives. Connect only agent apps you trust. Allow document text only for agents that run a local model or that your company has approved.

*What is sent, by access level.* Each agent app gets one of three levels:

- `none` (until you approve an app, and whenever access is off): the app's calls are refused and it gets nothing.
- `details` (the default once approved): file name, folder below the indexed folder, page number, modified date, whether the text came from the file or from OCR, and the OCR confidence. No text of your documents and no full path (no drive, no user folder).
- `text` (only if you allow it): everything in `details`, plus the highlighted snippets of search hits and whole pages of text. Allowing it shows a second warning first:

> Allow document text? This agent app will receive the text of your documents: search snippets and whole pages. If it uses a cloud AI model, that text is sent over the internet to the AI provider. DocSearch cannot hide sensitive parts, see or delete what the provider receives. Allow this only for an agent that runs a local model or that your company has approved for these documents.

*Turn it on.* In DocSearch, open Settings → **AI agents**, click **Turn on…**, read the warning and tick **I understand**. In a terminal, run `docsearch-cli mcp enable` and type `yes`. The installed program is `docsearch-cli`; a developer setup names it `docsearch`.

*Add DocSearch to your agent app.* Click **How to connect…** in the AI agents settings, or run `docsearch-cli mcp config`. It shows the setup for Claude Desktop, Claude Code and other MCP clients, with the full path of the program on your PC. Full steps, with the snippets, are in [integrations/agents/mcp/README.md](../integrations/agents/mcp/README.md).

*Approve the app.* Start the agent app once. It then appears in Settings → **AI agents** as *Waiting for approval*, and it cannot search until you approve it. A badge in the top bar shows how many apps are waiting. On the app's card, tick **Find and view file details** to approve it. Tick **Read document content** too only if it may read document text; the second warning comes first. **Decline** refuses the app. In a terminal: `docsearch-cli mcp approve "app name"`, or add `--allow-text`.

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
