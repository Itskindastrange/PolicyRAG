# Analytiverse Policy RAG — Design Spec

**Date:** 2026-06-05
**Status:** Approved-pending-review
**Author:** AI systems architect (Claude) + user

## 1. Purpose

Build a lightweight, production-quality Retrieval-Augmented Generation (RAG) system
over a single HR policy document (`docs/Policies-2026-Analytiverse.pdf`). The system
must produce accurate, grounded, citation-backed answers; refuse when the answer is
not in the document; and remain simple, secure, testable, and extensible to more
documents later.

## 2. Corpus Analysis (inputs to design)

- 14-page, text-native PDF (no OCR needed). ~5,000 words.
- Single organization: "Analytiverse".
- Clean hierarchical numbering: 7 top-level policies, subsections `N.N` and leaves `N.N.x`.
- 7 policy areas: Code of Conduct, Workforce Harassment, IT/Equipment Usage, Leave,
  Attendance, Salary Increment, Notice Period.
- One table (leave eligibility, page 9). Many hard numerics (22 leaves, 60-day
  maternity, 3-day paternity, 30-min grace, 3 late arrivals, 45/15-day notice, 2x
  holiday pay, 30-day settlement).
- Compliance-sensitive: harassment definitions, disciplinary/termination, confidentiality.

**Design consequences:** section-aware chunking on the numbering scheme; numeric-faithfulness
emphasis in eval; strong refusal/grounding for compliance content; table kept intact.

## 3. Requirements

### 3.1 Functional
- FR1: Ingest the PDF into a persistent vector store (idempotent re-ingest).
- FR2: Answer natural-language questions grounded in retrieved policy text.
- FR3: Return citations (policy number, section id, section title, page) for every answer.
- FR4: Refuse ("cannot find enough information in the policy document") when content
  is absent or retrieval relevance is below threshold.
- FR5: Expose a CLI (`ingest`, `ask`) and a minimal web chat UI sharing one core.
- FR6: Provider-pluggable embeddings and LLM, chosen independently via config.

### 3.2 Non-functional
- NFR1: Deterministic where possible (temp=0, stable chunk IDs, exact/persistent store).
- NFR2: No secrets in source; keys only via `.env` (gitignored).
- NFR3: Graceful errors with actionable messages; no silent failures.
- NFR4: Modular, docstring'd, unit-testable units with clear interfaces.
- NFR5: Local-only default path works with zero API keys (private, offline).
- NFR6: Logs events, not sensitive payloads or secrets.

### 3.3 Security & privacy
- Secrets via env only; `.env.example` documents names, never values.
- Source-path validation: resolved path must live under the project `docs/` dir; reject traversal.
- Input validation on query (non-empty, length cap).
- Pinned dependency versions; minimal footprint.
- Local default keeps all data on-machine.

## 4. Architecture

### 4.1 Data flow
```
PDF -> pdf_loader (pdfplumber) -> chunker (section-aware) -> embeddings -> Chroma (persist)

query -> embed_query -> Chroma top-k -> [optional rerank] -> relevance gate
      -> prompt builder -> LLM -> answer + citations
```

### 4.2 Modules
- `config.py` — pydantic-settings; backend selection, paths, thresholds, model names.
- `logging_utils.py` — structured logger, redaction-safe.
- `ingest/pdf_loader.py` — extract text + tables per page.
- `ingest/chunker.py` — parse `N.N.x` hierarchy into leaf chunks w/ breadcrumb metadata.
- `providers/base.py` — `EmbeddingProvider`, `LLMProvider` ABCs.
- `providers/embeddings.py` — local (sentence-transformers) + cloud (OpenAI/Gemini).
- `providers/llm.py` — ollama (local), gemini, openai, anthropic.
- `store/vector_store.py` — Chroma persistent wrapper; collection keyed by embed model.
- `retrieve/retriever.py` — embed query, top-k, relevance gate.
- `retrieve/reranker.py` — optional cross-encoder, default off.
- `generate/prompt.py` — system + context-block builder with `[S#]` labels.
- `generate/answerer.py` — orchestrate retrieve->generate, parse citations.
- `pipeline.py` — ingest orchestration.
- `cli.py` — `ingest`, `ask` commands.
- `web/app.py` + `web/static/index.html` — FastAPI `/api/ask` + static chat page.

### 4.3 Provider matrix
| Component | Local (default) | Cloud options |
|---|---|---|
| Embeddings | sentence-transformers `BAAI/bge-small-en-v1.5` | OpenAI `text-embedding-3-small`, Gemini `text-embedding-004` |
| Generation | Ollama (e.g. `llama3.1`) | Gemini (recommended), OpenAI, Anthropic Claude |

Selected via `EMBEDDING_BACKEND` and `LLM_BACKEND` (+ `*_MODEL`). Chroma collection
name embeds the embedding-model id so switching never mixes vector dimensions.

## 5. Chunking Strategy

- Parse text into a section tree using the document's numbering (`^\d+\.`, `^\d+\.\d+`,
  `^\d+\.\d+\.[a-z]`) plus bold title headings.
- One chunk per **leaf subsection**; attach breadcrumb metadata:
  `{policy_no, policy_title, section_id, section_title, page, source, chunk_hash}`.
- If a leaf exceeds `MAX_CHUNK_TOKENS`, split with overlap, preserving metadata.
- Tables kept as a single chunk.
- Deterministic chunk IDs = hash(section_id + content) for idempotent upsert.

## 6. Retrieval & Grounding

- Top-k (default `K=6`) cosine over Chroma.
- Optional cross-encoder rerank (`RERANK=false` default).
- **Relevance gate:** if best score < `MIN_RELEVANCE`, abstain before LLM call.
- Prompt: answer only from `[S#]` context, cite section ids, temp=0; if context
  insufficient, emit the standard refusal sentence.
- Response object: `answer`, `citations[]`, `retrieved[]` (id, score), `refused` flag.

## 7. Evaluation Framework

- `eval/golden_set.yaml`: ~18 cases, >=1 per policy (coverage). Categories:
  `factual`, `numeric`, `refusal`, `ambiguous`.
- Each case: `question`, `expected_sections[]`, `expected_substrings[]` /
  `expected_numbers[]`, `category`, `should_refuse`.
- Metrics (`eval/metrics.py`):
  - Retrieval: recall@k, MRR vs `expected_sections`.
  - Faithfulness: deterministic substring/number presence in answer.
  - Citation accuracy: cited sections superset-includes expected; subset-of retrieved.
  - Refusal: precision/recall on `should_refuse` cases.
  - Coverage: count of policies represented.
  - Optional LLM-judge faithfulness behind `--judge` flag.
- Runner (`eval/run_eval.py`): prints table, writes JSON report, exits nonzero if any
  threshold fails (regression gate for future doc updates).

## 8. Failure Modes & Mitigations

| Failure | Mitigation |
|---|---|
| Hallucinated numbers | section chunking, temp=0, numeric eval checks |
| Out-of-doc question | relevance gate + refusal prompt + refusal eval |
| Table mangled | pdfplumber table extraction, kept whole |
| Backend switch dim mismatch | per-embed-model Chroma collection |
| Ambiguous query | prompt requests clarification + returns best sections |
| Doc update regressions | golden-set regression gate |
| Missing API key for chosen cloud backend | startup validation w/ actionable error |

## 9. Testing

- Unit tests: chunker (structure parsing), retriever gate, prompt builder, citation
  parsing, config validation, path validation. Provider calls mocked.
- Eval suite doubles as integration/regression test.
- TDD per module during build.

## 10. Documentation

- `README.md`: purpose, architecture, setup, env vars, ingest, run (CLI + web), eval,
  limitations, future work.
- `CLAUDE.md`: project overview, structure, conventions, security practices, RAG
  design decisions, testing/eval expectations, doc standards, assumptions.

## 11. Out of Scope (YAGNI)

- Multi-document corpora management UI, auth, multi-tenant, streaming, ANN/FAISS,
  agentic multi-hop, fine-tuning, conversation memory across turns.

## 12. Assumptions

- Single static PDF; English; text-native.
- Local default acceptable for zero-key runs; cloud keys supplied by operator.
- Python 3.11+ environment available.
