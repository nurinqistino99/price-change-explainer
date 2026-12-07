"""Effect of each supplier on an item's cost change.

How SAP costs an item (found with verify_cost.py, verify_fx.py and verify_pl.py; 46 of 48 items match):
    unit cost = average over the item's suppliers of
                (latest price on or before the costing date / price unit) x FX rate valid on the costing date
Last year's sheet works the same way: the item's 'Unit Cost (Avg)' is the average of its suppliers' 'MYR / Unit'.

Because the unit cost is a plain average, each supplier's share of the change is exact:
    effect(s) = qty x (new_myr(s) / n_new  -  old_myr(s) / n_old)
and the effects of all suppliers add up to the item's change.
"""
import os
import re

import pandas as pd

from config import exports_dir
from load_oldbom import load_old_bom
from load_pricelists import load_pricelists, load_suppliers, match_supplier
from load_prices import load_price_conditions
from verify_cost import fx_rate, load_fx


def costing_date():
    """Read 'Costing date: 01.12.2026' from the header of the costed BOM export."""
    with open(os.path.join(exports_dir(), "SAP_EXPORT_COSTED_BOM.csv"), encoding="utf-8-sig") as f:
        m = re.search(r"Costing date:\s*(\d{2}\.\d{2}\.\d{4})", f.read(600))
    return pd.to_datetime(m.group(1), format="%d.%m.%Y") if m else pd.Timestamp("2026-12-01")


def load_shared():
    """Load everything once; pass the result to supplier_effects() for each item."""
    pc = load_price_conditions()
    return {
        "pl": load_pricelists(), "pc": pc, "fx": load_fx(), "old": load_old_bom(),
        "known": list(load_suppliers()["NAME1"].str.upper()),
        "per": pc.groupby("Material")["Per"].agg(lambda s: s.mode().iloc[0]).to_dict(),
        "date": costing_date(),
    }


def _sap_price(pc, item, supplier, on_date):
    c = pc[(pc["Material"] == item) & (pc["Vendor name"].str.upper() == supplier)
           & (pc["Valid from"] <= on_date)
           & (pc["Valid to"].fillna(pd.Timestamp("2262-01-01")) >= on_date)]
    return None if c.empty else float(c.sort_values("Valid from").iloc[-1]["Net price"])


def new_supplier_prices(item, d):
    """Each supplier's MYR unit price on the costing date, from the price lists.
    If the price list and SAP disagree, SAP's price is used, because SAP's cost is built from it."""
    pl = d["pl"]
    r = pl[(pl["item"] == item) & pl["supplier"].notna() & pl["price"].notna()
           & (pl["date"] <= d["date"]) & (~pl["no_reply_yellow"])]
    latest = r.sort_values("date").groupby("supplier").tail(1)
    out = {}
    for _, x in latest.iterrows():
        rate = fx_rate(d["fx"], x["currency"], d["date"])
        if rate is None:
            continue
        price = float(x["price"])
        sap = _sap_price(d["pc"], item, x["supplier"], d["date"])
        if sap is not None and abs(round(price, 2) - sap) > 0.0051:
            price = sap
        out[x["supplier"]] = price / (d["per"].get(item, 1) or 1) * rate
    return out


def old_supplier_prices(product, item, d):
    """Each supplier's MYR unit price in last year's BOM sheet of this product."""
    old = d["old"]
    rows = old[(old["product"] == product) & (old["item"] == item) & old["myr_unit"].notna()]
    out = {}
    for _, x in rows.iterrows():
        name = match_supplier(x["supplier"], d["known"]) or str(x["supplier"]).strip().upper()
        out[name] = float(x["myr_unit"])
    return out


def supplier_effects(product, item, qty, d):
    """[{supplier, old_myr, new_myr, effect, note}], largest effect first."""
    new, old = new_supplier_prices(item, d), old_supplier_prices(product, item, d)
    n_new, n_old = len(new), len(old)
    out = []
    for s in sorted(set(new) | set(old)):
        n, o = new.get(s), old.get(s)
        effect = qty * ((n or 0) / n_new if n_new else 0) - qty * ((o or 0) / n_old if n_old else 0)
        note = "new supplier this year" if o is None else "no longer a supplier" if n is None else ""
        out.append({"supplier": s, "old_myr": o, "new_myr": n, "effect": round(effect, 4), "note": note})
    return sorted(out, key=lambda x: -abs(x["effect"]))