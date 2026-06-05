# Analytiverse Policy RAG — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build a lightweight, grounded, citation-backed RAG system over a single HR policy PDF, with pluggable local/cloud providers, CLI + minimal web UI, and an automated evaluation/regression framework.

**Architecture:** Section-aware ingestion of the PDF into a persistent Chroma store; query-time top-k retrieval with a relevance gate and optional reranker; grounded answer generation (temp=0) with `[S#]` citations and a two-layer refusal. A shared core is driven by both a CLI and a thin FastAPI web UI. Providers (embeddings, LLM) are pluggable local/cloud, selected by env config.

**Tech Stack:** Python 3.11+, pdfplumber, chromadb, sentence-transformers, pydantic-settings, click (CLI), FastAPI + uvicorn (web), pytest. Optional cloud SDKs: google-genai, openai, anthropic.

---

## File Structure

```
RAG/
  src/rag/
    __init__.py
    config.py            # pydantic-settings: backends, paths, thresholds, models
    logging_utils.py     # logger factory, no-secret/event logging
    errors.py            # typed exceptions w/ actionable messages
    paths.py             # safe path resolution under project dirs
    ingest/
      __init__.py
      pdf_loader.py      # pdfplumber text+table extraction per page
      chunker.py         # parse N.N.x hierarchy -> leaf chunks + metadata
    providers/
      __init__.py
      base.py            # EmbeddingProvider, LLMProvider ABCs + factory
      embeddings.py      # local (sentence-transformers), openai, gemini
      llm.py             # ollama, gemini, openai, anthropic
    store/
      __init__.py
      vector_store.py    # Chroma persistent wrapper, per-embed-model collection
    retrieve/
      __init__.py
      retriever.py       # embed query, top-k, relevance gate
      reranker.py        # optional cross-encoder (default off)
    generate/
      __init__.py
      prompt.py          # system prompt + [S#] context block builder
      answerer.py        # orchestrate retrieve -> generate -> citations
    pipeline.py          # ingest orchestration (load->chunk->embed->store)
    cli.py               # `ingest`, `ask`
    web/
      __init__.py
      app.py             # FastAPI /api/ask, serves static
      static/index.html  # minimal chat page (no framework)
  eval/
    golden_set.yaml      # ~18 cases, >=1 per policy
    metrics.py           # recall@k, MRR, faithfulness, citation, refusal, coverage
    run_eval.py          # runner -> table + JSON report, nonzero exit on fail
  tests/
    test_chunker.py
    test_paths.py
    test_config.py
    test_retriever_gate.py
    test_prompt.py
    test_answerer.py
    test_vector_store.py
    test_metrics.py
  data/chroma/           # gitignored persistence
  .env.example
  .gitignore
  requirements.txt
  pyproject.toml
  README.md
  CLAUDE.md
```

---

## Task 0: Project scaffold

**Files:** Create `RAG/.gitignore`, `RAG/requirements.txt`, `RAG/pyproject.toml`, `RAG/.env.example`, package `__init__.py` files.

- [ ] Init git in `RAG/`: `git init`
- [ ] `.gitignore`: `.env`, `data/`, `__pycache__/`, `*.pyc`, `.venv/`, `*.egg-info/`, `.pytest_cache/`
- [ ] `requirements.txt` (pinned major): `pdfplumber`, `chromadb`, `sentence-transformers`, `pydantic-settings`, `click`, `fastapi`, `uvicorn`, `pyyaml`, `pytest`; extras commented: `google-genai`, `openai`, `anthropic`.
- [ ] `pyproject.toml`: package `rag` under `src/`, pytest config (`pythonpath=src`).
- [ ] `.env.example`: documents `EMBEDDING_BACKEND`, `EMBEDDING_MODEL`, `LLM_BACKEND`, `LLM_MODEL`, `TOP_K`, `MIN_RELEVANCE`, `RERANK`, `CHROMA_DIR`, `SOURCE_PDF`, `OPENAI_API_KEY`, `GOOGLE_API_KEY`, `ANTHROPIC_API_KEY`, `OLLAMA_HOST`. No values for keys.
- [ ] Create empty `__init__.py` for each package dir.
- [ ] Commit: `chore: project scaffold`

## Task 1: config + paths + errors + logging

**Files:** Create `src/rag/config.py`, `paths.py`, `errors.py`, `logging_utils.py`; Test `tests/test_config.py`, `tests/test_paths.py`.

- [ ] Test `test_paths.py`: `safe_resolve(base, candidate)` returns resolved path for in-base file; raises `UnsafePathError` for `../` traversal.
- [ ] Implement `paths.py`: `safe_resolve` using `Path.resolve()` + `is_relative_to(base)`.
- [ ] `errors.py`: `RagError` base; `UnsafePathError`, `ConfigError`, `BackendError`, `IngestionError`, `RetrievalError`.
- [ ] Test `test_config.py`: defaults load (local backends, k=6); invalid backend raises `ConfigError`; missing key for chosen cloud backend raises `ConfigError` at `validate_runtime()`.
- [ ] Implement `config.py`: `Settings(BaseSettings)` reading `.env`; enums for backends; `validate_runtime()` checks required key per selected backend; `get_settings()` cached.
- [ ] `logging_utils.py`: `get_logger(name)` -> stdlib logger, INFO default; helper `log_event(logger, event, **fields)` that never logs values named like keys.
- [ ] Run tests, commit: `feat: config, paths, errors, logging`

## Task 2: PDF loader

**Files:** Create `src/rag/ingest/pdf_loader.py`; Test `tests/test_pdf_loader.py` (uses real PDF, marked integration).

- [ ] Implement `load_pages(pdf_path) -> list[Page]` where `Page = {page_no, text, tables}` via pdfplumber (`extract_text`, `extract_tables`). Validate path with `safe_resolve`. Raise `IngestionError` on unreadable.
- [ ] Test: loading the real PDF yields 14 pages, page 9 has >=1 table, text contains "22 paid leaves".
- [ ] Run, commit: `feat: pdf loader`

## Task 3: Section-aware chunker

**Files:** Create `src/rag/ingest/chunker.py`; Test `tests/test_chunker.py`.

- [ ] Define `Chunk` dataclass: `id, text, policy_no, policy_title, section_id, section_title, page, source, content_hash`.
- [ ] Test (unit, synthetic text): given lines with `1.Code of Conduct`, `1.1 Core Principles:`, `1.1.a: Respect...` + body, chunker produces a leaf chunk for `1.1.a` with `policy_no=1`, `section_id="1.1.a"`, breadcrumb title joined, body text attached.
- [ ] Test: a long leaf (> MAX_CHUNK_TOKENS) splits into 2 chunks with overlap, same `section_id`, distinct `id`.
- [ ] Test: deterministic IDs — same input twice -> identical `id`/`content_hash`.
- [ ] Implement `chunk_pages(pages, settings) -> list[Chunk]`: regex header detection (`^\s*(\d+)\.(?:\s|[A-Z])`, `^\s*(\d+\.\d+)\b`, `^\s*(\d+\.\d+\.[a-z])\b`); maintain current policy/section context; collect body until next header; emit leaf chunks; carry page of section start; whole tables appended as a chunk tagged with nearest section; token-split oversize leaves with overlap; `content_hash=sha256(section_id+text)`, `id=hash[:16]`.
- [ ] Run, commit: `feat: section-aware chunker`

## Task 4: Provider interfaces + embeddings

**Files:** Create `src/rag/providers/base.py`, `embeddings.py`; Test `tests/test_embeddings_local.py` (integration, local model).

- [ ] `base.py`: ABC `EmbeddingProvider` with `embed_documents(texts)->list[vec]`, `embed_query(text)->vec`, prop `model_id`, `dim`. ABC `LLMProvider` with `generate(system, user)->str`, prop `model_id`. `build_embedding_provider(settings)` + `build_llm_provider(settings)` factories switching on backend; unknown backend -> `BackendError`.
- [ ] `embeddings.py`: `LocalEmbeddings` (sentence-transformers, lazy model load, normalize), `OpenAIEmbeddings`, `GeminiEmbeddings` (lazy import SDK; missing SDK/key -> `BackendError` with install hint).
- [ ] Test (integration): `LocalEmbeddings` embeds 2 texts -> vectors of equal len; `embed_query` len == dim.
- [ ] Run, commit: `feat: embedding providers + factory`

## Task 5: LLM providers

**Files:** Create `src/rag/providers/llm.py`; Test `tests/test_llm_factory.py` (mock).

- [ ] `llm.py`: `OllamaLLM` (HTTP to `OLLAMA_HOST`), `GeminiLLM`, `OpenAILLM`, `AnthropicLLM`. Each lazy-imports its SDK; temp=0; missing key/SDK -> `BackendError` with hint. All take `(system, user)`.
- [ ] Test: `build_llm_provider` returns correct class per backend; unknown -> `BackendError`. (SDK calls not invoked.)
- [ ] Run, commit: `feat: llm providers + factory`

## Task 6: Chroma vector store

**Files:** Create `src/rag/store/vector_store.py`; Test `tests/test_vector_store.py` (integration, local embeddings + temp dir).

- [ ] `vector_store.py`: `VectorStore(settings, embedder)`; persistent client at `CHROMA_DIR`; collection name = `policy_{sanitize(embedder.model_id)}`; `upsert(chunks)` (embeds docs, stores text+metadata+ids); `query(text, k)->list[Hit]` where `Hit={chunk_id, text, metadata, score}` (score = 1 - cosine distance); `count()`; `reset()`.
- [ ] Test: upsert 3 chunks, query returns nearest with score in [0,1], metadata round-trips, re-upsert same ids keeps count stable (idempotent).
- [ ] Run, commit: `feat: chroma vector store`

## Task 7: Retriever + relevance gate + optional reranker

**Files:** Create `src/rag/retrieve/retriever.py`, `reranker.py`; Test `tests/test_retriever_gate.py`.

- [ ] `retriever.py`: `Retriever(store, settings)`; `retrieve(query)->RetrievalResult{hits, gated:bool}`; if best score < `MIN_RELEVANCE` -> `gated=True`, hits still returned for transparency. Optional rerank if `settings.rerank`.
- [ ] `reranker.py`: `rerank(query, hits)->hits` via cross-encoder (lazy load); pure passthrough when disabled.
- [ ] Test (mock store): hits with top score below threshold -> `gated True`; above -> `gated False`; order preserved.
- [ ] Run, commit: `feat: retriever with relevance gate`

## Task 8: Prompt builder

**Files:** Create `src/rag/generate/prompt.py`; Test `tests/test_prompt.py`.

- [ ] `prompt.py`: `REFUSAL = "I cannot find enough information in the policy document to answer that."`; `SYSTEM` instructing grounded-only answers, cite `[S#]`, emit REFUSAL when insufficient, no outside knowledge; `build_context(hits)->(context_str, source_map)` labeling `[S1..Sk]` with breadcrumb+page; `build_user(query, context_str)`.
- [ ] Test: context block contains `[S1]` and section id of first hit; `source_map[1]` maps to that chunk's metadata; empty hits -> context notes "No relevant policy sections found."
- [ ] Run, commit: `feat: prompt + context builder`

## Task 9: Answerer (orchestration)

**Files:** Create `src/rag/generate/answerer.py`; Test `tests/test_answerer.py` (mock LLM + retriever).

- [ ] Define `Answer` dataclass: `text, citations:list[Citation], retrieved:list[Hit], refused:bool`. `Citation={section_id, section_title, policy_no, page}`.
- [ ] `Answerer(retriever, llm)`: `ask(query)->Answer`. Validate query (non-empty, len<=2000 -> `RetrievalError`). If retrieval `gated` -> return refusal Answer w/o LLM call (layer 1). Else build prompt, call LLM (temp=0), parse `[S#]` refs from output -> citations via source_map; if output equals/contains REFUSAL or no citations -> `refused=True`.
- [ ] Test: gated retrieval -> refused, no LLM call (assert mock not called). Normal -> LLM output with `[S1]` -> one citation mapped correctly. Refusal text from LLM -> refused True.
- [ ] Run, commit: `feat: answerer orchestration`

## Task 10: Ingest pipeline

**Files:** Create `src/rag/pipeline.py`; Test covered by Task 11 CLI integration.

- [ ] `pipeline.py`: `ingest(settings)->IngestReport{n_chunks, collection, source}`: load_pages -> chunk_pages -> VectorStore.upsert. Idempotent. Logs event counts (no content).
- [ ] Commit: `feat: ingest pipeline`

## Task 11: CLI

**Files:** Create `src/rag/cli.py`; Test `tests/test_cli.py` (integration, local backend, real PDF, temp chroma).

- [ ] `cli.py` (click): `ingest` (runs pipeline, prints report); `ask "question"` (`--k`, `--show-sources`) prints answer + citations; `--json` for machine output. Errors caught -> friendly stderr + nonzero exit.
- [ ] Test: `ingest` then `ask "How many paid leaves per year?"` returns text containing "22" and a citation to section `4.1.b`/`4.2.a`. `ask "What is the refund policy for laptops?"` -> refusal. (Local embeddings; LLM mocked OR ollama-skip marker.)
- [ ] Run, commit: `feat: CLI ingest + ask`

## Task 12: Web UI

**Files:** Create `src/rag/web/app.py`, `src/rag/web/static/index.html`.

- [ ] `app.py`: FastAPI; `POST /api/ask {question}` -> `{answer, citations, refused}`; input validation; mounts static; `GET /` serves chat page; `GET /healthz`.
- [ ] `index.html`: minimal chat: input box, send, render answer + collapsible citations (section id + page). Vanilla JS fetch. No external CDN.
- [ ] Manual verify: `uvicorn rag.web.app:app`, ask a question, see grounded answer + citations.
- [ ] Commit: `feat: minimal web UI`

## Task 13: Golden set + metrics + runner

**Files:** Create `eval/golden_set.yaml`, `eval/metrics.py`, `eval/run_eval.py`; Test `tests/test_metrics.py`.

- [ ] `golden_set.yaml`: ~18 cases covering all 7 policies. Examples:
  - factual/numeric: "How many paid leaves per year?" -> sections `[4.1.b,4.2.a]`, numbers `[22]`.
  - "Maternity leave duration?" -> `4.2.b`, numbers `[60]`.
  - "Paternity leave days?" -> `4.2.c`, numbers `[3]`.
  - "Grace period for late arrival?" -> `5.2.b`, numbers `[30]`.
  - "Notice period for permanent employees?" -> `7.1.b`, numbers `[45]`.
  - "Holiday work pay rate?" -> `4.6`, substrings `["2x","twice"]`.
  - refusal: "What is the travel reimbursement rate?" -> should_refuse true.
  - refusal: "How much is the gym stipend?" -> should_refuse true.
  - ambiguous: "What about leave?" -> expect retrieval to surface policy 4 sections.
  - + one per remaining policy (1 conduct, 2 harassment, 3 IT, 6 increment).
- [ ] Test `test_metrics.py`: `recall_at_k`, `mrr`, `numbers_present`, `substrings_present`, `citation_includes`, `refusal_scores` compute correct values on tiny fixtures.
- [ ] `metrics.py`: implement those pure functions.
- [ ] `run_eval.py`: load golden set, run `Answerer` per case (local embeddings; LLM backend from env; `--judge` optional LLM faithfulness), aggregate metrics, print table, write `eval/report.json`, exit nonzero if thresholds fail (`recall@k>=0.8`, `numeric_faithfulness>=0.9`, `refusal_recall>=0.9`, coverage==7).
- [ ] Run metrics tests, commit: `feat: evaluation framework + golden set`

## Task 14: Documentation

**Files:** Create `RAG/README.md`, `RAG/CLAUDE.md`.

- [ ] `README.md`: purpose, architecture diagram, setup, env vars table, ingest, run (CLI + web), eval, limitations, future work.
- [ ] `CLAUDE.md`: overview, repo structure, conventions, security practices, RAG design decisions, testing/eval expectations, doc standards, assumptions.
- [ ] Commit: `docs: README + CLAUDE`

## Task 15: Reviews

- [ ] Dispatch security-review subagent over `src/rag` (path validation, secret handling, input validation, injection). Fix findings.
- [ ] Dispatch eval-design review subagent over `eval/`. Fix findings.
- [ ] Run full test + eval suite. Commit fixes.

---

## Self-Review

**Spec coverage:** FR1 ingest (T2,3,6,10,11) · FR2 grounded answer (T7,8,9) · FR3 citations (T8,9) · FR4 refusal (T7 gate, T9 layer-2, T13 eval) · FR5 CLI+web (T11,12) · FR6 pluggable providers (T4,5) · NFR1 determinism (T3 ids, T9 temp0) · NFR2 secrets (T0,1) · NFR3 errors (T1) · NFR4 modular/tested (all) · NFR5 local default (T4,5) · NFR6 logging (T1,10). Security (T1 paths, T15). Eval all categories (T13). Docs (T14). No gaps.

**Placeholder scan:** No TBD/TODO; each task has concrete files, tests, and behavior. Code-heavy modules specify exact functions/signatures.

**Type consistency:** `Chunk`, `Hit`, `RetrievalResult`, `Answer`, `Citation`, `IngestReport` named consistently across tasks; factories `build_embedding_provider`/`build_llm_provider` used uniformly; `REFUSAL`/`SYSTEM` referenced consistently in T8/T9.
