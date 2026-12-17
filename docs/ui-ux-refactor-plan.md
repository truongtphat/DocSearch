# DocSearch UI/UX Refactor Plan (Office-First Edition)

A detailed, actionable UI/UX specification for refactoring **DocSearch** into a calm, fast, zero-jargon Windows desktop app designed for **finance, admin, and operations staff** working with Vietnamese and English office documents (PDF, scanned OCR PDFs, Word, Excel).

## 1. Design Principles & Saved Visual Style (`@docsearch_light_ui`)

This plan adopts the **DocSearch Light UI** (`@docsearch_light_ui`) visual system—derived from the refactored Search screen mockup—to keep light-mode office workflows crisp, calm, and legible for Vietnamese and English users.

1. **Zero Technical Jargon:** Speak in everyday office terms (*Folders*, *Reading scanned PDFs*, *Read again*) instead of developer terms (*Index*, *OCR queue*, *Daemon*, *MCP server*).
2. **Trust Through Transparency:** When DocSearch normalizes Vietnamese diacritics (`hop dong` → `hợp đồng`), amounts (`1500000` → `1.500.000`), or dates (`15/03/2024` → `2024-03-15`), visibly explain why a document matched.
3. **Keyboard-First, Mouse-Friendly:** Power users live on `Ctrl+Alt+F`, `↑/↓`, `Enter`, and `Esc`; casual users always have clear, labeled buttons.
4. **Safe by Default:** Keep AI agent (MCP) access off by default and strictly separate *file metadata* from *page text reading*.
5. **Crisp Bilingual Typography:** Never clip Vietnamese stacked diacritics (`ệ`, `ổ`, `ữ`, `ậ`, `ặ`) inside buttons, badges, or compact rows.

## 2. Color System & Design Tokens

Use a single shared token file (`theme.qss` / `tokens.py` for PySide6, or CSS variables if using a webview) so Light and Dark modes stay perfectly consistent.

### 2.1 Light Mode (`@docsearch_light_ui` Default — Bright Office Environments)

| Token | Hex | Usage |
| ----- | ----- | ----- |
| `bg-canvas` | `#F4F7FA` | Soft Canvas Gray — main window background (reduces eye strain vs. pure `#FFFFFF`) |
| `bg-surface` | `#FFFFFF` | Pure Card White — cards, result rows, search input, preview toolbar |
| `bg-surface-hover` | `#EEF2F6` | Hover state on result items and secondary buttons |
| `bg-surface-selected` | `#E8F0FE` | Selected result card background (paired with `#1A73E8` left border) |
| `border-subtle` | `#E2E8F0` | Dividers, card borders, input resting border |
| `border-strong` | `#CBD5E1` | Focused neutral controls, split-pane handle |
| `text-primary` | `#0F172A` | Titles, file names, main body text |
| `text-secondary` | `#475569` | Folder paths, snippets, timestamps |
| `text-muted` | `#64748B` | Keycap hints (`Ctrl+Alt+F`), empty-state helper text |
| `accent-primary` | `#1A73E8` | Cobalt Action Blue — primary buttons (*Open at Page*, *Add Folder*), active tab indicator, focus ring |
| `accent-primary-hover` | `#1557B0` | Primary button hover |
| `accent-primary-pressed` | `#174EA6` | Primary button pressed |
| `highlight-exact` | `#FFF3A1` | Highlight Amber — exact literal text match highlight in PDF/Word preview (border: `#EAB308`) |
| `highlight-normalized` | `#BFDBFE` | Diacritic / date / amount normalized match highlight (border: `#1A73E8`) |
| `status-success` | `#15803D` | Ready/offline dot (`#16A34A` dot), *Approved* badge background `#DCFCE7` |
| `status-warning` | `#B45309` | *OCR*, *Waiting Approval*, *Cloud AI text* warning (bg `#FEF3C7`, border `#FDE68A`) |
| `status-danger` | `#B91C1C` | *Revoke / Disconnect*, *Could Not Read* errors (bg `#FEE2E2`, border `#FECACA`) |

### 2.2 Dark Mode (Low-Glare Extended Review)

| Token | Hex | Usage |
| ----- | ----- | ----- |
| `bg-canvas` | `#13161A` | Main window background |
| `bg-surface` | `#1B1F24` | Cards, result rows, search bar, preview pane chrome |
| `bg-surface-hover` | `#232830` | Hover state |
| `bg-surface-selected` | `#1E293B` | Selected result card (left accent bar `#3B82F6`) |
| `border-subtle` | `#2D333B` | Dividers, card borders |
| `text-primary` | `#F1F5F9` | Titles, file names |
| `text-secondary` | `#94A3B8` | Folder paths, metadata |
| `text-muted` | `#64748B` | Keycap hints |
| `accent-primary` | `#3B82F6` | Primary actions, active indicators |
| `accent-primary-hover` | `#60A5FA` | Primary hover |
| `highlight-exact` | `rgba(255, 243, 161, 0.35)` | Exact match overlay |
| `highlight-normalized` | `rgba(96, 165, 250, 0.30)` | Normalized match overlay |
| `status-success` | `#4ADE80` | Ready indicator & badges (bg `rgba(34, 197, 94, 0.15)`) |
| `status-warning` | `#FBBF24` | OCR & privacy warning (bg `rgba(245, 158, 11, 0.15)`) |
| `status-danger` | `#F87171` | Revoke & error states (bg `rgba(239, 68, 68, 0.15)`) |

## 3. Typography & Spacing

* **Headings & Navigation:** `"Be Vietnam Pro", "Segoe UI Variable", "Segoe UI", sans-serif`
* **Body, Results & Controls:** `"Inter", "Be Vietnam Pro", "Segoe UI", sans-serif`
* **Monospace (IT section / keycaps):** `"Cascadia Mono", "Consolas", monospace`
* **Vietnamese Diacritic Rule:** Always use `line-height >= 1.4` on result rows, badges, and buttons. Never use tight `overflow: hidden` heights under `24px` for pill tags.

| Role | Size | Weight | Line Height |
| ----- | ----- | ----- | ----- |
| Screen Title / Header | `18px` | SemiBold (`600`) | `1.3` |
| Search Input | `15px` | Regular (`400`) | `1.4` |
| Result File Name | `14px` | SemiBold (`600`) | `1.4` |
| Body / Snippet / Button | `13px–14px` | Regular / Medium (`500`) | `1.45` |
| Metadata / Folder Path | `12px` | Regular (`400`) | `1.4` |
| Badges / Keycaps (`p. 25`, `OCR`) | `11px` | Medium (`500`) | `1.35` |

* **Spacing Grid:** `4px` base unit (`4 / 8 / 12 / 16 / 20 / 24px`).
* **Border Radius:** Cards `8px`, Buttons & Inputs `6px`, Pills & Badges `999px` (or `4px` for page chips and keycaps).

## 4. UX Component & Button Specifications

### 4.1 Button Hierarchy

| Variant | Appearance | Size & Padding | States & Behavior | Where to Use |
| ----- | ----- | ----- | ----- | ----- |
| **Primary** | Solid `accent-primary` (`#1A73E8`), white text | Height `34px`, padding `0 14px`, radius `6px` | Hover `#1557B0`; focus shows `2px` blue halo; disabled at `45%` opacity | **Open at Page (Enter)**, **Add Folder**, **Get Started** |
| **Secondary** | `bg-surface` (`#FFFFFF`), `1px solid border-subtle`, `text-primary` | Height `32px–34px`, padding `0 12px`, radius `6px` | Hover `bg-surface-hover`, border `border-strong` | **Open Folder**, **Copy Page Text**, **Read Again** |
| **Ghost / Toolbar** | Transparent bg, `text-secondary`, icon + optional label | Height `28px–32px`, padding `0 8px` | Hover `bg-surface-hover` + `text-primary` | `↑ / ↓` match jump, **Pause**, **`?` Help**, `VI | EN` |
| **Danger** | Soft red bg `#FEE2E2` (or outline `#FCA5A5`), text `#B91C1C` | Height `30px–32px`, padding `0 12px` | Hover solid `#DC2626`, white text; asks confirmation for destructive actions | **Revoke Access / Disconnect**, **Remove Folder** |
| **Chip / Filter Pill** | Pill (`999px`), height `28px`, padding `0 10px` | Unselected: `bg-surface` + border; Selected: `#E8F0FE` bg + `#1A73E8` text & border | Instant single-click toggle | `All`, `PDF`, `Word`, `Excel`, `Scanned (OCR)` |
| **Page Jump Chip** | Compact rounded box (`4px`), height `22px`, padding `0 6px`, tabular numerals | Default: `#EEF2F6`; Active: `#1A73E8` white text | Clicking jumps the right preview pane immediately to that page | `Trang 2 • 2 khớp` / `p. 25` inside result cards |

### 4.2 Interactive States & Feedback

* **Focus Rings:** Every button, input, and result card must show a crisp keyboard focus ring (`2px solid #1A73E8`, offset `1px`) for Tab navigation.
* **Keycap Hints:** Render shortcuts inside subtle bordered chips (`bg-surface-hover`, `border-subtle`, `11px`)—e.g. `Ctrl+Alt+F`, `Enter`, `Esc`.
* **Tooltips:** Every icon-only button (`↑`, `↓`, `?`, folder icon) must have a plain-language tooltip with its shortcut (e.g., *"Previous match (Shift+Enter)"*).
* **Non-Blocking Toasts:** Brief bottom-right confirmation (auto-dismiss in `2.5s`) for actions like *"Page text copied"* or *"Folder added — reading in background"*.

## 5. Information Architecture (3 Tabs Only)

Keep the top header bar compact (`48px` height):

* **Left:** App logo + **Search** · **Overview** · **Settings** tabs
* **Right:** **Offline** status pill · **`VI | EN`** segmented language toggle · **`?`** Help button (opens illustrated Vietnamese/English user guide)

### 5.1 Screen 1: Search (3-Pane Workspace & `Ctrl+Alt+F` Demo)

```
+---------------------------------------------------------------------------------------------------+
| [DocSearch]   [Search / Tìm kiếm]   Overview   Settings                 [● Offline] [VI|EN]  [?]  |
+---------------------------------------------------------------------------------------------------+
| [ 🔍 hop dong 1500000                                            Ctrl+Alt+F ]  [ Clear ]          |
| Filters: (• All)  ( PDF )  ( Word )  ( Excel )  ( Scanned / OCR )                                 |
| ✓ Đang tìm: 'hợp đồng' • 'hop dong' | Số tiền: '1.500.000' • '1500000'                            |
+----------------------+---------------------------------+------------------------------------------+
| Folders & Filters    | 14 files found                  |  HD_NCC_AnPhat_2024.pdf · Page 2 / 24    |
|                      |                                 |  [Open at Page] [Open Folder] [Copy] [↑↓]|
| [x] Hợp đồng\2024    | > [PDF·OCR] HD_NCC_AnPhat.pdf   |------------------------------------------|
| [x] Hóa đơn          |   Tìm thấy 3 trang · 5 kết quả  |                                          |
| [x] Báo cáo          |   [Trang 2 • 2 khớp] [Trang 14] |       ...rendered document page preview  |
|                      |   "...giá trị [hợp đồng] là     |       with exact matches in AMBER        |
|                      |   [1.500.000] VND..."           |       (#FFF3A1) and normalized matches   |
|                      |                                 |       in BLUE (#BFDBFE)...               |
|                      |   [DOCX] HopDong_ThueNha.docx   |                                          |
|                      |   Pháp lý · 1 match [Trang 4]   |                                          |
+----------------------+---------------------------------+------------------------------------------+
| ● 12,480 tệp đã sẵn sàng · Hoàn toàn ngoại tuyến                  [Pause] ⟳ 3 new files queued   |
+---------------------------------------------------------------------------------------------------+
```

**UX Details:**

* **3-Pane Flow:** Collapsible left **Folders & Filters** checklist (`~18%`) + grouped **Results** column (`~34%`) + live **Preview** pane (`~48%`). Drag handles resize panes and persist last widths.
* **`Ctrl+Alt+F` Behavior:** Restores window immediately, focuses the search box, selects existing query text so the user can type a fresh query in one keystroke.
* **Empty State:** Before typing, show recent searches (max 5) and 3 clickable example tips (*Try: `hop dong` · `1500000` · `15/03/2024`*).

### 5.2 Screen 2: Overview (Folders & Calm Telemetry Demo)

Centered container (`max-width: 960px`) with summary cards on top followed by three clean sections:

1. **Summary Metric Cards:** Total Indexed Files (`12,480`), Scanned/OCR Pages, and System Status (*"Đã sẵn sàng / Ready"*).
2. **Watched Folders Card:** Header with primary **`+ Add Folder`** button. List showing Folder Path, File Count, Last Checked, and row actions (**Read Again**, **Open**, **Remove**).
3. **Reading Scanned PDFs Card:** Calm progress bar showing OCR progress separately from text-native files, with a **Pause / Resume** ghost button.
4. **Needs Attention Card:** Plain-language list of unreadable files (e.g., *Password-protected PDF*, *Corrupted file*, *Low-res scan*) with a one-click **Open Folder** button.

### 5.3 Screen 3: Settings & AI Agents (MCP Demo)

* **General Section:** Language (`Tiếng Việt` / `English`), Theme (`System` / `Light` / `Dark`), Global Shortcut (`Ctrl+Alt+F` rebindable).
* **AI Agents (Connected Apps) Section:**
  * Top banner:
    * Off: **100% Offline** (green shield — *"No AI apps can access your files."*)
    * On: **Local AI Access Active** (amber shield — *"Only approved apps below can read files."*)
  * Per-app permission cards (e.g., *Claude Desktop*, *Claude Code*):
    * Status pill: `Waiting Approval` (amber) · `File Names Only` (blue) · `Page Text Allowed` (amber)
    * Toggle 1: **Can search file names and page numbers**
    * Toggle 2: **Can read text inside pages** *(triggers concise 1-sentence privacy confirmation explaining that cloud AI providers receive read text)*
    * Prominent danger button: **Revoke Access / Thu hồi quyền**
  * Compact **Recent Activity** table (Time · App · Action · Allowed/Blocked — no queries or document text logged).
* **For IT Staff (Collapsed Accordion):** Contains `docsearch-cli` examples (`docsearch search`, `docsearch-cli mcp approve`, `mcp clients`) so office staff never see terminal commands by default.

### 5.4 First-Run Wizard (3 Quick Steps)

1. **Step 1 — Welcome & Language:** Large side-by-side cards for **Tiếng Việt** and **English**.
2. **Step 2 — Choose Folders:** Checkboxes for *Documents*, *Desktop*, and a **Choose another folder…** secondary button.
3. **Step 3 — Start Searching:** Immediately opens the **Search** tab with a dismissible top info strip: *"Reading your files in the background — you can start searching right now."*

## 6. Bilingual UI Copy Reference (`VI` / `EN`)

| UI Element | English (`EN`) | Tiếng Việt (`VI`) |
| ----- | ----- | ----- |
| Tab 1 | Search | Tìm kiếm |
| Tab 2 | Overview | Tổng quan |
| Tab 3 | Settings | Cài đặt |
| Search Placeholder | Search invoices, contracts, tax codes... | Tìm hóa đơn, hợp đồng, mã số thuế... |
| Match Confirmation | Matching: 'hợp đồng' • 'hop dong' | Đang tìm: 'hợp đồng' • 'hop dong' |
| Primary Preview Action | Open at Page (Enter) | Mở tại trang này (Enter) |
| Secondary Preview Action | Open Folder | Mở thư mục |
| Copy Action | Copy Page Text | Sao chép chữ |
| Add Folder Button | Add Folder | Thêm thư mục |
| Re-index Action | Read Again / Scan Now | Quét lại / Đọc lại |
| Status (Idle) | Ready · Working offline | Đã sẵn sàng · Hoàn toàn ngoại tuyến |
| Status (Active) | Reading new files… | Đang đọc tệp mới… |
| OCR Badge | Scanned (OCR) | Bản quét (OCR) |
| AI Section Title | Connected AI Apps | Ứng dụng AI được kết nối |
| Revoke Action | Revoke Access | Thu hồi quyền |
| IT Section | For IT Staff | Dành cho bộ phận IT |

## 7. Phased Implementation Checklist

### Phase 1 — Theme & Navigation Foundation

* [ ] Create centralized Light/Dark token file using `@docsearch_light_ui` palette (`#F4F7FA`, `#FFFFFF`, `#1A73E8`, `#FFF3A1`) and load `Be Vietnam Pro` + `Inter`.
* [ ] Simplify top header to **Search / Overview / Settings** + **Offline** pill + **`VI | EN`** + **`?`**.
* [ ] Replace technical labels across strings with the bilingual copy table above.

### Phase 2 — Search 3-Pane View & Match Transparency

* [ ] Implement resizable 3-pane workspace (**Folders & Filters** / **Grouped Results** / **Live Preview**) with clickable page badges.
* [ ] Add query-expansion hint strip (`Đang tìm: 'hợp đồng' • 'hop dong' | Số tiền: '1.500.000' • '1500000'`).
* [ ] Apply dual-tone highlighting in preview (`#FFF3A1` exact, `#BFDBFE` normalized) + `OCR` badge.
* [ ] Add preview toolbar (**Open at Page**, **Open Folder**, **Copy Page Text**, `↑ / ↓` match jump).
* [ ] Verify `Ctrl+Alt+F` focus + auto-select query + `Enter` / `Esc` keyboard loop.

### Phase 3 — Calm Status & Overview Hub

* [ ] Add persistent slim micro-status footer across all tabs.
* [ ] Build Summary Metric Cards, **Watched Folders**, **Reading Scanned PDFs**, and **Needs Attention** cards.

### Phase 4 — Onboarding & AI Agents Safety UX

* [ ] Build non-blocking 3-step First-Run Wizard.
* [ ] Refactor **Settings → AI Agents** with shield banner, per-app permission cards, privacy confirmation modal, and collapsed **For IT Staff** accordion.

### Phase 5 — QA & Packaging

* [ ] Test with 2–3 office users on synthetic Vietnamese/English PDFs, scans, Word, and Excel files.
* [ ] Verify Windows DPI scaling at `100%`, `125%`, and `150%`.
* [ ] Test `DocSearch-Setup.exe` in a clean Windows 10/11 VM and update screenshots in `docs/user-guide.vi.md` and `docs/user-guide.md`.