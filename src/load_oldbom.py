"""Load the 12 old product BOM (FY2025) costing sheets."""
import os
import glob
import openpyxl
import pandas as pd
from config import company_dir
from safe_files import open_workbook, warn

WANTED = {
    "item": "item", "part": "part no", "desc": "part description",
    "qty": "qty", "uom": "uom", "supplier": "supplier", "origin": "origin",
    "cur": "cur", "price": "price", "per": "per", "myr_unit": "myr / unit",
    "unit_cost": "unit cost (avg)", "ext_cost": "ext. cost",
}


def find_costing_sheet(wb):
    for ws in wb.worksheets:
        for r in range(1, 20):
            cells = [str(ws.cell(r, c).value or "").strip().lower()
                     for c in range(1, ws.max_column + 1)]
            if "part no" in cells and "qty" in cells:
                col = {k: cells.index(v) + 1 for k, v in WANTED.items() if v in cells}
                return ws, r, col
    return None, None, None


def load_old_bom():
    rows = []
    pattern = os.path.join(company_dir(), "Old Product Bom", "*.xlsx")
    for path in sorted(glob.glob(pattern)):
        fname = os.path.basename(path)
        product = fname.split("_")[2]
        # data_only=True: read the values Excel saved; never evaluate formulas ourselves
        wb = open_workbook(path, data_only=True)
        if wb is None:
            continue
        ws, header, col = find_costing_sheet(wb)
        if ws is None:
            warn(f"{fname}: no costing sheet found (sheets: {wb.sheetnames}), skipped")
            continue
        get = lambda r, k: ws.cell(r, col[k]).value if k in col else None
        current = None
        for r in range(header + 1, ws.max_row + 1):
            part = get(r, "part")
            if part is not None and str(part).strip():
                current = str(part).strip().lstrip("0")
                first_line = True
            elif get(r, "supplier") is None or current is None:
                continue  # category title, sub-total or blank row
            else:
                first_line = False
            rows.append({
                "product": product,
                "item": current,
                "bom_item_no": get(r, "item") if first_line else None,
                "description": get(r, "desc") if first_line else None,
                "qty": get(r, "qty") if first_line else None,
                "supplier": get(r, "supplier"),
                "origin": get(r, "origin"),
                "currency": get(r, "cur"),
                "price": get(r, "price"),
                "per": get(r, "per"),
                "myr_unit": get(r, "myr_unit"),
                "unit_cost_avg": get(r, "unit_cost") if first_line else None,
                "ext_cost": get(r, "ext_cost") if first_line else None,
                "source_file": fname,
                "source_sheet": ws.title,
                "source_row": r,
            })
    return pd.DataFrame(rows)


if __name__ == "__main__":
    d = load_old_bom()
    comp = d[d["unit_cost_avg"].notna()]
    print("Products:", d["product"].nunique(), " Component lines:", len(comp),
          " Supplier lines:", len(d))
    print("\nOld BOM total cost per product (MYR):")
    print(comp.groupby("product")["ext_cost"].sum().round(4))
    print("\nSample, product 200001:")
    cols = ["item", "description", "qty", "supplier", "currency", "price",
            "myr_unit", "unit_cost_avg", "source_row"]
    print(d[d["product"] == "200001"][cols].head(12).to_string())