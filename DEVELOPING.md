# Developing Price Change Explainer

Users install the Windows installer (see README). This page is for developers.

## Needs

- Windows 10/11 (macOS and Linux also work for development), **Python 3.12 or later**, Git.
- For the installer only: Inno Setup 6 on Windows.

## Run from source (Windows PowerShell)

```powershell
git clone https://github.com/nurinqistino99/price-change-explainer.git
cd price-change-explainer
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
Copy-Item .env.example .env      # then fill in LLM_API_KEY; never share or commit this file
```

Point it at the data in `.env` (or leave both empty to use `sample_data/`):

```
SAP_EXPORTS=C:\...\Capstone1_student\exports
SAP_COMPANY=C:\...\Capstone1_student\company_files
```

Start the page: `python src\launcher.py`, then open the address it prints (normally http://127.0.0.1:8765/).

Command line:

| Command | What it does |
| --- | --- |
| `python src\compare_bom.py 200001` | Comparison and reasons, no AI; writes `data\compare_200001.csv` |
| `python src\explain.py 200001` | Full answer with the AI summary; logs the call |
| `python src\try_bad_files.py` | Shows how renamed, empty, too large and formula files are handled |
| `python src\evaluate.py` | Evaluation on the unseen products 200002-200012 (two AI calls per product) |
| `$env:LLM_MODEL="gemini-3.5-flash-lite"; python src\evaluate.py` | Same with the second model (set `LLM_BASE_URL` too) |
| `python src\check_cases.py` | Checks every shown reason against its Excel cell |
| `python src\cost_report.py 200` | Cost per question from the run log |
| `python src\verify_cost.py`, `verify_pl.py`, `verify_fx.py` | How SAP's costing rule was found |
| `python sample_data\make_sample.py <exports> <company_files>` | Rebuild the sample |

## Tests

```powershell
python -m pytest -q
```

The tests use `sample_data/` and replace the AI with a fake function, so they never call the AI service and cost
nothing (42 tests). They cover cleaning, unsafe files, formulas, CSV injection, totals, supplier effects, flags,
the answer checks, fallback, logging without the key, and the page's protections. CI (`.github/workflows/ci.yml`) runs them on
every push.

## Build the installer

On Windows, from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File installer\build.ps1 -Version 1.0.0
```

This runs the tests, builds `dist\PriceChangeExplainer\` with PyInstaller
(`installer/price_change_explainer.spec`), checks that no `.env` or key-like text is inside, and builds
`dist\PriceChangeExplainer-Setup-1.0.0.exe` with Inno Setup (`installer/setup.iss`).
Automatically: push a tag (`git tag v1.0.0; git push origin v1.0.0`) and `.github/workflows/release.yml` builds it
on a Windows runner and attaches it to the Release.

Test it on a clean Windows machine (no Python, Node.js or Docker): install from the Release page, check the
first-run pop-up, a wrong key is rejected, the sample works, settings stay after a restart, uninstall asks about data.

## Working rules

- Work on a branch, merge through a pull request; small commits.
- Never commit `.env`, a key, installer files or the company's files. Before every push both must print nothing:

  ```powershell
  git ls-files | Select-String -Pattern '(^|/)\.env$'
  git grep -n -I -E "sk-[A-Za-z0-9_-]{20,}"
  ```
- A pull request says what changed and how you checked it. If an endpoint, port or permission changes, update
  ARCHITECTURE.md in the same pull request.

## Where things live

| To change | Edit |
| --- | --- |
| The prompt | add `prompts/explain_vN.txt`, change `PROMPT_FILE` in `src/explain.py`, re-run `src/evaluate.py` |
| Settings and where they are stored | `src/config.py` |
| File limits, formula handling | `src/safe_files.py` |
| Reading a new price-list layout | `src/load_pricelists.py` (`COLUMN_WORDS`) |
| Old BOM sheet layout | `src/load_oldbom.py` |
| Vague reasons, SAP/Excel conflicts, unsure remarks | `src/compare_bom.py` |
| Costing rule and supplier effect | `src/costing.py` |
| AI call, answer checks, logging | `src/explain.py` |
| The page | `src/app.py`, `src/web/` |
| Installer | `installer/`, `.github/workflows/release.yml` |
