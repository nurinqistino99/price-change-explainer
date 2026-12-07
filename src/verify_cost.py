"""Check that we can reproduce SAP's current component cost (COSTED_BOM)
from PRICE_CONDITIONS + TCURR. Costing date: 01.12.2026."""
import os
import pandas as pd
from config import exports_dir
from load_sap import load_costed_bom
from safe_files import read_text_table
from load_prices import load_price_conditions

COSTING_DATE = pd.Timestamp("2026-12-01")


def load_fx():
    df = read_text_table(os.path.join(exports_dir(), "SE16_TCURR.txt"),
                         sep="\t", skiprows=3).fillna("")
    df = df[df["GDATU"].str.strip().str.fullmatch(r"\d+")].copy()
    # SAP stores the date inverted: 99999999 - yyyymmdd
    df["valid_from"] = pd.to_datetime(
        (99999999 - df["GDATU"].astype(int)).astype(str), format="%Y%m%d")
    df["rate"] = (df["UKURS"].astype(float)
                  * df["TFACT"].astype(float) / df["FFACT"].astype(float))
    return df.rename(columns={"FCURR": "cur"})[["cur", "valid_from", "rate"]]


def fx_rate(fx, cur, on_date):
    if cur == "MYR":
        return 1.0
    ok = fx[(fx["cur"] == cur) & (fx["valid_from"] <= on_date)]
    return ok.sort_values("valid_from").iloc[-1]["rate"] if len(ok) else None


def component_cost(prices, fx, material, on_date=COSTING_DATE):
    """Average MYR price per unit over all suppliers valid on on_date."""
    p = prices[(prices["Material"] == material)
               & (prices["Valid from"] <= on_date)
               & (prices["Valid to"] >= on_date)]
    vals = []
    for _, r in p.iterrows():
        rate = fx_rate(fx, r["Crcy"], on_date)
        if rate is None:
            continue
        vals.append(r["Net price"] / r["Per"] * rate)
    return (sum(vals) / len(vals), len(vals)) if vals else (None, 0)


if __name__ == "__main__":
    prices, fx, bom = load_price_conditions(), load_fx(), load_costed_bom()
    print("FX rates:\n", fx.sort_values(["cur", "valid_from"]).to_string(), "\n")

    comps = bom.drop_duplicates("Component")[["Component", "Component description", "Unit cost"]]
    out = []
    for _, r in comps.iterrows():
        mine, n = component_cost(prices, fx, r["Component"])        
        out.append({"item": r["Component"], "desc": r["Component description"],
                    "sap": r["Unit cost"], "mine": mine, "suppliers": n})
    d = pd.DataFrame(out)
    d["diff"] = (d["mine"] - d["sap"]).abs()
    ok = d["diff"] < 0.0005
    print(f"Components: {len(d)}  matching SAP (<0.0005): {int(ok.sum())}")
    print("\nWorst mismatches:")
    print(d.sort_values("diff", ascending=False).head(10).to_string())
    print("\nItem 100005:")
    print(d[d["item"] == "100005"].to_string())