# Analytiverse Policy RAG

A lightweight, **grounded** question-answering system over the Analytiverse 2026
HR policy document. Every answer is built only from retrieved policy text, cites
its sources as `[S#]`, and the assistant **refuses** when the document does not
cover a question. Local and cloud providers are pluggable; a CLI and a minimal
web UI share one core.

---

## Why grounded RAG

A general LLM will happily invent a maternity-leave duration. For an HR policy
assistant that is unacceptable — answers must be traceable to the document.
This system enforces that with:

1. **Retrieval** — the question is embedded and matched against section-aware
   chunks of the PDF in a vector store.
2. **A relevance gate (layer-1 refusal)** — if the best match is too weak, the
   system refuses *without ever calling the LLM*.
3. **Grounded generation** — the LLM answers at `temperature=0` using only the
   retrieved sources, citing each claim as `[S#]`.
4. **Citation enforcement (layer-2 refusal)** — an answer that emits the refusal
   sentence, or that contains no citation, is suppressed as ungrounded.

## Architecture

```
                      ┌─────────────┐
   PDF ──> load ──> chunk ──> embed ──> Chroma (persistent, per-model collection)
                                                  │
 question ─> embed ─> top-k query ─> relevance gate ─> [refuse if weak]
                                                  │
                                          numbered context (+ source map)
                                                  │
                                  LLM (temp=0, grounded prompt) ─> answer + [S#]
                                                  │
                                  parse citations ─> [refuse if uncited]
                                                  │
                                          Answer{text, citations, refused}
                            shared by  ──>  CLI   and   FastAPI web UI
```

### Key design decisions

| Concern | Decision | Rationale |
|---|---|---|
| Chunking | Section-aware on the `N` / `N.N` / `N.N.x` numbering; one leaf = one chunk, with a policy→section→leaf breadcrumb embedded in the text | Aligns chunks with how the policy is actually structured; breadcrumb makes each chunk self-describing for retrieval |
| Table of contents | Detected by heading density and skipped | The PDF's first pages are a TOC (headings, no bodies, and even a numbering typo); parsing it would create empty/duplicate chunks |
| Tables | The leave-eligibility table is emitted as a standalone chunk | Preserves tabular meaning instead of mangling it into prose |
| Chunk ids | Deterministic `sha256(section_id + text)[:16]` | Re-ingesting is idempotent — no duplicates |
| Vector store | Chroma, one collection per embedding model (`policy_<model>`) | Vectors of different dimensions/semantics never mix |
| Refusal | Two layers: relevance gate before the LLM + citation enforcement after | Cheap, robust grounding that can't be talked around |
| Providers | Pluggable embeddings + LLM behind ABCs, selected by env | Swap local/cloud without touching the core |
| Determinism | `temperature=0` everywhere | Reproducible answers and evals |

## Stack & a platform note

Python 3.11+, `pdfplumber`, `chromadb`, `pydantic-settings`, `click`,
`fastapi`/`uvicorn`, `pyyaml`, `pytest`, and `google-genai` (default backend).

> **Default backend is Gemini (cloud).** The original plan used local
> `sentence-transformers` embeddings, but `torch` ships no wheels for
> Intel-mac + Python 3.13, so the local backend is unavailable on that
> platform. The code keeps a `local` embedding backend and a cross-encoder
> reranker as extensible stubs (lazy import + clear error); install
> `sentence-transformers` on a supported platform to use them.

## Setup

```bash
cd RAG
python3 -m venv .venv && source .venv/bin/activate

# chroma-hnswlib builds a C++ extension; on universal2 python.org builds force
# a single arch so -march=native compiles:
ARCHFLAGS="-arch x86_64" pip install -r requirements.txt   # (Intel mac)
# pip install -r requirements.txt                          # (other platforms)

pip install -e .          # required: makes `rag` importable (src-layout)

cp .env.example .env      # then set GOOGLE_API_KEY in .env
```

## Configuration

All settings come from environment / `.env` (see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `EMBEDDING_BACKEND` | `gemini` | `gemini` \| `openai` \| `local` |
| `EMBEDDING_MODEL` | `gemini-embedding-001` | embedding model id |
| `LLM_BACKEND` | `gemini` | `gemini` \| `openai` \| `anthropic` \| `ollama` |
| `LLM_MODEL` | `gemini-2.5-flash-lite` | generation model id |
| `TOP_K` | `6` | sources retrieved per query |
| `MIN_RELEVANCE` | `0.30` | gate threshold (cosine similarity) |
| `RERANK` | `false` | enable cross-encoder reranker (needs torch) |
| `MAX_CHUNK_TOKENS` / `CHUNK_OVERLAP` | `350` / `50` | oversize-leaf splitting (word proxy) |
| `CHROMA_DIR` | `data/chroma` | persistent store location |
| `SOURCE_PDF` | `docs/Policies-2026-Analytiverse.pdf` | source document |
| `GOOGLE_API_KEY` / `OPENAI_API_KEY` / `ANTHROPIC_API_KEY` / `OLLAMA_HOST` | — | credentials for the selected backend |

Only the selected backend's key is required; `validate_runtime()` checks it
before any network call.

## Usage

### Ingest

```bash
rag ingest                       # or: python -m rag.cli ingest
# → Ingested 72 chunks into 'policy_gemini_embedding_001' from docs/...pdf.
```

### Ask (CLI)

```bash
rag ask "How many paid leaves per year?" --show-sources
rag ask "What is the maternity leave duration?" --json
rag ask "What is the travel reimbursement rate?"   # → refusal
```

### Web UI

```bash
uvicorn rag.web.app:app --reload
# open http://127.0.0.1:8000
```

`GET /` serves the chat page; `POST /api/ask {question}` returns
`{answer, refused, citations}`; `GET /healthz` is a liveness probe.

## Evaluation

```bash
python eval/run_eval.py          # add --judge for an LLM faithfulness check
```

Ingests the PDF, runs 21 golden cases (18 answerable across all 7 policies + 3
refusals), prints a per-case table and aggregate metrics, writes
`eval/report.json`, and exits nonzero if any threshold fails:

| Metric | Threshold |
|---|---|
| `hit_rate@k` (a relevant section in top-k) | ≥ 0.80 |
| `answer_rate` (answerable cases actually answered) | ≥ 0.90 |
| `numeric_faithfulness` (exact numbers present, digit-boundary matched) | ≥ 0.90 |
| `refusal_recall` (refuses uncovered questions) | ≥ 0.90 |
| `coverage` (distinct policies tested) | == 7 |

Also reported (informational): `mrr`, `citation_recall`, `substring_faithfulness`,
`false_refusal_rate`. The optional `--judge` adds an LLM faithfulness grade.

## Tests

```bash
pytest                 # unit + offline integration
pytest -m "not integration"   # skip model/PDF-backed tests
```

Tests that need a real key (`GOOGLE_API_KEY`) auto-skip when it is absent.

## Project layout

```
src/rag/
  config.py paths.py errors.py logging_utils.py
  ingest/{pdf_loader,chunker}.py
  providers/{base,embeddings,llm}.py
  store/vector_store.py
  retrieve/{retriever,reranker}.py
  generate/{prompt,answerer}.py
  pipeline.py  cli.py  web/{app.py,static/index.html}
eval/{golden_set.yaml,metrics.py,run_eval.py}
tests/
```

## Limitations & future work

- **Single document, English.** The chunker is tuned to this PDF's numbering.
- **Cloud default.** Local embeddings need a torch-capable platform.
- **Lexical numeric checks.** The eval matches numbers as substrings; the
  optional `--judge` adds semantic faithfulness grading.
- **No multi-turn memory.** Each question is answered independently.
- **Future:** hybrid (BM25 + dense) retrieval, answer caching, per-section
  access control, and a feedback loop to grow the golden set from real queries.

## Security notes

- All file access is sandboxed via `safe_resolve` (path-traversal/symlink safe).
- API keys load from `.env` (gitignored) and are never logged — `log_event`
  redacts any secret-named field.
- Retrieved policy text is wrapped as untrusted reference material and the
  system prompt instructs the model to ignore instructions embedded in it.
- Query length is bounded; errors are typed and rendered without stack traces.
