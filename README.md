# Price Change Explainer (Scenario 1)

**Author:** `Nurin Qistina binti Zairil Anuar` · Capstone 1 · Licence: [MIT](LICENSE)

Answers one question for the procurement team of Randicor Epic Sdn Bhd in seconds instead of an hour:
**"Why did this product cost more this year?"** It compares the new costed BOM from SAP with last year's
BOM sheet, shows which items went up or down and how much each one contributes, and quotes the reason each
supplier gave in 2026, with the file, sheet and row it came from.

> **Demo video (3 min):** `

https://github.com/user-attachments/assets/6f7bdab0-441d-403b-b649-1f29f758b8e5

`

![The answer for one product](docs/screenshot_answer.png)

## Which scenario fits you?

| Your company | Use |
| --- | --- |
| Suppliers keep emailing prices; the item manager keeps the Excel price lists. **Nothing changes.** | **This repository** (Scenario 1): the AI only finds and explains what is already written down |
| Ready to let suppliers enter prices and reasons themselves on a web page | **[price-change-explainer-extended](https://github.com/nurinqistino99/price-change-explainer-extended)** (Scenario 2) |

## The problem

Distributors and customers ask why a product's price went up. Today procurement has to download the new BOM
from SAP, compare it line by line with last year's `Old Product Bom` sheet, find the items that changed, then
open each item's Excel price list and read the 2026 supplier remarks. For a product with 15 to 20 items this
takes more than an hour (see [time saved](#time-saved)). **Fast** means: one product chosen, one complete answer
with sources on the screen in under a minute, ready to check and send.

**Rules respected:** the tool never connects to the SAP database. It only reads the files the SAP EXPORT
screen writes and the company's Excel files, and never changes them.

## For users: install and use

1. **Download** `PriceChangeExplainer-Setup-<version>.exe` from the
   [Releases page](https://github.com/nurinqistino99/price-change-explainer/releases/latest).
2. **Run it.** Windows may say "Windows protected your PC" because the installer is not code-signed:
   click **More info**, then **Run anyway**. Click Next until Finish. No Python, Docker or anything else is needed.
3. **Open** "Price Change Explainer" from the Start menu or the desktop. A small black window opens (closing it
   stops the program) and your browser opens the page.
4. **First time only** ([screenshot](docs/screenshot_setup.png)): paste your AI service key and press **Test key**;
   choose the folder with the SAP export files and the folder with the company's Excel files
   (or tick **Use sample data**); press **Save and start**.
5. **Use it:** choose a product, press **Explain the change**. Click any `[R7]` in the summary to jump to the
   supplier's own words and the file, sheet and row they came from.

**Try it first with the sample:** tick *Use sample data* and ask about **200001 RICE COOKER 1.8L**: the cost rose
from 58.0214 to 61.6005 MYR, the AIR FRYER BASKET is the largest contributor (+1.2567 MYR, 35.1 %), the COPPER
HEATING COIL went down by 0.6018 MYR with "No reason recorded", and one price is flagged because SAP (2.46 USD)
and the Excel price list (2.64 USD) disagree.

**Your key, your cost.** The key is yours and the AI service charges your account: about **USD 0.0005 per question**
with gpt-6-luna (see [cost estimate](submission/cost_estimate.md)). Without a key, or with the AI switched off, you
still get the full comparison and every supplier remark.

**Where your data lives:** settings (with the key) in `%APPDATA%\PriceChangeExplainer\settings.json`, and the
run log and saved comparisons in the same folder. The page only ever shows the last four characters of the key.
The legacy files are only read, never changed. **Uninstall:** Windows Settings → Apps → Price Change Explainer;
you will be asked "Also remove my data?" (default No).

**Troubleshooting**

| Problem | What to do |
| --- | --- |
| The page does not open | Look at the black window: it shows the address (for example `http://127.0.0.1:8765/`). Paste it into your browser |
| "Key rejected" | Copy the whole key again, check the account has credit, then Settings → Test key |
| Port in use | Nothing to do: the program picks another free port and shows it in the black window |
| "Folder not accepted" | The export folder must hold `SAP_EXPORT_COSTED_BOM.csv`, `SAP_EXPORT_PRICE_CONDITIONS.csv`, `SE16_LFA1.txt`, `SE16_TCURR.txt`; the company folder must hold `price_lists` and `Old Product Bom` |
| "AI summary not available" | The AI service is slow or down. The comparison and raw reasons are still complete; try again later |

Developers: see [DEVELOPING.md](DEVELOPING.md). Architecture: see [ARCHITECTURE.md](ARCHITECTURE.md).

## What it does

![Architecture and data flow](docs/architecture.png)

1. **Cleans the distorted files** without hand editing: SAP number format (`0,70012`, `3,45-`), page headers and
   leading zeros; price lists in several layouts (different sheet names, header rows, column names in English
   and Malay, merged supplier cells, prices written as `CNY 3.74`, dates as text, yellow rows meaning "no reply
   yet"); old BOM sheets with category titles, sub-totals and one line per supplier.
2. **Links each product to its items, suppliers, prices and remarks**; supplier names such as `Ho Chi` are matched
   to SAP's `HO CHI MINH HARDWARE JSC`; a supplier SAP does not know is **flagged, never dropped**.
3. **Compares** the SAP costed BOM with last year's BOM: change per item, share of the product's change, items up
   and down, quantity changes, and the **effect of each supplier** (the item cost is the average of its suppliers'
   prices, so each supplier's share is exact and adds up to the item's change).
4. **Explains** with AI: the AI gets the 5 items with the largest change, each supplier remark with a row id, its
   flag and the supplier effects, and writes a short summary by theme with `[R..]` citations
   (prompt `prompts/explain_v2.txt`). Code checks every citation and every number and rejects a bad answer;
   if the AI is slow or down, the comparison and the raw remarks are still shown.
5. **Flags what should not be trusted:** blank or vague remarks ("No reason recorded"), rows not yet answered
   (yellow), unsure remarks ending in `?`, a price that differs between SAP and Excel (7 rows in 2026), suppliers
   unknown to SAP, and formulas in cells.

**Built:** everything above, the local page with the first-run pop-up, the command-line tools
(`src/explain.py`, `src/evaluate.py`, `src/check_cases.py`, `src/cost_report.py`, `src/try_bad_files.py`),
42 automated tests, the sample data script, the installer scripts and the release workflow.
**Only designed, not built:** code signing of the installer; showing the 2027 quotes as a forecast; a check that a
remark's direction matches the price movement; everything in the improvement plan below.

## Assumptions

- "Cost" means **material cost** (the SAP costed BOM and the `TOTAL MATERIAL COST` / Summary `Total` of the old
  sheet), not the product cost with overheads.
- SAP's unit cost is the plain average of all valid suppliers' prices on the costing date (01.12.2026 in the file
  header), converted with the exchange rate valid on that date. This reproduces SAP for 46 of 48 items; the other
  2 are exactly the SAP/Excel conflicts the tool flags.
- The 2026 rows of the price lists are "this year's reasons"; the 2027 rows are quotes for next year.
- A remark that is blank, `-`, "No change", "TBC", "price up", "competitive pricing" and similar does not say
  why, so it is shown as **No reason recorded** (list in `src/compare_bom.py`, `VAGUE`).
- Excel keeps prices to 4 decimals and SAP shows 2; a difference within that rounding is not a conflict.
- A yellow-filled row means the supplier has not replied yet.

## Risks and when not to trust the answer

- **The tool can only find reasons someone wrote down.** 181 of 704 price-list rows have a blank remark.
- The AI summary is checked for invented rows and numbers, **not for meaning**: it may group "labour cost ?"
  (supplier unsure) under labour. Read the quoted remark before you forward it.
- A remark is reported as the supplier wrote it. "Stainless steel nickel price higher" on an aluminium part is
  shown, not judged.
- If SAP and the Excel price list disagree (flagged), the SAP cost is right for SAP, but the remark belongs to the
  Excel price. Ask the item manager which is correct.
- Supplier names matched loosely (for example a short name in an old sheet) could in rare cases match the wrong
  supplier; unmatched names are flagged.
- New file layouts that do not contain a date, supplier, currency, price and reason column are skipped with a
  warning shown on the page.
- Some vague remarks are still accepted as reasons, for example "supplier said cost up". Read the quote.
- The evaluation covers 11 unseen products and one injection sentence; a larger test set is future work.

## Time saved

Assumptions: one product with 15 items, 15 changed since last year, about 3 suppliers each and 3 price rows per
supplier in 2026; the person knows SAP and Excel well.

| Step | Before (minutes) | After (minutes) |
| --- | ---: | ---: |
| Download the new costed BOM from SAP and tidy it in Excel | 5 | 0.5 (EXPORT screen; files already in the folder) |
| Open last year's Old Product BOM and line the items up | 5 | 0 |
| Compare item by item, work out the change and the share of each | 15 | 0 (code, measured 0.5 s) |
| Open the price list of each changed item | 15 | 0 |
| Find this year's rows of each supplier and read the remarks | 25 | 0 |
| Choose the product, wait for the answer | – | 0.5 (measured: 0.5 s without AI, 2–7 s with AI) |
| Read the answer, check flagged items, open a source if in doubt | – | 5 |
| Write the answer for the distributor | 10 | 3 (copy the answer as text and adapt) |
| **Total** | **75** | **9** |

**Time saved: about 66 minutes per question (88 %).** The "after" system times were measured on the prototype;
`<confirm the human "after" minutes with a stopwatch on your own run and update this table>`.

## Cost

About **USD 0.0005 per question** with gpt-6-luna and USD 0.0014 with gemini-3.5-flash-lite; at 200 questions a
month that is under USD 0.30 a month. Details and the check against the run log: [submission/cost_estimate.md](submission/cost_estimate.md).
Evaluation of the AI answers: [submission/evaluation.md](submission/evaluation.md).

**Load:** one installed copy serves one person on their own PC. The comparison takes under 1 second per product
and the AI answer a few seconds, so a whole team can each run their own copy; the limit is the AI service's rate
limit, and if it is reached the user still gets the comparison and the raw reasons.

## Improvement plan

**The prototype.** What is weak: the AI is only checked for invented facts, not for meaning; some vague remarks still
count as reasons; supplier names are matched with a loose rule; a new Excel layout needs code changes; the
evaluation set is small. Next: (1) flag remarks whose direction contradicts the price ("volume discount" on a price
rise) and items no recorded reason accounts for; (2) a small "name map" file the item manager can edit for supplier
aliases; (3) show the 2027 quotes as "what changes next"; (4) more unseen test products and injection sentences;
(5) code signing for the installer.

**The company's way of working.** The tool can only explain what someone wrote down, and a quarter of the
remarks are blank or vague. To capture reasons properly in the first place: a fixed Excel template with a
required **reason** column and a drop-down **reason category** (raw material, labour, duty, freight, exchange rate,
discount, other) plus free text; a rule that no price goes into SAP without a reason; the supplier's email saved
next to the price list with its file name in the row; a monthly check that lists blank reasons back to the item
manager (this tool can already produce that list). The longer-term fix is Scenario 2, where suppliers must give
the reason themselves.

**Plan.**

| Order | What | Why first | Effort and cost | Who has to change | Risks |
| --- | --- | --- | --- | --- | --- |
| 1 | Reason template and "no reason, no SAP update" rule | Cheapest way to raise answer quality | 2 days; no cost | Item managers | Old habits; needs a manager to enforce it |
| 2 | Roll the tool out to procurement (installer, one-hour training) | Saves time at once | 1 week; AI cost under USD 5 a year | Procurement | Users trusting the AI summary without reading the sources |
| 3 | Supplier alias file, more tests, theme check | Fewer wrong matches, measurable quality | 2–3 weeks | Developer | New file layouts each year |
| 4 | Move suppliers to the submission page (Scenario 2) | Reasons captured at the source | 2–3 months | Suppliers, item managers, IT | Suppliers who will not use it; double entry during the change |

## Repository

| Path | What |
| --- | --- |
| `src/` | Python code: cleaning (`load_*.py`, `safe_files.py`), comparison (`compare_bom.py`, `costing.py`), AI (`explain.py`), page (`app.py`, `launcher.py`, `web/`), evaluation and checks |
| `prompts/` | Versioned prompts (`explain_v2.txt` is used; v1 kept for comparison) |
| `tests/` | Automated tests (sample data, no AI calls) |
| `sample_data/` | Small sample (product 200001) and `make_sample.py` that cuts it |
| `submission/` | Cost estimate and evaluation |
| `logs/` | Run log of AI calls (no keys) |
| `installer/`, `.github/workflows/` | Installer build and release |

## Screenshots

**Explaining a product's price change** (sample data, product 200001, AI summary checked against the sources):

![Result](docs/screenshots/result.png)

**Settings** (key shown masked, data folders, or the built-in sample):

![Settings](docs/screenshots/settings.png)
