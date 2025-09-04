# Broker2 API (FastAPI)

## Quick start

1. Create and activate a virtualenv (recommended)
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Run the server:

```bash
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

4. Open docs: http://localhost:8000/docs

## Testing endpoints quickly

- Shell script with many sample calls:

```bash
bash scripts/test_api.sh
```

- HTTP client file (VS Code/IntelliJ/HTTPie-compatible): `requests.http`
  - Open the file and execute the request blocks individually.
