"""The cleaning code reads the messy files correctly and safely."""
import os
import zipfile

import openpyxl
import pandas as pd
import pytest

import safe_files
from config import company_dir
from load_pricelists import load_pricelists, match_supplier, parse_date, parse_price
from load_sap import load_costed_bom, to_number


def test_sap_number_format():
    assert to_number("0,70012") == pytest.approx(0.70012)
    assert to_number("3,45-") == pytest.approx(-3.45)  # SAP puts the minus at the end
    assert to_number("1.000") == 1000
    assert to_number("") is None


def test_prices_and_dates_written_as_text():
    assert parse_price("CNY 3.74") == pytest.approx(3.74)
    assert parse_price(2.5) == 2.5
    assert parse_price("n/a") is None
    assert parse_date("01-Jan-27") == pd.Timestamp("2027-01-01")
    assert parse_date("01/10/2025") == pd.Timestamp("2025-10-01")  # day first


def test_supplier_names_matched_or_left_unknown():
    known = ["HO CHI MINH HARDWARE JSC", "HARMONI INDUSTRIAL SDN BHD"]
    assert match_supplier("Ho Chi", known) == "HO CHI MINH HARDWARE JSC"
    assert match_supplier("Harmoni Industrial", known) == "HARMONI INDUSTRIAL SDN BHD"
    assert match_supplier("Kedah Metalcraft", known) is None  # flagged later, never dropped


def test_costed_bom_total_matches_sap():
    bom = load_costed_bom()
    assert set(bom["Product"]) == {"200001"}
    assert bom["Value"].sum() == pytest.approx(61.6005, abs=1e-4)  # SAP 'Material cost' line


def test_every_price_row_keeps_its_source():
    pl = load_pricelists()
    assert len(pl) > 100
    assert pl["source_file"].str.startswith("PriceList_").all()
    assert (pl["source_row"] > 1).all()
    assert pl["date"].notna().all()


def test_reason_is_the_text_of_the_excel_cell():
    pl = load_pricelists()
    for _, r in pl[pl["reason"] != ""].sample(20, random_state=1).iterrows():
        wb = openpyxl.load_workbook(os.path.join(company_dir(), "price_lists", r["source_file"]))
        cells = [str(c.value).strip() for c in wb[r["source_sheet"]][r["source_row"]] if c.value is not None]
        assert r["reason"] in cells


# ---------- unsafe or broken files ----------

def test_renamed_file_is_refused(tmp_path):
    p = tmp_path / "PriceList_1_X.xlsx"
    p.write_text("this is not a spreadsheet")
    assert safe_files.open_workbook(str(p)) is None


def test_damaged_xlsx_is_refused(tmp_path):
    p = tmp_path / "broken.xlsx"
    with zipfile.ZipFile(p, "w") as z:
        z.writestr("hello.txt", "no workbook inside")
    assert safe_files.open_workbook(str(p)) is None


def test_wrong_type_empty_and_too_large(tmp_path, monkeypatch):
    exe = tmp_path / "virus.exe"
    exe.write_bytes(b"MZ")
    assert not safe_files.check_file(str(exe), {".xlsx"})
    empty = tmp_path / "empty.csv"
    empty.write_bytes(b"")
    assert not safe_files.check_file(str(empty), {".csv"})
    big = tmp_path / "big.csv"
    big.write_bytes(b"x" * 2_000_000)
    monkeypatch.setenv("MAX_FILE_MB", "1")
    assert not safe_files.check_file(str(big), {".csv"})


def test_formula_is_never_read_as_a_price(tmp_path, monkeypatch):
    (tmp_path / "price_lists").mkdir()
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.append(["Eff. Date", "Supplier", "Cur", "Price", "Reason"])
    ws.append(["01/01/2026", "MAJU TRADING SDN BHD", "MYR", "=B2*1.1", '=HYPERLINK("http://x")'])
    ws.append(["01/02/2026", "MAJU TRADING SDN BHD", "MYR", 2.5, "labour cost"])
    wb.save(tmp_path / "price_lists" / "PriceList_100016_TEST.xlsx")
    monkeypatch.setenv("SAP_COMPANY", str(tmp_path))
    pl = load_pricelists()
    f = pl[pl["formula"]]
    assert len(f) == 1 and pd.isna(f["price"].iloc[0]) and f["reason"].iloc[0] == ""
    assert pl.loc[~pl["formula"], "price"].iloc[0] == 2.5


def test_csv_cannot_run_formulas_in_excel(tmp_path):
    out = tmp_path / "x.csv"
    safe_files.to_csv_safe(pd.DataFrame({"reason": ["=cmd|' /C calc'!A0", "+1", "@SUM(A1)", "labour cost"]}), out)
    lines = out.read_text().splitlines()[1:]
    assert all(not l.startswith(("=", "+", "@")) for l in lines)
    assert "labour cost" in lines