# Scoring Methodology & NLP Engines

Every candidate receives transparent component scores in `[0, 100]`, combined using normalized weights:

$$\text{Overall} = w_{\text{sim}} S_{\text{sim}} + w_{\text{req}} S_{\text{req}} + w_{\text{pref}} S_{\text{pref}} + w_{\text{exp}} S_{\text{exp}} + w_{\text{edu}} S_{\text{edu}}$$

## Default Weights

| Component | Default Weight | Computation |
| --- | ---: | --- |
| Text Similarity (`similarity`) | `0.40` | Depends on active engine (`lexical`, `semantic`, or `hybrid`) |
| Required Skills (`required_skills`) | `0.35` | `matched_required / total_required × 100` (100 if JD lists none) |
| Preferred Skills (`preferred_skills`) | `0.10` | `matched_preferred / total_preferred × 100` (100 if JD lists none) |
| Experience Fit (`experience`) | `0.10` | `min(candidate_yrs / min_required_yrs, 1.0) × 100` |
| Education Fit (`education`) | `0.05` | Ordinal attainment comparison (`Diploma < Bachelor < Master < PhD`) |

Weights are automatically re-normalized to sum to `1.0` whenever adjusted in the UI slider panel or `.env`.

## Similarity Engines

1. **`lexical` (TF-IDF + BM25Plus)**
   - **TF-IDF:** 1–2 gram vectorizer with sublinear term frequency and English stopword removal; cosine similarity mapped `[0, 1] → [0, 100]`.
   - **BM25Plus:** Uses the job description as an anchor document inside the corpus with lower-bounded positive IDF so small/homogeneous resume sets stay accurate, blended 60% normalized BM25 + 40% unique query-term coverage.
   - **Combined Lexical:** `0.50 × TF-IDF + 0.50 × BM25`.
2. **`semantic` (`sentence-transformers`)**
   - Encodes JD and resumes into L2-normalized dense embeddings via `EmbeddingBackend` (default `sentence-transformers/all-MiniLM-L6-v2`).
   - Computes cosine similarity clamped to `[0, 1]` and scaled to `[0, 100]`.
3. **`hybrid`**
   - Blends `0.65 × Semantic + 0.35 × Lexical`, balancing paraphrase understanding with exact technical keyword recall.
4. **`auto`**
   - Uses `hybrid` when `sentence-transformers` is installed and the model initializes cleanly; otherwise gracefully falls back to `lexical` with a transparent notice.

## Match Bands

| Score Range | Label |
| --- | --- |
| `80 – 100` | Strong Match |
| `65 – 79.9` | Good Match |
| `50 – 64.9` | Partial Match |
| `0 – 49.9` | Low Match |

## Experience Interval Merging

Date ranges (`Jan 2021 - Dec 2022`, `2022 - Present`) are converted to month intervals and merged before summing so concurrent roles or overlapping freelance periods are never double-counted.

## Limitations & Responsible Use

ATS matching is a **decision-support** signal, not an automated hiring decision. Always combine quantitative rankings with structured human review. Use **Blind Screening Mode** when reducing identity bias during initial triage.
