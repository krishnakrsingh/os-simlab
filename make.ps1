param([string]$Target = "check")

$py = ".venv\Scripts\python.exe"
if (-not (Test-Path $py)) { $py = "python" }

switch ($Target.ToLower()) {
    "install" {
        python -m venv .venv
        & ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    }
    "test"  { & $py -m pytest -q }
    "cov"   { & $py -m pytest --cov=ossim --cov-report=term-missing }
    "lint"  { & $py -m ruff check . }
    "check" {
        & $py -m ruff check .
        if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
        & $py -m pytest -q
        exit $LASTEXITCODE
    }
    "run"   { & $py -m streamlit run app/streamlit_app.py }
    default { Write-Error "Unknown target: $Target. Use install, test, cov, lint, check, run."; exit 2 }
}
