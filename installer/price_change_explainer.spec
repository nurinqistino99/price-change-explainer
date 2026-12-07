# PyInstaller build file. Run from the repository root:  pyinstaller installer/price_change_explainer.spec
# Builds dist/PriceChangeExplainer/ (one folder) with Python and every library inside.
# Bundled: the program, the page, the prompts and the small sample data.
# NOT bundled: .env, keys, logs, tests, the full company data.
import os

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))

datas = [
    (os.path.join(ROOT, "src", "web"), "web"),
    (os.path.join(ROOT, "prompts"), "prompts"),
    (os.path.join(ROOT, "sample_data", "exports"), os.path.join("sample_data", "exports")),
    (os.path.join(ROOT, "sample_data", "company_files"), os.path.join("sample_data", "company_files")),
]

a = Analysis(
    [os.path.join(ROOT, "src", "launcher.py")],
    pathex=[os.path.join(ROOT, "src")],
    datas=datas,
    hiddenimports=["app", "tkinter", "tkinter.filedialog"],
    excludes=["pytest", "matplotlib", "IPython", "notebook"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="PriceChangeExplainer",
    icon=os.path.join(ROOT, "installer", "app.ico"),
    console=True,  # the launcher window: closing it stops the system
)
coll = COLLECT(exe, a.binaries, a.datas, name="PriceChangeExplainer")
