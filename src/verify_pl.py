"""Re-cost every component from the price lists (4-decimal prices)."""
import pandas as pd
from load_pricelists import load_pricelists
from load_sap import load_costed_bom
from verify_cost import load_fx, fx_rate, COSTING_DATE
from load_prices import load_price_conditions

pc = load_price_conditions()
per_map = pc.groupby("Material")["Per"].agg(lambda s: s.mode().iloc[0]).to_dict()
pl = load_pricelists()
fx = load_fx()
bom = load_costed_bom().drop_duplicates("Component")[["Component", "Unit cost"]]

# keep known-SAP suppliers, real prices, effective on or before costing date
pl = pl[pl["supplier"].notna() & pl["price"].notna()
        & (pl["date"] <= COSTING_DATE) & (~pl["no_reply_yellow"])]
latest = pl.sort_values("date").groupby(["item", "supplier"]).tail(1)

res = []
for _, b in bom.iterrows():
    rows = latest[latest["item"] == b["Component"]]
    vals = []
    for _, r in rows.iterrows():
        per = per_map.get(r["item"], 1)
        rate = fx_rate(fx, r["currency"], COSTING_DATE)
        if rate is not None:
            vals.append(r["price"] / per * rate)
    mine = sum(vals) / len(vals) if vals else None
    res.append((b["Component"], b["Unit cost"], mine, len(vals)))

d = pd.DataFrame(res, columns=["item", "sap", "mine", "suppliers"])
d["diff"] = (d["mine"] - d["sap"]).abs()
print("matching (<0.0005):", int((d["diff"] < 0.0005).sum()), "/", len(d))
print(d.sort_values("diff", ascending=False).head(10).to_string())