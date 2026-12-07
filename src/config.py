"""One settings loader for everyone (SUBMISSION.md 3.3 rule 6).

Order: environment variables (developers; also filled from .env) -> settings.json in the user's
data folder (installed program; written by the first-run pop-up) -> defaults.
Setting names are the same as in .env.example. Nothing here prints or logs the API key.
"""
import json
import os
import sys

APP_NAME = "PriceChangeExplainer"

# Folder holding prompts/, sample_data/ and web/. In the installed program (PyInstaller)
# these files are unpacked into sys._MEIPASS; from source it is the repository root.
if getattr(sys, "frozen", False):
    ROOT = getattr(sys, "_MEIPASS", os.path.dirname(sys.executable))
else:
    ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

SAMPLE_EXPORTS = os.path.join(ROOT, "sample_data", "exports")
SAMPLE_COMPANY = os.path.join(ROOT, "sample_data", "company_files")

DEFAULTS = {"LLM_MODEL": "gpt-6-luna", "LLM_BASE_URL": "https://api.openai.com/v1", "MAX_FILE_MB": "10"}
KNOWN = ("LLM_API_KEY", "LLM_MODEL", "LLM_BASE_URL", "SAP_EXPORTS", "SAP_COMPANY", "USE_SAMPLE_DATA",
         "MAX_FILE_MB")


def load_env_file():
    """Developers: .env in the repository root. Never overrides a real environment variable."""
    path = os.path.join(ROOT, ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                if v.strip():
                    os.environ.setdefault(k.strip(), v.strip())


def user_data_dir():
    """%APPDATA%\\PriceChangeExplainer (Windows) or ~/.config/PriceChangeExplainer."""
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return d


def settings_path():
    return os.path.join(user_data_dir(), "settings.json")


def read_settings():
    try:
        with open(settings_path(), encoding="utf-8") as f:
            return {k: str(v) for k, v in json.load(f).items() if k in KNOWN}
    except (OSError, ValueError):
        return {}


def save_settings(values):
    """Used by the first-run pop-up. Writes only known setting names."""
    data = read_settings()
    data.update({k: str(v) for k, v in values.items() if k in KNOWN and v is not None})
    tmp = settings_path() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    os.replace(tmp, settings_path())


def get(name, default=None):
    if os.environ.get(name):
        return os.environ[name]
    v = read_settings().get(name)
    if v:
        return v
    return DEFAULTS.get(name, default)


def use_sample():
    return str(get("USE_SAMPLE_DATA", "")).lower() in ("1", "true", "yes")


def _folder(name, what, sample):
    if use_sample():
        return sample
    path = get(name)
    if not path:
        return sample  # nothing set: use the built-in sample (a fresh clone works at once)
    if not os.path.isdir(path):
        sys.exit(f"Set {name} in .env to the folder with {what} (now: {path!r}).")
    return path


def exports_dir():
    return _folder("SAP_EXPORTS", "the SAP export files", SAMPLE_EXPORTS)


def company_dir():
    return _folder("SAP_COMPANY", "the company's Excel files", SAMPLE_COMPANY)


def writable_dir(sub):
    """logs/ and data/: in the repository when run from source, in the user's data folder
    when installed (the install folder is read-only)."""
    base = user_data_dir() if getattr(sys, "frozen", False) else ROOT
    d = os.path.join(base, sub)
    os.makedirs(d, exist_ok=True)
    return d


def masked_key():
    k = get("LLM_API_KEY") or ""
    return ("*" * 8 + k[-4:]) if len(k) >= 8 else ""


def is_configured():
    folders = use_sample() or (get("SAP_EXPORTS") and get("SAP_COMPANY"))
    return bool(get("LLM_API_KEY")) and bool(folders)


load_env_file()