"""Two checks for submission/evaluation.md.

A) TRACE CHECK: for every reason the system shows (products 200001-200012), open the cited
   Excel file, sheet and row and confirm the reason text and price really are in that cell.
B) UNKNOWN SUPPLIER CASE: find 2026 price rows from suppliers that SAP does not know, and
   the products that use those items, so you can run explain.py on them.

Usage: python src\\check_cases.py
"""
import math
import os

import openpyxl
import pandas as pd

import explain as ex
from compare_bom import compare, reasons_for
from config import company_dir
from load_pricelists import cell_value, find_price_sheet, load_pricelists, parse_price
from load_sap import load_costed_bom

_wb_cache = {}


def open_sheet(fname, sheet):
    if fname not in _wb_cache:
        wb = openpyxl.load_workbook(os.path.join(company_dir(), "price_lists", fname))
        _wb_cache[fname] = (wb, find_price_sheet(wb))
    wb, (ws_found, header, col) = _wb_cache[fname]
    return wb[sheet], col


def same_price(a, b):
    a_missing = a is None or (isinstance(a, float) and math.isnan(a))
    b_missing = b is None or (isinstance(b, float) and math.isnan(b))
    if a_missing or b_missing:
        return a_missing and b_missing
    return abs(float(a) - float(b)) < 1e-9


def trace_check():
    total = bad = 0
    for p in range(200001, 200013):
        payload = ex.build_payload(str(p), 5)
        for it in payload["items"]:
            for r in it["rows"]:
                total += 1
                fname, sheet, rowtxt = [s.strip() for s in r["source"].split("|")]
                rown = int(rowtxt.replace("row", "").strip())
                ws, col = open_sheet(fname, sheet)
                cell_reason = ws.cell(rown, col["reason"]).value
                cell_reason = str(cell_reason).strip() if cell_reason else ""
                cell_price = parse_price(ws.cell(rown, col["price"]).value)
                sup_raw, _ = cell_value(ws, rown, col["supplier"])
                problems = []
                if cell_reason != r["reason"]:
                    problems.append(f"reason in file is '{cell_reason}'")
                if not same_price(cell_price, r["price"]):
                    problems.append(f"price in file is {cell_price}, system says {r['price']}")
                if problems:
                    bad += 1
                    print(f"MISMATCH product {p} {r['id']} {r['source']}: " + "; ".join(problems))
    print(f"\nA) TRACE CHECK: {total} reasons checked against the Excel cells, {bad} mismatches.")


def unknown_supplier_cases():
    pl = load_pricelists()
    y26 = pl[(pl["date"].dt.year == 2026) & pl["supplier"].isna() & pl["supplier_raw"].notna()]
    print("\nB) 2026 rows from suppliers SAP does not know:")
    if y26.empty:
        print("   none. Those suppliers only appear in other years (see below).")
    else:
        print(y26[["item", "supplier_raw", "date", "price", "reason", "source_file", "source_row"]]
              .to_string(index=False))
    allunk = pl[pl["supplier"].isna() & pl["supplier_raw"].notna()]
    print("\n   Unknown-supplier rows in ALL years:")
    print(allunk[["item", "supplier_raw", "date", "reason", "source_file", "source_row"]]
          .to_string(index=False))

    items = set(allunk["item"])
    bom = load_costed_bom()
    print("\n   Products whose BOM uses those items:")
    for _, g in bom[bom["Component"].isin(items)].groupby("Product"):
        print(f"   product {g['Product'].iloc[0]}: items {sorted(set(g['Component']))}")

    print("\n   Items with a changed cost AND an unknown-supplier 2026 row, per product:")
    found = False
    for p in range(200001, 200013):
        cmp_, _ = compare(str(p))
        for _, r in cmp_[cmp_["status"] != "same"].iterrows():
            for x in reasons_for(r["item"], pl):
                if x["flag"] == "SUPPLIER NOT IN SAP":
                    found = True
                    print(f"   product {p}, item {r['item']}: {x['supplier']} {x['date']} '{x['reason']}'")
    if not found:
        print("   none: the flag SUPPLIER NOT IN SAP never appears in a 2026 answer on this data.")


if __name__ == "__main__":
    trace_check()
    unknown_supplier_cases()