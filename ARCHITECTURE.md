# Architecture

![Architecture and data flow](docs/architecture.png)

## What comes from the legacy system, and what is new

| Part | Legacy or new | Files | Access |
| --- | --- | --- | --- |
| SAP (SQL Server in Docker), screens MM03, CS03, ME13, SE16, EXPORT | Legacy | – | **Never connected to.** Only its exported files are read |
| SAP downloads | Legacy | `SAP_EXPORT_COSTED_BOM.csv` (current BOM cost, costing date in the header), `SAP_EXPORT_PRICE_CONDITIONS.csv` (supplier prices), `SE16_LFA1.txt` (suppliers), `SE16_TCURR.txt` (exchange rates). `SAP_EXPORT_BOM.csv`, `SE16_MARA.txt` are not needed | Read only |
| Company Excel files | Legacy | `price_lists/PriceList_<item>_*.xlsx` (one per item: every supplier's price history with remarks), `Old Product Bom/OldBOM_FY2025_<product>_*.xlsx` (last year's costing) | Read only |
| Everything in `src/`, `prompts/`, the page, the logs | New | this repository | – |

## From the files to one answer (step by step)

| # | Step | File |
| --- | --- | --- |
| 1 | Read the settings: environment / `.env`, then `settings.json` | `src/config.py` |
| 2 | Check each file (type, size, real .xlsx, damaged), never evaluate formulas | `src/safe_files.py` |
| 3 | Clean the SAP downloads (numbers, zeros, page headers) | `src/load_sap.py`, `src/load_prices.py`, `src/verify_cost.py` (`load_fx`) |
| 4 | Clean the price lists, any layout; keep file, sheet and row of each line; match supplier names to SAP | `src/load_pricelists.py` |
| 5 | Clean the old BOM sheets | `src/load_oldbom.py` |
| 6 | Compare new and old BOM; change and share per item; flags; SAP/Excel conflicts; unsure remarks | `src/compare_bom.py` |
| 7 | Effect of each supplier (exact split of each item's change) | `src/costing.py` |
| 8 | Build the facts and the AI input with row ids R1, R2, ... | `src/explain.py` `build_payload` |
| 9 | Call the AI (timeout, retries), check the answer, fall back if needed, log | `src/explain.py` `explain_product` |
| 10 | Show the answer with sources | `src/app.py`, `src/web/app.js` |

## Where the AI is called and how its answer is checked

- Only `explain.call_llm` calls the AI, from the Python process (never from the browser), with the prompt in
  `prompts/explain_v2.txt`.
- It receives the 5 items with the largest change: the item's change and share, the supplier effects, and for each
  2026 row an id (`R1`…), supplier, date, price, the original remark, its flag, its warnings and its source.
  Nothing else (no other products, no supplier contact data).
- All numbers, the item list, the sources, the flags and "No reason recorded" are produced by code and shown
  whatever the AI says. The AI only writes the theme summary.
- Code checks: every cited id exists (`check_citations`) and no number appears that is not in the data sent
  (`check_numbers`). If a check fails, the AI text is not shown and the reason is displayed. The evaluation also
  checks that only rows flagged `ok` are cited. If the AI is slow or down, the user gets the comparison and the raw reasons.
- Every call is logged to `logs/run_log.jsonl`: time, model, prompt version, input, output, tokens, seconds,
  status. The key is never logged.

## Two layouts

![Layouts](docs/layouts.png)

| | From source (developers) | Installed (users) |
| --- | --- | --- |
| Start | `python src/launcher.py` | Start menu / desktop shortcut → `PriceChangeExplainer.exe` |
| Python and libraries | own virtual environment | inside the install folder (PyInstaller) |
| Settings | `.env` / environment variables | first-run pop-up → `%APPDATA%\PriceChangeExplainer\settings.json` |
| Logs, saved CSVs | `logs/`, `data/` in the repository | `%APPDATA%\PriceChangeExplainer\logs`, `\data` |
| Data | folders in `.env`, or `sample_data/` | folders chosen in the pop-up, or the bundled sample |
| Address | `http://127.0.0.1:8765/` (or a free port) | same |

## Endpoints of the local page

All are served on `127.0.0.1` only. Every request must come from this computer with a `Host` of
`127.0.0.1`/`localhost` (blocks DNS rebinding); every POST must carry the page's random CSRF token.

| Endpoint | Purpose |
| --- | --- |
| `GET /`, `/static/app.js`, `/static/style.css` | The page |
| `GET /api/state` | Settings status; the key only masked (last 4 characters) |
| `POST /api/test-key` | One tiny request to the AI service with the key being entered |
| `POST /api/check-folder`, `POST /api/pick-folder` | Check a folder and say what was found; open the Windows folder picker |
| `POST /api/setup` | Save settings (only known names; only after the key test passed) |
| `GET /api/products` | Products in both the SAP BOM and the old BOM |
| `POST /api/explain` | The answer for one product |
| `GET /api/export/<product>.csv` | The comparison as CSV (formula-safe) |

## Protection points

- **Key:** in `.env` (developers) or `settings.json` in the user's own folder; read by `config.py`; used only in
  `explain.call_llm`; never sent to the browser, never logged, never in the repository or the installer.
- **Supplier text cannot steer the AI:** the prompt marks reason text as untrusted data; the answer checks reject
  invented rows or numbers; the evaluation injects an order into the data and checks it is not followed
  (0 of 11 products, both models).
- **Supplier text cannot run in the page:** inserted with `textContent` only; Content-Security-Policy allows
  only the page's own scripts; CSV export neutralises cells starting with `= + - @`.
- **Files:** type and size limits, renamed or damaged files skipped, macros and external links not loaded,
  formulas not evaluated.
- **Access:** local only, CSRF token, 64 KB request limit, security headers.
