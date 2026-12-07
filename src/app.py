"""Local web page for procurement: choose a product, read why its cost changed.

Runs only on this computer (127.0.0.1), started by launcher.py. The page never receives the AI
key back; supplier text is shown as plain text only.
"""
import hashlib
import json
import math
import os
import secrets
import sys
import threading
import time
import urllib.error
import urllib.request

from flask import Flask, Response, abort, jsonify, request, send_from_directory

import config
import explain
import safe_files
from compare_bom import compare, products

WEB = os.path.join(config.ROOT, "web") if getattr(sys, "frozen", False) else \
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "web")

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 64 * 1024  # requests are small JSON only
CSRF = secrets.token_urlsafe(32)  # new random token each start; only our own page knows it
_tested = set()  # fingerprints of (key, model, address) whose test passed
_lock = threading.Lock()


# ---------- protection ----------

@app.before_request
def local_only():
    """Only this computer, only through the page we served."""
    if request.remote_addr not in ("127.0.0.1", "::1"):
        abort(403)
    host = (request.host or "").rsplit(":", 1)[0].strip("[]")
    if host not in ("127.0.0.1", "localhost", "::1"):
        abort(403)  # another web site trying to reach this app (DNS rebinding)
    if request.method not in ("GET", "HEAD") and request.headers.get("X-CSRF-Token") != CSRF:
        abort(403)


@app.after_request
def security_headers(resp):
    resp.headers["Content-Security-Policy"] = (
        "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; "
        "connect-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'")
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["X-Frame-Options"] = "DENY"
    resp.headers["Referrer-Policy"] = "no-referrer"
    resp.headers["Cache-Control"] = "no-store"
    return resp


def clean(o):
    """Make data JSON-safe (NaN -> null, dates and numpy numbers -> plain values)."""
    if isinstance(o, dict):
        return {k: clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [clean(v) for v in o]
    if isinstance(o, float):
        return None if math.isnan(o) or math.isinf(o) else o
    if isinstance(o, (str, int, bool)) or o is None:
        return o
    if hasattr(o, "item"):
        return clean(o.item())
    return str(o)


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict):
        abort(400)
    return data


# ---------- settings and the first-run pop-up ----------

EXPORT_FILES = ["SAP_EXPORT_COSTED_BOM.csv", "SAP_EXPORT_PRICE_CONDITIONS.csv", "SE16_LFA1.txt", "SE16_TCURR.txt"]


def check_exports(path):
    if not path or not os.path.isdir(path):
        return False, "This folder does not exist."
    names = set(os.listdir(path))
    if not names:
        return False, "This folder is empty."
    missing = [f for f in EXPORT_FILES if f not in names]
    if missing:
        return False, (f"Found {len(EXPORT_FILES) - len(missing)} of the {len(EXPORT_FILES)} SAP files needed. "
                       f"Missing: {', '.join(missing)}. Download them from the SAP EXPORT screen.")
    return True, f"Found all {len(EXPORT_FILES)} SAP export files."


def check_company(path):
    if not path or not os.path.isdir(path):
        return False, "This folder does not exist."

    def count(sub):
        d = os.path.join(path, sub)
        return len([f for f in os.listdir(d) if f.lower().endswith(".xlsx")]) if os.path.isdir(d) else 0
    n_pl, n_ob = count("price_lists"), count("Old Product Bom")
    if not n_pl or not n_ob:
        return False, (f"Expected the folders 'price_lists' and 'Old Product Bom' with Excel files; "
                       f"found {n_pl} price lists and {n_ob} old BOM sheets.")
    return True, f"Found {n_pl} item price lists and {n_ob} old product BOM sheets."


def fingerprint(key, model, base):
    return hashlib.sha256(f"{key}\n{model}\n{base}".encode()).hexdigest()


def test_key(key, model, base):
    """One tiny request to the AI service. Returns (ok, plain-language message)."""
    req = urllib.request.Request(
        base.rstrip("/") + "/chat/completions",
        data=json.dumps({"model": model, "messages": [{"role": "user", "content": "Reply with OK"}]}).encode(),
        headers={"Content-Type": "application/json", "Authorization": "Bearer " + key})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            json.load(r)
        return True, "The key works."
    except urllib.error.HTTPError as e:
        if e.code in (401, 403):
            return False, "The AI service rejected this key. Check that you copied all of it."
        if e.code == 404:
            return False, "The model name or service address was not found. Check Advanced settings."
        if e.code == 429:
            return False, "The AI service says the account has no credit or is over its limit."
        return False, f"The AI service answered with an error (HTTP {e.code}). Try again later."
    except Exception:
        return False, "Could not reach the AI service. Check the internet connection and the address."


@app.get("/api/state")
def state():
    try:
        ok_e, msg_e = check_exports(config.exports_dir())
        ok_c, msg_c = check_company(config.company_dir())
    except SystemExit as e:  # a folder in the settings no longer exists
        ok_e = ok_c = False
        msg_e = msg_c = str(e)
    return jsonify({
        "configured": config.is_configured(), "use_sample": config.use_sample(),
        "masked_key": config.masked_key(), "model": config.get("LLM_MODEL"),
        "base_url": config.get("LLM_BASE_URL"),
        "exports": config.get("SAP_EXPORTS") or "", "company": config.get("SAP_COMPANY") or "",
        "exports_ok": ok_e, "exports_msg": msg_e, "company_ok": ok_c, "company_msg": msg_c,
        "settings_file": config.settings_path(),
    })


@app.post("/api/check-folder")
def check_folder():
    d = body()
    fn = check_exports if d.get("kind") == "exports" else check_company
    ok, msg = fn(str(d.get("path", "")).strip())
    return jsonify({"ok": ok, "message": msg})


@app.post("/api/pick-folder")
def pick_folder():
    """Opens the Windows folder picker (the server runs on the user's own PC)."""
    try:
        import tkinter
        from tkinter import filedialog
        root = tkinter.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        path = filedialog.askdirectory(title="Choose a folder")
        root.destroy()
        return jsonify({"path": path or ""})
    except Exception:
        return jsonify({"path": "", "message": "The folder picker is not available; type or paste the path."})


def _key_model_base(d):
    key = str(d.get("key") or "").strip() or (config.get("LLM_API_KEY") or "")
    model = str(d.get("model") or config.get("LLM_MODEL")).strip()
    base = str(d.get("base_url") or config.get("LLM_BASE_URL")).strip()
    return key, model, base


@app.post("/api/test-key")
def api_test_key():
    key, model, base = _key_model_base(body())
    if not key:
        return jsonify({"ok": False, "message": "Paste your AI service key first."})
    if not base.startswith("https://"):
        return jsonify({"ok": False, "message": "The service address must start with https://"})
    ok, msg = test_key(key, model, base)
    if ok:
        _tested.add(fingerprint(key, model, base))
    return jsonify({"ok": ok, "message": msg})


@app.post("/api/setup")
def setup():
    d = body()
    key, model, base = _key_model_base(d)
    if fingerprint(key, model, base) not in _tested:
        return jsonify({"ok": False, "message": "Press 'Test key' first; the key must pass the test."}), 400
    use_sample = bool(d.get("use_sample"))
    values = {"LLM_API_KEY": key, "LLM_MODEL": model, "LLM_BASE_URL": base,
              "USE_SAMPLE_DATA": "1" if use_sample else "0"}
    if not use_sample:
        exp, com = str(d.get("exports", "")).strip(), str(d.get("company", "")).strip()
        for ok, msg in (check_exports(exp), check_company(com)):
            if not ok:
                return jsonify({"ok": False, "message": msg}), 400
        values.update(SAP_EXPORTS=exp, SAP_COMPANY=com)
    with _lock:
        config.save_settings(values)
    return jsonify({"ok": True})


# ---------- the answer ----------

@app.get("/api/products")
def api_products():
    try:
        return jsonify([{"id": p, "description": d} for p, d in products()])
    except (Exception, SystemExit) as e:
        return jsonify({"error": f"Could not read the data folders ({e})."}), 500


@app.post("/api/explain")
def api_explain():
    d = body()
    product = str(d.get("product", "")).strip()
    if not product.isdigit() or len(product) > 18:
        return jsonify({"error": "Choose a product from the list."}), 400
    safe_files.WARNINGS.clear()
    t0 = time.time()
    try:
        r = explain.explain_product(product, top=5, use_ai=bool(d.get("use_ai", True)))
    except ValueError as e:
        return jsonify({"error": str(e)}), 404
    except SystemExit as e:
        return jsonify({"error": str(e)}), 500
    msg = r["message"]
    key_problem = r["status"] == "error" and any(s in msg for s in ("HTTP 401", "HTTP 403", "no AI key"))
    return jsonify(clean({
        "status": r["status"], "message": msg, "key_problem": key_problem,
        "ai_summary": r["ai_summary"], "payload": r["payload"], "facts": r["facts"],
        "seconds_total": round(time.time() - t0, 2), "seconds_ai": r["seconds"],
        "model": config.get("LLM_MODEL"), "data_warnings": list(safe_files.WARNINGS),
    }))


@app.get("/api/export/<product>.csv")
def export_csv(product):
    if not product.isdigit():
        abort(400)
    cmp_, _ = compare(product)
    path = os.path.join(config.writable_dir("data"), f"compare_{product}.csv")
    safe_files.to_csv_safe(cmp_, path)
    with open(path, encoding="utf-8") as f:
        return Response(f.read(), mimetype="text/csv",
                        headers={"Content-Disposition": f"attachment; filename=compare_{product}.csv"})


# ---------- the page ----------

@app.get("/")
def index():
    with open(os.path.join(WEB, "index.html"), encoding="utf-8") as f:
        return Response(f.read().replace("{{CSRF}}", CSRF), mimetype="text/html")


@app.get("/static/<name>")
def static_files(name):
    if name not in ("app.js", "style.css"):
        abort(404)
    return send_from_directory(WEB, name)


if __name__ == "__main__":
    from launcher import main
    main()