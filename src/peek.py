"""Print the first rows of one price list, with merged cells and fill colour."""
import os
import sys
import openpyxl

from config import company_dir


path = os.path.join(os.environ[company_dir()], "price_lists", sys.argv[1])
max_row = int(sys.argv[2]) if len(sys.argv) > 2 else 12
wb = openpyxl.load_workbook(path)
for ws in wb.worksheets:
    print("SHEET:", ws.title, ws.dimensions, "merged:", list(ws.merged_cells.ranges))
    for row in ws.iter_rows(min_row=1, max_row=max_row):
        c = row[0]
        print(c.row, [x.value for x in row], "| fill:", c.fill.fill_type, c.fill.start_color.rgb)