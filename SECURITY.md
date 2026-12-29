# Security Policy

## Supported Versions

| Version | Supported          |
| ------- | ------------------ |
| 0.1.x   | :white_check_mark: |

## Reporting a Vulnerability

Please **do not** disclose security vulnerabilities in public GitHub issues.

Report vulnerabilities privately via **GitHub Security Advisories**:
`https://github.com/raghav122308/resume-screener-ats/security/advisories/new`

Include:

- A clear description of the vulnerability and potential impact
- Steps to reproduce or a minimal proof-of-concept using **synthetic** data
- Affected version, Python version, and operating system

You can expect an acknowledgment within **72 hours** and a status update
with remediation plans within **7 days**.

## Security Design & Threat Model

This application processes **untrusted uploaded documents** (resumes and job
descriptions). Key built-in defenses include:

1. **Strict file validation**
   - Extension allowlist: `.pdf`, `.docx`, `.txt`, `.md`
   - Magic-byte sniffing (PDF `%PDF-`, DOCX ZIP `PK\x03\x04`, binary null-byte rejection for text)
   - Configurable size cap (`ATS_MAX_FILE_SIZE_MB`, default 5 MB) and batch cap (`ATS_MAX_RESUMES_PER_RUN`, default 50)
   - Filename sanitization and path traversal rejection (`Path.resolve().is_relative_to(...)`)
2. **Parser abuse protection**
   - PDF page limit (`ATS_MAX_PDF_PAGES`, default 25) and extracted text cap (`ATS_MAX_TEXT_CHARS`, default 200,000)
   - DOCX zip-bomb guardrails (max uncompressed size 25 MB, max 1,000 entries, max compression ratio 100:1, path traversal entry blocking)
   - No `eval`, `exec`, `pickle`, unsafe YAML loading, or shell command execution
3. **Output & rendering hardening**
   - All user-derived strings rendered in custom HTML badges are escaped with `html.escape()`
   - CSV exports neutralize formula injection (`=`, `+`, `-`, `@`, `\t`, `\r` prefixes escaped with `'`)
   - Streamlit XSRF protection enabled and stack-trace leakage disabled (`showErrorDetails = "none"`)
4. **Database & privacy safeguards**
   - 100% parameterized SQLite queries (`?` placeholders) with foreign keys enabled
   - Warehouse dimension tables store SHA-256 content hashes instead of raw resume text or unmasked emails
   - Built-in **Blind Screening Mode** masks candidate names, emails, phones, and profile URLs
5. **Supply-chain & CI security**
   - Automated `bandit` SAST, `pip-audit` dependency vulnerability scan, GitHub CodeQL, and Dependabot updates
   - Zero hardcoded credentials or external telemetry (`gatherUsageStats = false`)
   - Optional `ATS_EMBEDDING_LOCAL_ONLY=true` mode prevents runtime model downloads

## Temporary Dependency Waivers

| Advisory | Package | Current Pin | Justification & Sunset |
| --- | --- | --- | --- |
| `GHSA-rr9w-vmjp-9cg9` | `pillow` | `13.0.0` | Affects `PIL.ImageMath` in latest PyPI release (`13.0.0`; upstream fix pending in `13.1.0`). This app never invokes `ImageMath` or decodes untrusted raster images via Pillow (transitive dependency of `streamlit`). Remove waiver in CI once Dependabot bumps `pillow` to `>=13.1.0`. |

## Synthetic Data Notice

All sample files under `sample_data/` and test fixtures are 100% synthetic and
use reserved `@example.com` addresses and placeholder phone numbers.
