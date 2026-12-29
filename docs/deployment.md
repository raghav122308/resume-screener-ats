# Deployment Guide

## Option 1: Docker Container

```bash
docker build -t resume-screener-ats:0.1.0 .
docker run --rm -p 8501:8501 \
  -e ATS_BLIND_SCREENING_DEFAULT=true \
  -v ats_data:/app/data \
  resume-screener-ats:0.1.0
```

Verify container health at `http://localhost:8501/_stcore/health`.

## Option 2: Streamlit Community Cloud

1. Push your fork to GitHub.
2. In Streamlit Community Cloud, select repository `raghav122308/resume-screener-ats`, branch `main`, entrypoint `app.py`.
3. Dependencies install automatically from `requirements.txt` (fast lexical engine, small memory footprint).
4. Optional environment variables (`ATS_*`) can be configured in the app's Secrets panel.

## Production Hardening Checklist

- Keep `enableXsrfProtection = true`, `gatherUsageStats = false`, and `showErrorDetails = "none"` in `.streamlit/config.toml`.
- Mount TLS termination in front of port `8501` via a reverse proxy.
- Enable `ATS_BLIND_SCREENING_DEFAULT=true` when exposing screening views to review panels.
- Set `ATS_EMBEDDING_LOCAL_ONLY=true` in air-gapped networks with pre-staged model weights.
