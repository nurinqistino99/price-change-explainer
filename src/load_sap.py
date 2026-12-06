"""Load and clean the SAP costed BOM export (SAP_EXPORT_COSTED_BOM.csv)."""
import os
import pandas as pd

EXPORTS = os.environ.get(
    "SAP_EXPORTS", r"C:\Users\thund\Desktop\capstone_project\Capstone1_student\exports"
)


def to_number(s):
    """Convert SAP number text to float.
    '0,70012' -> 0.70012 ; '3,45-' -> -3.45 ; '' -> None
    """
    if s is None or str(s).strip() == "":
        return None
    s = str(s).strip()
    negative = s.endswith("-")  # SAP puts the minus sign at the end
    s = s.rstrip("-").replace(".", "").replace(",", ".")
    return -float(s) if negative else float(s)


def load_costed_bom():
    df = pd.read_csv(
        os.path.join(EXPORTS, "SAP_EXPORT_COSTED_BOM.csv"),
        sep=";", skiprows=4, dtype=str, encoding="utf-8-sig",
    ).fillna("")
    # Drop the dashed separator row, page headers and blank rows
    df = df[df["Product"].str.strip().str.fullmatch(r"\d+")].copy()
    # Remove leading zeros from IDs
    for c in ["Product", "Item", "Component"]:
        df[c] = df[c].str.strip().str.lstrip("0")
    for c in ["Product description", "Component description"]:
        df[c] = df[c].str.strip()
    for c in ["Qty", "Unit cost", "Value"]:
        df[c] = df[c].map(to_number)
    return df


if __name__ == "__main__":
    bom = load_costed_bom()
    print(bom.head(10).to_string())
    print("\nTotal rows:", len(bom))
    print("Products:", bom["Product"].nunique())
    print("\nCurrent cost per product (MYR):")
    print(bom.groupby("Product description")["Value"].sum().round(4))