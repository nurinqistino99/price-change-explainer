"""Load and clean the company's price list Excel files (one per item).

The files come in several different layouts. Every row keeps its source
file, sheet and Excel row number so each supplier reason can be traced back.
"""
import os
import re
import glob
import difflib
import pandas as pd
import openpyxl
from config import exports_dir, company_dir
from safe_files import is_formula, open_workbook, read_text_table, warn

# A header row is a row with a cell that starts with one of these
DATE_STARTS = ("date", "eff", "tarikh")

# Words are tried in priority order: the first word that matches an unused
# column wins. This keeps 'New Price' ahead of 'Old Price'.
COLUMN_WORDS = {  # required
    "date": ("eff", "date", "tarikh"),
    "supplier": ("supplier", "vendor"),
    "currency": ("cur", "ccy"),
    "price": ("new price", "after", "unit price", "price", "harga"),
    "reason": ("reason", "why", "remark", "comment", "note"),
}
OPTIONAL_WORDS = {  # only in some layouts
    "price_before": ("old price", "before"),
    "change": ("chg", "change", "%"),
    "received": ("rec",),
}


def load_suppliers():
    df = read_text_table(
        os.path.join(exports_dir(), "SE16_LFA1.txt"),
        sep="\t", skiprows=3,
    ).fillna("")
    df["LIFNR"] = df["LIFNR"].str.strip().str.lstrip("0")
    df["NAME1"] = df["NAME1"].str.strip()
    return df


def match_supplier(name, known):
    """Match a messy supplier name (e.g. 'Ho Chi') to an official SAP name.
    Returns None when the supplier is unknown to SAP (flagged, not dropped)."""
    n = str(name or "").strip().upper()
    if not n or n == "NAN":
        return None
    if n in known:
        return n
    hits = [k for k in known if k.startswith(n) or n.startswith(k)]
    if len(hits) == 1:
        return hits[0]
    close = difflib.get_close_matches(n, known, n=1, cutoff=0.6)
    return close[0] if close else None


def parse_price(v):
    """Accept numbers or text such as 'CNY 3.74'."""
    if isinstance(v, (int, float)):
        return float(v)
    m = re.search(r"-?\d+(?:\.\d+)?", str(v or ""))
    return float(m.group()) if m else None


def parse_date(v):
    """Accept real dates and text such as '01-Jan-27' or '01/10/2025'."""
    if hasattr(v, "year"):
        return pd.Timestamp(v)
    return pd.to_datetime(str(v), dayfirst=True, errors="coerce")


def is_yellowish(cell):
    """True for any light-yellow fill (FFFF00, FFF2CC, ...)."""
    f = cell.fill
    if not f or f.fill_type != "solid":
        return False
    rgb = f.start_color.rgb
    if not isinstance(rgb, str) or len(rgb) < 6:
        return False
    try:
        r, g, b = int(rgb[-6:-4], 16), int(rgb[-4:-2], 16), int(rgb[-2:], 16)
    except ValueError:
        return False
    return r >= 240 and g >= 230 and b <= 210


def row_is_yellow(ws, r):
    """Yellow anywhere in the row means 'no reply yet from supplier'."""
    return any(is_yellowish(ws.cell(r, c)) for c in range(1, ws.max_column + 1))


def cell_value(ws, r, c):
    """Cell value; for a merged cell, the top-left value.
    Returns (value, inferred) where inferred=True if it came from a merge."""
    v = ws.cell(r, c).value
    if v is not None:
        return v, False
    for rng in ws.merged_cells.ranges:
        if rng.min_row <= r <= rng.max_row and rng.min_col <= c <= rng.max_col:
            return ws.cell(rng.min_row, rng.min_col).value, True
    return None, False


def find_price_sheet(wb):
    """Find the sheet, header row and column map, whatever the layout.
    Returns (sheet, header_row, column_map) or (None, None, None)."""
    for ws in wb.worksheets:
        for r in range(1, 15):
            cells = [str(ws.cell(r, c).value or "").strip().lower()
                     for c in range(1, ws.max_column + 1)]
            if not any(t.startswith(DATE_STARTS) for t in cells):
                continue

            colmap = {}
            for key, words in COLUMN_WORDS.items():
                found = False
                for w in words:
                    for idx, text in enumerate(cells, start=1):
                        if w in text and idx not in colmap.values():
                            colmap[key] = idx
                            found = True
                            break
                    if found:
                        break

            if len(colmap) == len(COLUMN_WORDS):
                for key, words in OPTIONAL_WORDS.items():
                    done = False
                    for w in words:
                        for idx, text in enumerate(cells, start=1):
                            if w in text and idx not in colmap.values():
                                colmap[key] = idx
                                done = True
                                break
                        if done:
                            break
                for idx, text in enumerate(cells, start=1):
                    if text == "per" or text.startswith("uom"):
                        colmap["per"] = idx
                return ws, r, colmap

            print(f"  note: header in sheet '{ws.title}' row {r} "
                  f"but columns incomplete: {cells}")
    return None, None, None


def load_pricelists():
    known = list(load_suppliers()["NAME1"].str.upper())
    rows = []
    for path in sorted(glob.glob(os.path.join(company_dir(), "price_lists", "*.xlsx"))):
        fname = os.path.basename(path)
        item = fname.split("_")[1]
        wb = open_workbook(path)  # type, size and damage checks; formulas not evaluated
        if wb is None:
            continue
        ws, header, col = find_price_sheet(wb)
        if ws is None:
            warn(f"{fname}: no price sheet found (sheets: {wb.sheetnames}), skipped")
            continue
        for r in range(header + 1, ws.max_row + 1):
            date_raw, _ = cell_value(ws, r, col["date"])
            if date_raw is None:
                continue
            if isinstance(date_raw, str) and date_raw.strip().startswith("---"):
                continue  # year divider row such as '--- 2024 ---'
            supplier_raw, inferred = cell_value(ws, r, col["supplier"])
            currency, _ = cell_value(ws, r, col["currency"])
            price_raw = ws.cell(r, col["price"]).value
            why = ws.cell(r, col["reason"]).value
            before = (parse_price(ws.cell(r, col["price_before"]).value)
                      if "price_before" in col else None)
            change_raw = (ws.cell(r, col["change"]).value
                          if "change" in col else None)
            per_raw = ws.cell(r, col["per"]).value if "per" in col else None
            # A formula is never evaluated: '=B2*1.1' must not be read as the price 2
            formula = is_formula(price_raw) or is_formula(why)
            if formula:
                warn(f"{fname} | {ws.title} | row {r}: holds a formula; shown without a price")
                price_raw = None if is_formula(price_raw) else price_raw
                why = None if is_formula(why) else why
            rows.append({
                "item": item,
                "date": parse_date(date_raw),
                "supplier_raw": supplier_raw,
                "supplier": match_supplier(supplier_raw, known),
                "supplier_inferred": inferred,  # True = taken from a merged cell
                "currency": currency,
                "price": parse_price(price_raw),
                "price_raw": price_raw,
                "price_before": before,
                "change_raw": change_raw,
                "per_raw": per_raw,
                "per": parse_price(per_raw),
                "reason": str(why).strip() if why else "",  # original wording kept
                "no_reply_yellow": row_is_yellow(ws, r),
                "formula": formula,
                "source_file": fname,
                "source_sheet": ws.title,
                "source_row": r,
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = load_pricelists()
    print("\nTotal rows:", len(d), " Items:", d["item"].nunique())
    print("Invalid dates:", int(d["date"].isna().sum()))
    print("Invalid/blank prices:", int(d["price"].isna().sum()))
    print("Yellow rows (no reply yet):", int(d["no_reply_yellow"].sum()))
    print("Supplier taken from merged cell:", int(d["supplier_inferred"].sum()))
    print("Rows with no supplier at all:", int(d["supplier_raw"].isna().sum()))
    print("Blank reasons:", int((d["reason"] == "").sum()))
    unknown = d.loc[d["supplier"].isna() & d["supplier_raw"].notna(), "supplier_raw"]
    print("Suppliers not in SAP:", sorted(unknown.unique().tolist()))
    print("'Per' values seen:", d["per_raw"].dropna().astype(str).value_counts().to_dict())
    print("\nRows per year:")
    print(d["date"].dt.year.value_counts().sort_index())
    cols = ["date", "supplier", "price", "reason", "no_reply_yellow", "source_row"]
    for it in ("100004", "100014"):
        print(f"\nSample, item {it}:")
        print(d[d["item"] == it][cols].to_string())