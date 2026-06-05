# CLAUDE.md — Analytiverse Policy RAG

Guidance for AI agents (and humans) working in this project.

## Overview

Grounded, citation-backed RAG over a single HR policy PDF
(`docs/Policies-2026-Analytiverse.pdf`). Answers come only from retrieved policy
text; the system refuses when the document doesn't cover a question. CLI + web
UI share one core. See `README.md` for the user-facing guide.

## Repository structure

- `src/rag/` — the package (src-layout; tests use `pythonpath=["src","eval"]`).
  - `config.py` — `Settings` (pydantic-settings), backend enums, `load_settings`,
    `get_settings`, `validate_runtime`.
  - `paths.py` — `safe_resolve` (sandbox), `project_root`.
  - `errors.py` — `RagError` hierarchy.
  - `logging_utils.py` — `get_logger`, `log_event` (redacts secrets, logs counts only).
  - `ingest/` — `pdf_loader.py` (`load_pages`→`Page`), `chunker.py` (`chunk_pages`→`Chunk`).
  - `providers/` — `base.py` (ABCs + `build_embedding_provider`/`build_llm_provider`),
    `embeddings.py`, `llm.py`.
  - `store/vector_store.py` — `VectorStore`, `Hit`.
  - `retrieve/` — `retriever.py` (`Retriever`→`RetrievalResult`), `reranker.py`.
  - `generate/` — `prompt.py` (`SYSTEM`, `REFUSAL`, `build_context`, `build_user`),
    `answerer.py` (`Answerer`→`Answer`, `Citation`).
  - `pipeline.py` — `ingest`→`IngestReport`.  `cli.py` — `rag` command.  `web/` — FastAPI.
- `eval/` — `golden_set.yaml`, `metrics.py`, `run_eval.py`.
- `tests/` — pytest; `conftest.py` has `FakeEmbeddings` + `make_chunk`.
- `data/chroma/` — gitignored Chroma persistence.

## Core types (keep names stable)

`Chunk`, `Page`, `Hit`, `RetrievalResult`, `Answer`, `Citation`, `IngestReport`.
Factories: `build_embedding_provider`, `build_llm_provider`.
Constants: `REFUSAL`, `SYSTEM`.

## Conventions

- **TDD.** Write/extend a test, then implement. Pure logic (config, paths,
  chunker, prompt, metrics, gate) is unit-tested offline; model/PDF/store tests
  are marked `@pytest.mark.integration` and skip without a key/PDF.
- **Determinism.** `temperature=0`; chunk ids are `sha256(section_id+text)[:16]`.
- **Lazy providers.** Build SDK clients on first use, not in `__init__`, so the
  factory and tests work offline. Missing key/SDK → `BackendError` with a hint.
- **No content in logs.** Use `log_event(logger, event, **fields)` with counts/ids.
- **Errors.** Raise `RagError` subclasses; the CLI/web layer catches them and
  renders friendly messages (stderr + nonzero exit / HTTP 4xx-5xx).

## RAG design decisions

- Section-aware chunking on `N`/`N.N`/`N.N.x`; TOC pages skipped by heading
  density; headings require an uppercase title (rejects in-body decimals like
  "5.5 leaves"); tables emitted whole; oversize leaves split with overlap.
- One Chroma collection per embedding model (`policy_<sanitized model id>`) to
  avoid dimension/semantics mixing.
- Two-layer refusal: relevance gate (`MIN_RELEVANCE`) before the LLM, and
  citation enforcement after. `[S#]` markers map back to sources via `source_map`.

## Backends & platform

Default stack is **Gemini** (cloud) for both embeddings and generation. The
`local` embedding backend and the reranker need `torch`, which has no wheels on
Intel-mac/py3.13 — they remain as lazy, clearly-erroring stubs. On Intel mac,
install Chroma's C++ ext with `ARCHFLAGS="-arch x86_64"`.

## Testing & eval expectations

- `pytest` must stay green (offline subset runs without any key).
- Before claiming the system works end-to-end, run `python eval/run_eval.py`
  with a valid `GOOGLE_API_KEY` and confirm thresholds pass
  (hit_rate@k ≥ 0.8, answer_rate ≥ 0.9, numeric_faithfulness ≥ 0.9,
  refusal_recall ≥ 0.9, coverage == 7).
- When changing the chunker, re-check the real-PDF integration test in
  `tests/test_chunker.py` and the section ids referenced in `eval/golden_set.yaml`.

## Doc standards

Keep `README.md` (user-facing) and this file (agent-facing) in sync with code.
Update the env-var table and core-types list when they change.

## Assumptions

- Single, text-native, English PDF with clean `N.N.x` numbering.
- A network + key is available for the default backend at ingest/ask/eval time.
- The vector store is local and single-user (no auth layer).
