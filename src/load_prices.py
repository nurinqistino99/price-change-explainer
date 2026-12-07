"""Load and clean the SAP price conditions export (SAP_EXPORT_PRICE_CONDITIONS.csv)."""
import os
import pandas as pd
from config import exports_dir
from load_sap import to_number
from safe_files import read_text_table


def load_price_conditions():
    df = read_text_table(
        os.path.join(exports_dir(), "SAP_EXPORT_PRICE_CONDITIONS.csv"),
        sep=";", skiprows=4, encoding="utf-8-sig",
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