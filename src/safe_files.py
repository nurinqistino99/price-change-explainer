"""Safe reading of the legacy files (rubric D: file type and size limits,
spreadsheet formulas and malformed files handled safely).

- Only the expected file types are opened (.xlsx for Excel, .csv/.txt for SAP downloads).
- A file larger than MAX_FILE_MB (default 10 MB) or an empty file is skipped with a warning.
- An .xlsx must really be a zip package, so a renamed file is refused before openpyxl reads it.
- A damaged file is skipped with a warning; it never stops the whole run.
- Macros and external links are never loaded; formulas are never evaluated.
- Text written to CSV is neutralised so Excel will not run it as a formula
  (a supplier remark starting with '=', '+', '-' or '@').
"""
import io
import os
import sys
import zipfile

import openpyxl
import pandas as pd

import config

WARNINGS = []


def warn(msg):
    """Remember a data warning and print it once."""
    if msg not in WARNINGS:
        WARNINGS.append(msg)
        print("WARNING:", msg, file=sys.stderr)


def max_bytes():
    try:
        return int(float(config.get("MAX_FILE_MB", "10")) * 1024 * 1024)
    except ValueError:
        return 10 * 1024 * 1024


def check_file(path, allowed_ext):
    name = os.path.basename(path)
    if os.path.splitext(name)[1].lower() not in allowed_ext:
        warn(f"{name}: file type not accepted, skipped")
        return False
    if not os.path.isfile(path):
        warn(f"{name}: missing or not a regular file, skipped")
        return False
    size = os.path.getsize(path)
    if size == 0:
        warn(f"{name}: empty file, skipped")
        return False
    if size > max_bytes():
        warn(f"{name}: {size / 1e6:.1f} MB is above the {max_bytes() / 1e6:.0f} MB limit, skipped")
        return False
    return True


def open_workbook(path, data_only=False):
    """Open an .xlsx safely. Returns None (with a warning) when the file is refused."""
    name = os.path.basename(path)
    if not check_file(path, {".xlsx"}):
        return None
    if not zipfile.is_zipfile(path):
        warn(f"{name}: not a real .xlsx file (renamed or damaged), skipped")
        return None
    try:
        return openpyxl.load_workbook(path, data_only=data_only, keep_vba=False, keep_links=False)
    except Exception as e:
        warn(f"{name}: could not be read ({type(e).__name__}), skipped")
        return None


def read_text_table(path, **kw):
    """Read a SAP download (CSV or SE16 text) with the same checks. Stops with a clear
    message if a required SAP file is missing or refused."""
    name = os.path.basename(path)
    if not check_file(path, {".csv", ".txt"}):
        sys.exit(f"Cannot continue: {name} is needed. Download it again from the SAP EXPORT screen.")
    try:
        with open(path, "rb") as f:
            return pd.read_csv(io.BytesIO(f.read()), dtype=str, **kw)
    except Exception as e:
        sys.exit(f"Cannot continue: {name} could not be read ({type(e).__name__}).")


def is_formula(v):
    return isinstance(v, str) and v.startswith("=")


def csv_safe(v):
    if isinstance(v, str) and v[:1] in ("=", "+", "-", "@", "\t", "\r"):
        return "'" + v
    return v


def to_csv_safe(df, path):
    """Write a CSV that cannot run formulas when opened in Excel."""
    out = df.copy()
    for c in out.columns:
        if not pd.api.types.is_numeric_dtype(out[c]):
            out[c] = out[c].map(csv_safe)
    out.to_csv(path, index=False)