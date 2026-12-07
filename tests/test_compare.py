"""The comparison, supplier effects and flags. All done in code, never by the AI."""
import pandas as pd
import pytest

from compare_bom import VAGUE, compare, price_conflicts, reasons_for
from costing import load_shared, supplier_effects
from load_pricelists import load_pricelists


@pytest.fixture(scope="module")
def cmp_():
    return compare("200001")


@pytest.fixture(scope="module")
def pl():
    return load_pricelists()


def test_totals_match_both_sources(cmp_):
    m, total = cmp_
    # 58.0214 = Summary sheet 'Total' of OldBOM_FY2025_200001; 61.6005 = SAP 'Material cost' line
    assert m["ext_old"].sum() == pytest.approx(58.0214, abs=1e-4)
    assert m["ext_new"].sum() == pytest.approx(61.6005, abs=1e-4)
    assert total == pytest.approx(3.5791, abs=1e-4)


def test_shares_add_up_to_100_percent(cmp_):
    m, total = cmp_
    assert m["delta"].sum() == pytest.approx(total)
    assert m["share_of_change_pct"].sum() == pytest.approx(100.0)


def test_largest_contributor_first(cmp_):
    top = cmp_[0].iloc[0]
    assert top["item"] == "100018"
    assert top["delta"] == pytest.approx(1.2567, abs=1e-4)
    assert top["status"] == "UP"


def test_supplier_effects_add_up_to_the_item_change(cmp_):
    m, _ = cmp_
    shared = load_shared()
    for _, r in m[m["status"] != "same"].iterrows():
        effects = supplier_effects("200001", r["item"], float(r["qty_new"]), shared)
        assert sum(e["effect"] for e in effects) == pytest.approx(r["delta"], abs=5e-4)


def test_blank_reasons_give_no_reason_recorded(pl):
    rows = reasons_for("100012", pl)  # COPPER HEATING COIL: all 2026 remarks blank
    assert rows and all(r["flag"] == "NO REASON RECORDED" for r in rows)


def test_sap_excel_conflict_is_flagged(pl):
    rows = reasons_for("100018", pl)
    warn = [w for r in rows for w in r["warnings"] if "SAP/EXCEL CONFLICT" in w]
    assert len(warn) == 1 and "2.46" in warn[0] and "2.64" in warn[0]


def test_conflicts_ignore_sap_rounding(pl):
    # Excel keeps 4 decimals, SAP shows 2: 0.1195 vs 0.12 is rounding, not a conflict
    assert ("100005", "STUTTGART TECHNIK KOMPONENTEN GMBH", pd.Timestamp("2026-01-01").date()) \
        not in price_conflicts(pl)


def test_unsure_remark_is_flagged(pl):
    rows = reasons_for("100018", pl)
    unsure = [r for r in rows if r["reason"].endswith("?")]
    assert unsure and all(any("unsure" in w for w in r["warnings"]) for r in unsure)


def test_every_reason_points_to_file_sheet_and_row(pl):
    for r in reasons_for("100009", pl):
        assert r["source"].count("|") == 2 and "row" in r["source"]


@pytest.mark.parametrize("text", ["", "-", "no change ?", "unchanged", "tbc", "competitive pricing"])
def test_vague_reasons_are_not_reasons(text):
    assert text in VAGUE