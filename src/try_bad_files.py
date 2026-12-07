"""Show that unsafe or broken files are handled safely (rubric D).

Builds a temporary company folder with: one real price list, a renamed text file, an empty file,
a price list with formulas, and a too-large file. Then runs the normal loader on it.
Usage: python src\\try_bad_files.py
"""
import os
import shutil
import tempfile

import openpyxl
import pandas as pd

import config
import safe_files

real = config.company_dir()
tmp = tempfile.mkdtemp(prefix="bad-files-")
pl_dir = os.path.join(tmp, "price_lists")
os.makedirs(pl_dir)
os.makedirs(os.path.join(tmp, "Old Product Bom"))

# 1. a real price list, unchanged
first = sorted(os.listdir(os.path.join(real, "price_lists")))[0]
shutil.copy(os.path.join(real, "price_lists", first), pl_dir)
# 2. a text file renamed to .xlsx
open(os.path.join(pl_dir, "PriceList_100099_RENAMED.xlsx"), "w").write("this is not a spreadsheet")
# 3. an empty file
open(os.path.join(pl_dir, "PriceList_100098_EMPTY.xlsx"), "w").close()
# 4. formulas in the price and the reason
wb = openpyxl.Workbook()
ws = wb.active
ws.append(["Eff. Date", "Supplier", "Cur", "Price", "Reason"])
ws.append(["01/01/2026", "MAJU TRADING SDN BHD", "MYR", "=B2*1.1", '=HYPERLINK("http://evil.example")'])
ws.append(["01/02/2026", "MAJU TRADING SDN BHD", "MYR", 2.5, "labour cost"])
wb.save(os.path.join(pl_dir, "PriceList_100097_FORMULA.xlsx"))
# 5. a file above the size limit (limit lowered to 1 MB for this test)
with open(os.path.join(pl_dir, "PriceList_100096_HUGE.xlsx"), "wb") as f:
    f.write(b"PK" + b"0" * 2_000_000)
os.environ["MAX_FILE_MB"] = "1"
os.environ["SAP_COMPANY"] = tmp

from load_pricelists import load_pricelists  # noqa: E402  (after SAP_COMPANY is set)

pl = load_pricelists()
print("\nWarnings collected:")
for w in safe_files.WARNINGS:
    print("  -", w)
print("\nFormula rows (price must be empty, reason must be empty):")
print(pl[pl["formula"]][["item", "price", "reason", "source_row"]].to_string(index=False))
print("\nItems still loaded:", sorted(pl["item"].unique()))

# 6. CSV injection: a remark starting with '=' is neutralised in the CSV
out = os.path.join(tmp, "check.csv")
safe_files.to_csv_safe(pd.DataFrame({"reason": ["=cmd|' /C calc'!A0", "labour cost"]}), out)
print("\nCSV written:", open(out).read().splitlines())

shutil.rmtree(tmp)