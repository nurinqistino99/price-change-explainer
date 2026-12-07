"""One settings loader for everyone.
Order: environment variables (also filled from .env) -> settings.json in the user's data folder.
Setting names are the same as in .env.example. Nothing here prints the API key."""
import json
import os
import sys

APP_NAME = "PriceChangeExplainer"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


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


def settings_path():
    """%APPDATA%\\PriceChangeExplainer\\settings.json (written by the installed app later)."""
    base = os.environ.get("APPDATA") or os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(base, APP_NAME, "settings.json")


def get(name, default=None):
    if os.environ.get(name):
        return os.environ[name]
    try:
        with open(settings_path(), encoding="utf-8") as f:
            v = json.load(f).get(name)
        if v:
            return str(v)
    except (OSError, ValueError):
        pass
    return default


def _folder(name, what):
    path = get(name)
    if not path or not os.path.isdir(path):
        sys.exit(f"Set {name} in .env to the folder with {what} (now: {path!r}).")
    return path


def exports_dir():
    return _folder("SAP_EXPORTS", "the SAP export files")


def company_dir():
    return _folder("SAP_COMPANY", "the company's Excel files")


load_env_file()