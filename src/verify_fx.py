"""Try different FX-date rules and count how many components match SAP."""
import pandas as pd
from verify_cost import load_fx, fx_rate, COSTING_DATE
from load_sap import load_costed_bom
from load_prices import load_price_conditions


def cost(prices, fx, material, rule):
    p = prices[(prices["Material"] == material)
               & (prices["Valid from"] <= COSTING_DATE)
               & (prices["Valid to"] >= COSTING_DATE)]
    vals = []
    for _, r in p.iterrows():
        if rule == "costing_date":
            d = COSTING_DATE
        elif rule == "price_valid_from":
            d = r["Valid from"]
        elif rule == "year_start":
            d = pd.Timestamp("2026-01-01")
        else:  # "prev_quarter"
            d = pd.Timestamp("2026-07-01")
        rate = fx_rate(fx, r["Crcy"], d)
        if rate is not None:
            vals.append(r["Net price"] / r["Per"] * rate)
    return sum(vals) / len(vals) if vals else None


if __name__ == "__main__":
    prices, fx, bom = load_price_conditions(), load_fx(), load_costed_bom()
    comps = bom.drop_duplicates("Component")[["Component", "Unit cost"]]
    for rule in ["costing_date", "price_valid_from", "year_start", "prev_quarter"]:
        ok = 0
        for _, r in comps.iterrows():
            m = cost(prices, fx, r["Component"], rule)
            if m is not None and abs(m - r["Unit cost"]) < 0.0005:
                ok += 1
        print(f"{rule:18s} matches: {ok} / {len(comps)}")