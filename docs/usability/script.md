# Usability session script (M5-T12)

Facilitator script for the 30-minute session with three finance staff (P1, P2, P3). Everything
here uses **synthetic set A** (fictional companies, people and codes). Never use real documents,
real file names or real queries (D-008). Record results in
[findings-template.md](findings-template.md); see [README.md](README.md) for the whole run.

## 1. Setup (before the session)

Run in the repository root, in PowerShell. The data folder is kept outside the real index.

```powershell
.venv\Scripts\python -m docsearch_testkit a --out tests\.generated\usability\seed-1-n60 --count 60 --seed 1
py -3 scripts\usability_targets.py --seed 1
$env:DOCSEARCH_DATA_DIR = "$env:LOCALAPPDATA\DocSearchSession"
.venv\Scripts\docsearch index tests\.generated\usability\seed-1-n60
.venv\Scripts\docsearch-gui
```

- The first command makes the same 60 synthetic files every time (seed 1). The second prints the
  five targets (section 3). If the folder already exists it is reused, not regenerated.
- The `index` command runs once; wait until `.venv\Scripts\docsearch status` shows no files left.
- Check on the screen that the search box, the filters, the result list, the preview and the
  status bar are visible, and that the toolbar has the export button ("Export to Excel").
- Put the task cards (section 4) and the timer on the table. Start the timer when the task is read.

The five targets for seed 1 are listed in section 3.

## 2. Opening (read aloud, both languages)

> Chúng tôi đang thử phần mềm tìm kiếm tài liệu. Đây là tài liệu mẫu, không phải tài liệu thật.
> Bạn sẽ làm 5 việc, mỗi việc tối đa 3 phút. Không ai giúp bạn trong lúc làm.
>
> We are testing a document search program. These are sample documents, not real ones.
> You will do 5 tasks, up to 3 minutes each. Nobody will help you while you work.

Facilitator may say, during tasks, **only**: "Please think aloud." ("Xin hãy nói to suy nghĩ của bạn.")
Do not explain the screen, do not confirm a hit, do not point at a control.

## 3. Facilitator targets (from the script, for the seed)

The facilitator uses these only to judge success. Do not show them to the participant.
Run `py -3 scripts\usability_targets.py --seed 1` to print them again. Expected output for seed 1
(checked when this script was written):

```
1 find an invoice by its number | query: 0008941 | file: 2021/Hop dong/HD_mua_ban_016.pdf | page 1
2 find a contract by company name | query: Công ty Cổ phần Ánh Dương Demo | file: 2021/Bao cao/HD_thue_nha_050.pdf | page 1 | also in 6 other file(s)
3 find a document by an amount | query: 20541000 | file: 2021/Hóa đơn/Hóa đơn 01.pdf | page 1
4 find a document by a date | query: 01/04/2023 | file: 2022/Bao cao/a/b/c/d/e/f/HD_mua_ban_006.pdf | page 1
5 open the page that contains the hit | query: 0001313 | file: 2022/Hop dong/HD_mua_ban_036.pdf | page 2
```

## 4. Tasks: task card, success criterion, facilitator notes

Time limit: 3 minutes per task. Stop the timer at success, at give-up ("I cannot find it"), or at 3:00.

**Task 1 – Find an invoice by its number** (Tìm hóa đơn theo số)
- Card (VI): "Tìm hóa đơn có số {query}. Khi thấy, cho tôi biết."
- Card (EN): "Find the invoice with number {query}. Tell me when you have found it."
- Success: the result list shows the target file with page 1 for that number.

**Task 2 – Find a contract by company name** (Tìm hợp đồng theo tên công ty)
- Card (VI): "Tìm một hợp đồng của công ty {query}."
- Card (EN): "Find a contract of the company {query}."
- Success: a result is a contract whose "Bên B" is that company. The script says how many other
  files carry the same name ("also in N other file(s)"); any of them is a correct hit.
  Opening the file is not required.

**Task 3 – Find a document by an amount** (Tìm tài liệu theo số tiền)
- Card (VI): "Tìm tài liệu có số tiền {query}."
- Card (EN): "Find the document that shows the amount {query}."
- Success: the target file is in the result list.

**Task 4 – Find a document by a date** (Tìm tài liệu theo ngày)
- Card (VI): "Tìm tài liệu có ngày lập {query}."
- Card (EN): "Find the document dated {query}."
- Success: the target file is in the result list.

**Task 5 – Open the page that contains the hit** (Mở đúng trang có kết quả)
- Card (VI): "Tìm số hóa đơn {query} rồi mở trang chứa kết quả đó."
- Card (EN): "Search for invoice number {query} and open the page that contains the hit."
- Success: the target file is open on the target page (double-click the hit, or open it from the
  context menu; the viewer shows the page number).

## 5. After each task

- Write in the findings template: completed unaided (Y/N), seconds, problems seen.
- If the participant gives up, record N and the time at 3:00.
- Do not repeat a task. Move on after the timer stops.
- Note problems as words the participant used, not as document content.

## 6. Closing (read aloud)

> Thank you. Is there anything that was confusing or that you expected to be different?

Write the answer as the participant's words in the findings template. Do not name the participant
in any file; P1, P2 or P3 only.
