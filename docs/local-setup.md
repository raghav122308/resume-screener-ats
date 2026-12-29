# Local Setup Guide

## Requirements

- Python **3.11+** (tested across 3.11–3.14)
- Git
- Optional: Docker Desktop, or PyTorch + `sentence-transformers` for dense semantic embeddings

## Windows (PowerShell)

```powershell
git clone https://github.com/raghav122308/resume-screener-ats.git
cd resume-screener-ats
python -m venv .venv
.\.venv\Scripts\Activate.ps1
.\scripts\dev.ps1 dev
```

Copy environment defaults (optional):

```powershell
Copy-Item .env.example .env
```

Run the app or full check suite:

```powershell
.\scripts\dev.ps1 run
.\scripts\dev.ps1 cli
.\scripts\dev.ps1 all
```

## Linux / macOS

```bash
git clone https://github.com/raghav122308/resume-screener-ats.git
cd resume-screener-ats
python -m venv .venv
source .venv/bin/activate
make dev
cp .env.example .env
make run
```

## Enabling `sentence-transformers` (Optional)

The default install uses TF-IDF + BM25Plus for instant offline startup. To enable dense bi-encoder semantic matching:

```bash
pip install -r requirements-semantic.txt
```

Set `ATS_EMBEDDING_LOCAL_ONLY=true` in `.env` if you have pre-cached a Hugging Face model and want zero network calls at runtime.

## Generating a Hash-Pinned Lockfile

When updating dependencies in `requirements.txt`, run:

```powershell
.\scripts\generate_lock.ps1
```

(Uses `uv pip compile --generate-hashes` if `uv` is installed, otherwise `pip-compile --generate-hashes`.)

## Troubleshooting

- **`pypdf` extracts little text:** The parser automatically falls back to `PyMuPDF` (`fitz`). Image-only scanned PDFs raise a clear validation error because OCR is intentionally out of scope.
- **Model download blocked on restricted networks:** Keep the engine on `lexical` or pre-cache a local model and set `ATS_EMBEDDING_LOCAL_ONLY=true`.
- **SQLite file locked on Windows:** Close any external DB viewers before re-running CLI writes.
