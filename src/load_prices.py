"""Load and clean the SAP price conditions export (SAP_EXPORT_PRICE_CONDITIONS.csv)."""
import os
import pandas as pd
from load_sap import EXPORTS, to_number


def load_price_conditions():
    df = pd.read_csv(
        os.path.join(EXPORTS, "SAP_EXPORT_PRICE_CONDITIONS.csv"),
        sep=";", skiprows=4, dtype=str, encoding="utf-8-sig",
    ).fillna("")
    df = df[df["Vendor"].str.strip().str.fullmatch(r"\d+")].copy()
    for c in ["Vendor", "Material"]:
        df[c] = df[c].str.strip().str.lstrip("0")
    for c in ["Vendor name", "Material description"]:
        df[c] = df[c].str.strip()
    for c in ["Net price", "Per", "Chg %"]:
        df[c] = df[c].map(to_number)
    # 31.12.9999 means "still valid"; pandas cannot hold it, so it becomes NaT
    for c in ["Valid from", "Valid to"]:
        df[c] = pd.to_datetime(df[c], format="%d.%m.%Y", errors="coerce")
    return df


if __name__ == "__main__":
    p = load_price_conditions()
    print(p.head(10).to_string())
    print("\nTotal rows:", len(p))
    print("Vendors:", p["Vendor"].nunique(), " Items:", p["Material"].nunique())
    print("Currencies:", p["Crcy"].value_counts().to_dict())
    print("'Per' values:", p["Per"].value_counts().to_dict())
    print("Rows with invalid 'Valid from':", int(p["Valid from"].isna().sum()))
    print("Rows with open-ended 'Valid to' (31.12.9999):", int(p["Valid to"].isna().sum()))