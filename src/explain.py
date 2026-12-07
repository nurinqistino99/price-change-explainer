"""Explain why a product's cost changed, using an LLM on pre-calculated data.

All numbers come from compare_bom.py (code). The LLM only writes the summary.
If the LLM fails, a plain fallback answer is printed instead.

Usage:  python src\\explain.py 200001 [top_items]
Settings (.env, environment or the app's settings.json): LLM_API_KEY, LLM_MODEL, LLM_BASE_URL
explain_product() is used by both this command and the local web page (app.py).
"""
import json
import os
import re
import sys
import time
import urllib.error
import urllib.request

import pandas as pd

import config
from compare_bom import compare, products, reasons_for
from load_pricelists import load_pricelists
from costing import load_shared, supplier_effects

ROOT = config.ROOT
PROMPT_FILE = os.path.join(ROOT, "prompts", "explain_v2.txt")
LOG_FILE = os.path.join(config.writable_dir("logs"), "run_log.jsonl")


def load_env():
    config.load_env_file()


def build_payload(product, top):
    """All facts for one product, worked out in code. top=0 means every changed item."""
    cmp_, total = compare(product)
    if cmp_.empty:
        raise ValueError(f"Product {product} is not in the SAP costed BOM or the old product BOM")
    pl = load_pricelists()
    shared = load_shared()
    changed = cmp_[cmp_["status"] != "same"]
    if top:
        changed = changed.head(top)
    rid = 0
    items = []
    for _, r in changed.iterrows():
        rows = []
        for x in reasons_for(r["item"], pl):
            rid += 1
            rows.append({"id": f"R{rid}", "supplier": x["supplier"], "date": str(x["date"]),
                         "price": x["price"], "currency": x["cur"],
                         "reason": x["reason"], "flag": x["flag"], "source": x["source"],
                         "warnings": x["warnings"]})
        qty = r["qty_new"] if not pd.isna(r["qty_new"]) else r["qty_old"]
        items.append({"item": r["item"], "description": r["description"],
                      "old_cost": round(r["ext_old"], 4), "new_cost": round(r["ext_new"], 4),
                      "delta": round(r["delta"], 4),
                      "share_of_change_pct": round(r["share_of_change_pct"], 1),
                      "status": r["status"], "rows": rows,
                      "suppliers": supplier_effects(product, r["item"], float(qty), shared)})
    names = dict(products())
    return {"product": product, "description": names.get(product, ""),
            "old_total": round(cmp_["ext_old"].sum(), 4),
            "new_total": round(cmp_["ext_new"].sum(), 4), "change": round(total, 4),
            "items_up": int((cmp_["status"] == "UP").sum()),
            "items_down": int((cmp_["status"] == "DOWN").sum()),
            "items_total": int(len(cmp_)),
            "items": items}


def fallback_text(p):
    out = [f"Product {p['product']}: {p['old_total']} -> {p['new_total']} MYR ({p['change']:+})", ""]
    for it in p["items"]:
        out.append(f"{it['item']} {it['description']}: {it['delta']:+} MYR "
                   f"({it['share_of_change_pct']}% of change, {it['status']})")
        for s in it.get("suppliers", []):
            if abs(s["effect"]) >= 0.00005:
                note = f" ({s['note']})" if s["note"] else ""
                out.append(f"   effect of {s['supplier']}: {s['effect']:+} MYR{note}")
        good = [r for r in it["rows"] if r["flag"] == "ok"]
        if not good:
            out.append("   No reason recorded")
        for r in good:
            out.append(f"   {r['supplier']} {r['date']}: '{r['reason']}' [{r['id']}] ({r['source']})")
            for w in r.get("warnings", []):
                out.append(f"      ! {w}")
    return "\n".join(out)


def call_llm(system, payload):
    key = config.get("LLM_API_KEY")
    if not key:
        raise RuntimeError("no AI key set")
    base = config.get("LLM_BASE_URL").rstrip("/")
    body = json.dumps({
        "model": config.get("LLM_MODEL"),
        "messages": [{"role": "system", "content": system},
                     {"role": "user", "content": json.dumps(payload, ensure_ascii=False)}],
    }).encode()
    req = urllib.request.Request(base + "/chat/completions", data=body, headers={
        "Content-Type": "application/json",
        "Authorization": "Bearer " + key})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=60) as resp:
                data = json.load(resp)
            break
        except urllib.error.HTTPError as e:
            msg = f"HTTP {e.code}: {e.read().decode()[:300]}"
            # temporary errors: wait and try again
            if e.code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(3 * (attempt + 1))
                continue
            raise RuntimeError(msg) from None
    return data["choices"][0]["message"]["content"], data.get("usage", {})


def check_citations(text, payload):
    """Every cited row id must exist in the data we sent."""
    valid = {r["id"] for it in payload["items"] for r in it["rows"]}
    cited = set(re.findall(r"\bR\d+\b", text))
    return sorted(cited - valid)


def check_numbers(text, payload):
    """Numbers in the AI text must already exist in the data we sent."""
    allowed = set(re.findall(r"\d+(?:\.\d+)?", json.dumps(payload)))
    found = re.findall(r"\d+(?:\.\d+)?", re.sub(r"\bR\d+\b", "", text))
    return sorted({n for n in found if n not in allowed})


def log_run(entry):
    os.makedirs(os.path.dirname(LOG_FILE), exist_ok=True)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def explain_product(product, top=5, use_ai=True):
    """Every changed item is shown; the AI summarises the `top` largest.
    Returns a dict used by main() and by the web page."""
    full = build_payload(product, 0)
    payload = {**full, "items": full["items"][:top]}  # what the AI sees (same row ids)
    result = {"payload": full, "facts": fallback_text(full), "ai_summary": None,
              "status": "no_ai", "message": "", "usage": {}, "seconds": 0.0}
    if not use_ai:
        return result
    t0 = time.time()
    try:
        system = open(PROMPT_FILE, encoding="utf-8").read()
        ai, usage = call_llm(system, payload)
        bad, badn = check_citations(ai, payload), check_numbers(ai, payload)
        if bad or badn:
            result.update(status="rejected", usage=usage,
                          message=f"AI summary rejected: unknown rows {bad}, numbers not in data {badn}")
        else:
            result.update(status="ok", ai_summary=ai, usage=usage)
    except Exception as e:
        result.update(status="error", message=f"AI unavailable: {e}. Showing raw reasons.")
    result["seconds"] = round(time.time() - t0, 2)
    log_run({"product": product, "model": config.get("LLM_MODEL"), "status": result["status"],
             "seconds": result["seconds"], "tokens": result["usage"], "input": payload,
             "output": result["ai_summary"] or result["message"]})
    return result


def main():
    product = sys.argv[1] if len(sys.argv) > 1 else "200001"
    top = int(sys.argv[2]) if len(sys.argv) > 2 else 5
    r = explain_product(product, top)
    text = r["facts"]
    if r["status"] == "ok":
        text += "\n\nSummary by theme (AI):\n" + r["ai_summary"]
    elif r["message"]:
        text += f"\n\n({r['message']})"
    print(text)
    print(f"\n[{r['status']}, {r['seconds']}s, tokens: {r['usage']}]")


if __name__ == "__main__":
    main()