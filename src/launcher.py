"""Start the local page and open the browser. Closing this window stops the system.

Installed system: the Start-menu / desktop shortcut runs this (PriceChangeExplainer.exe).
Developers: python src/launcher.py
"""
import os
import socket
import sys
import threading
import time
import webbrowser

from werkzeug.serving import make_server

PREFERRED_PORT = 8765


def free_port(preferred=PREFERRED_PORT):
    """The usual port if it is free, otherwise any free port."""
    for port in (preferred, 0):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            try:
                s.bind(("127.0.0.1", port))
                return s.getsockname()[1]
            except OSError:
                continue
    raise RuntimeError("no free port")


def main():
    from app import app
    import config
    port = int(os.environ.get("PCE_PORT") or free_port())
    server = make_server("127.0.0.1", port, app, threaded=True)
    url = f"http://127.0.0.1:{port}/"
    print("Price Change Explainer")
    print(f"  Open {url} in your browser (it should open by itself).")
    print(f"  Settings: {config.settings_path()}")
    print("  Close this window to stop the system.\n")
    if not os.environ.get("PCE_NO_BROWSER"):
        threading.Thread(target=lambda: (time.sleep(1.0), webbrowser.open(url)), daemon=True).start()
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.shutdown()


if __name__ == "__main__":
    sys.exit(main())