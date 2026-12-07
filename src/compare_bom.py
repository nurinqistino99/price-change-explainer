"""Compare the current costed BOM (SAP) with last year's BOM (FY2025) and
attach the 2026 supplier reasons for every item whose cost changed."""
import os
import sys
import pandas as pd
from load_sap import load_costed_bom
from load_oldbom import load_old_bom
from load_pricelists import load_pricelists
from load_prices import load_price_conditions
from costing import load_shared, supplier_effects
from safe_files import to_csv_safe

VAGUE = {"", "-", "price up", "no change", "unchanged", "tbc", "hold price",
         "same as last year", "same as last year ?", "price revision for next year ?",
         "no change ?", "competitive pricing"}


def compare(product):
    new = load_costed_bom()
    new = new[new["Product"] == product][["Component", "Component description", "Qty", "Unit cost", "Value"]]
    new.columns = ["item", "description", "qty_new", "unit_new", "ext_new"]

    old = load_old_bom()
    old = old[(old["product"] == product) & old["unit_cost_avg"].notna()]
    old = old[["item", "description", "qty", "unit_cost_avg", "ext_cost"]]
    old.columns = ["item", "desc_old", "qty_old", "unit_old", "ext_old"]

    m = new.merge(old, on="item", how="outer")
    m["description"] = m["description"].fillna(m["desc_old"])
    m["ext_new"] = m["ext_new"].fillna(0.0)
    m["ext_old"] = m["ext_old"].fillna(0.0)
    m["delta"] = m["ext_new"] - m["ext_old"]
    m["status"] = "same"
    m.loc[m["delta"] > 0.0005, "status"] = "UP"
    m.loc[m["delta"] < -0.0005, "status"] = "DOWN"
    m.loc[m["ext_old"].eq(0) & m["ext_new"].gt(0), "status"] = "NEW in BOM"
    m.loc[m["ext_new"].eq(0) & m["ext_old"].gt(0), "status"] = "REMOVED from BOM"
    total = m["delta"].sum()
    m["share_of_change_pct"] = (m["delta"] / total * 100) if abs(total) > 1e-9 else 0.0
    return m.sort_values("delta", key=lambda s: -s.abs()), total


_CONFLICTS = None


def products():
    """(product, description) for products in both the SAP costed BOM and the old product BOM."""
    new = load_costed_bom()[["Product", "Product description"]].drop_duplicates()
    old = set(load_old_bom()["product"])
    return [(p, d) for p, d in new.itertuples(index=False) if p in old]


def price_conflicts(pl):
    """(item, supplier, date) -> message, for 2026 price-list rows whose price differs from
    the SAP condition valid on that date by more than SAP's 2-decimal rounding."""
    pc = load_price_conditions()
    pc = pc.assign(name=pc["Vendor name"].str.upper(),
                   to=pc["Valid to"].fillna(pd.Timestamp("2262-01-01")))  # 31.12.9999 = open
    rows = pl[(pl["date"].dt.year == 2026) & pl["supplier"].notna() & pl["price"].notna()]
    out = {}
    for _, r in rows.iterrows():
        c = pc[(pc["Material"] == r["item"]) & (pc["name"] == r["supplier"])
               & (pc["Valid from"] <= r["date"]) & (pc["to"] >= r["date"])]
        if c.empty:
            continue
        sap = c.sort_values("Valid from").iloc[-1]
        if abs(round(float(r["price"]), 2) - float(sap["Net price"])) > 0.0051:
            out[(r["item"], r["supplier"], r["date"].date())] = (
                f"SAP/EXCEL CONFLICT: SAP has {sap['Net price']:.2f} {sap['Crcy']} valid from "
                f"{sap['Valid from'].date()}, the price list says {r['price']} {r['currency']}")
    return out


def reasons_for(item, pl):
    """2026 price list rows for an item, with a quality flag and warnings."""
    global _CONFLICTS
    if _CONFLICTS is None:
        _CONFLICTS = price_conflicts(pl)
    r = pl[(pl["item"] == item) & (pl["date"].dt.year == 2026)].sort_values(["supplier_raw", "date"])
    out = []
    for _, x in r.iterrows():
        text = x["reason"].strip()
        if x["no_reply_yellow"]:
            flag = "NO REPLY YET"
        elif text.lower() in VAGUE:
            flag = "NO REASON RECORDED"
        elif pd.isna(x["supplier"]):
            flag = "SUPPLIER NOT IN SAP"
        else:
            flag = "ok"
        warnings = []
        if text.endswith("?"):
            warnings.append("remark ends with '?': the supplier or item manager was unsure")
        if not pd.isna(x["supplier"]):
            c = _CONFLICTS.get((item, x["supplier"], x["date"].date()))
            if c:
                warnings.append(c)
        out.append({
            "supplier": x["supplier"] or x["supplier_raw"], "date": x["date"].date(),
            "price": x["price"], "cur": x["currency"], "reason": text, "flag": flag,
            "source": f'{x["source_file"]} | {x["source_sheet"]} | row {x["source_row"]}',
            "warnings": warnings,
        })
    return out


if __name__ == "__main__":
    product = sys.argv[1] if len(sys.argv) > 1 else "200001"
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    cmp_, total = compare(product)
    pl = load_pricelists()

    print(f"Product {product}: old {cmp_['ext_old'].sum():.4f} -> new {cmp_['ext_new'].sum():.4f} MYR, "
          f"change {total:+.4f}")
    print("Items UP:", int((cmp_['status'] == 'UP').sum()),
          " DOWN:", int((cmp_['status'] == 'DOWN').sum()))
    cols = ["item", "description", "ext_old", "ext_new", "delta", "share_of_change_pct", "status"]
    print(cmp_[cmp_["status"] != "same"][cols].round(4).to_string(index=False))

    os.makedirs("data", exist_ok=True)
    to_csv_safe(cmp_, os.path.join("data", f"compare_{product}.csv"))  # formula-safe CSV

    shared = load_shared()
    print(f"\nTop {top} contributors, with 2026 reasons:")
    for _, r in cmp_[cmp_["status"] != "same"].head(top).iterrows():
        print(f"\n{r['item']} {r['description']}  delta {r['delta']:+.4f} ({r['share_of_change_pct']:.1f}% of change)")
        qty = r["qty_new"] if pd.notna(r["qty_new"]) else r["qty_old"]
        for s in supplier_effects(product, r["item"], float(qty), shared):
            note = f" ({s['note']})" if s["note"] else ""
            print(f"   effect of {s['supplier']}: {s['effect']:+.4f} MYR{note}")
        for x in reasons_for(r["item"], pl):
            print(f"   [{x['flag']}] {x['supplier']} {x['date']} {x['price']} {x['cur']}: '{x['reason']}'")
            print(f"        {x['source']}")
            for w in x["warnings"]:
                print(f"        ! {w}")