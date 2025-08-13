## FastAPI Invoicer

Minimal FastAPI service to preview invoice totals and generate a PDF invoice.

- API docs: `http://127.0.0.1:8000/docs`
- Sample payload: `app/invoice.sample.json`
- Requires: Python 3.13+

### Run with uv (recommended)

If you don't have `uv`, see the [uv docs](https://docs.astral.sh/uv/) or install via `pipx install uv`.

```bash
# from repo root
uv sync              # installs from pyproject.toml / uv.lock
uv run uvicorn app.main:app --reload --port 8000
```

### Run with pip

```powershell
# from repo root (Windows PowerShell)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

### Quick checks

Health check:

```powershell
curl http://127.0.0.1:8000/health
```

Interactive docs (Swagger UI): open `http://127.0.0.1:8000/docs` in your browser.

### Example requests

Preview totals (no file is written):

```powershell
# Using curl
curl -s -X POST "http://127.0.0.1:8000/invoices/preview" ^
  -H "Content-Type: application/json" ^
  --data-binary "@app/invoice.sample.json"

# Using PowerShell's Invoke-RestMethod
Invoke-RestMethod -Uri "http://127.0.0.1:8000/invoices/preview" -Method Post `
  -ContentType "application/json" -InFile "app\invoice.sample.json"
```

Generate PDF and save to `invoice.pdf`:

```powershell
curl -s -X POST "http://127.0.0.1:8000/invoices/pdf" ^
  -H "Content-Type: application/json" ^
  --data-binary "@app/invoice.sample.json" -o invoice.pdf
```

### Notes

- The service expects amounts as strings in JSON (e.g., "75.00"); totals are returned as strings.
- Adjust `--port` as needed. Remove `--reload` in production.


