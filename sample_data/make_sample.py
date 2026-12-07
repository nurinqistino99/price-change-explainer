"""Cut the course's legacy files down to a small sample (SUBMISSION.md section 3.6).

The sample holds product 200001 (RICE COOKER 1.8L) only: the product used while building the
system. The products kept unseen for the evaluation (200002-200012) are NOT in it.
Excel files are copied unchanged; SAP text exports keep their layout, header and page lines,
with only the rows of the sample product, its items and their suppliers.

Usage (from the repository root):
    python sample_data/make_sample.py <exports folder> <company_files folder>
"""
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "src"))

PRODUCTS = ["200001"]


def read_lines(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return f.read().splitlines(keepends=True)


def write_lines(path, lines):
    with open(path, "w", encoding="utf-8", newline="") as f:
        f.writelines(lines)


def sap_id(text):
    return text.strip().lstrip("0")


def main(exports, company):
    out_e = os.path.join(HERE, "exports")
    out_c = os.path.join(HERE, "company_files")
    for d in (out_e, out_c):
        if os.path.isdir(d):
            shutil.rmtree(d)
    os.makedirs(out_e)
    os.makedirs(os.path.join(out_c, "price_lists"))
    os.makedirs(os.path.join(out_c, "Old Product Bom"))

    # 1. costed BOM and BOM: keep header/page lines and the lines of the sample products
    items = set()
    for name in ("SAP_EXPORT_COSTED_BOM.csv", "SAP_EXPORT_BOM.csv"):
        keep = []
        for line in read_lines(os.path.join(exports, name)):
            f = line.split(";")
            if re.fullmatch(r"\d+", f[0].strip()):
                if sap_id(f[0]) in PRODUCTS:
                    keep.append(line)
                    items.add(sap_id(f[3]))
            elif line.startswith("*;;;;Material cost"):
                if any(p in line for p in PRODUCTS):
                    keep.append(line)
            elif not line.startswith("**"):
                keep.append(line)  # titles, page headers, column names, separators
        write_lines(os.path.join(out_e, name), keep)

    # 2. price conditions of those items
    vendors = set()
    keep = []
    for line in read_lines(os.path.join(exports, "SAP_EXPORT_PRICE_CONDITIONS.csv")):
        f = line.split(";")
        if re.fullmatch(r"\d+", f[0].strip()):
            if sap_id(f[2]) in items:
                keep.append(line)
                vendors.add(sap_id(f[0]))
        elif not line.startswith("*"):
            keep.append(line)
    write_lines(os.path.join(out_e, "SAP_EXPORT_PRICE_CONDITIONS.csv"), keep)

    # 3. price lists and old BOM sheets, copied byte for byte
    copied = 0
    for fname in sorted(os.listdir(os.path.join(company, "price_lists"))):
        parts = fname.split("_")
        if len(parts) > 1 and parts[1] in items:
            shutil.copy2(os.path.join(company, "price_lists", fname), os.path.join(out_c, "price_lists", fname))
            copied += 1
    for fname in sorted(os.listdir(os.path.join(company, "Old Product Bom"))):
        parts = fname.split("_")
        if len(parts) > 2 and parts[2] in PRODUCTS:
            shutil.copy2(os.path.join(company, "Old Product Bom", fname),
                         os.path.join(out_c, "Old Product Bom", fname))

    # 4. suppliers: the ones with conditions, plus any named in the copied price lists
    os.environ["SAP_EXPORTS"], os.environ["SAP_COMPANY"] = exports, out_c
    import load_pricelists as lp
    known = list(lp.load_suppliers()["NAME1"].str.upper())
    named = {lp.match_supplier(n, known) for n in lp.load_pricelists()["supplier_raw"].dropna().unique()}
    lines = read_lines(os.path.join(exports, "SE16_LFA1.txt"))
    head, body = lines[:4], lines[4:]
    body = [l for l in body if sap_id(l.split("\t")[0]) in vendors or l.split("\t")[1].strip().upper() in named]
    head[1] = re.sub(r"\d+", str(len(body)), head[1])
    write_lines(os.path.join(out_e, "SE16_LFA1.txt"), head + body)

    # 5. material master: the products and their items; exchange rates unchanged
    lines = read_lines(os.path.join(exports, "SE16_MARA.txt"))
    head, body = lines[:4], [l for l in lines[4:] if sap_id(l.split("\t")[0]) in items | set(PRODUCTS)]
    head[1] = re.sub(r"\d+", str(len(body)), head[1])
    write_lines(os.path.join(out_e, "SE16_MARA.txt"), head + body)
    shutil.copy2(os.path.join(exports, "SE16_TCURR.txt"), os.path.join(out_e, "SE16_TCURR.txt"))

    print(f"Sample written: products {PRODUCTS}, {len(items)} items, {copied} price lists, "
          f"{len(body)} materials, suppliers from {len(vendors)} vendors with conditions.")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(sys.argv[1], sys.argv[2])