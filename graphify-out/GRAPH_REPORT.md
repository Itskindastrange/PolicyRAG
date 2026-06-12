# Graph Report - n8n  (2026-06-05)

## Corpus Check
- 57 files · ~23,954 words
- Verdict: corpus is large enough that graph structure adds value.

## Summary
- 551 nodes · 1055 edges · 34 communities (30 shown, 4 thin omitted)
- Extraction: 86% EXTRACTED · 14% INFERRED · 0% AMBIGUOUS · INFERRED: 147 edges (avg confidence: 0.62)
- Token cost: 0 input · 0 output

## Graph Freshness
- Built from commit: `d5eb3686`
- Run `git rev-parse HEAD` and compare to check if the graph is stale.
- Run `graphify update .` after code changes (no API cost).

## Community Hubs (Navigation)
- [[_COMMUNITY_Community 0|Community 0]]
- [[_COMMUNITY_Community 1|Community 1]]
- [[_COMMUNITY_Community 2|Community 2]]
- [[_COMMUNITY_Community 3|Community 3]]
- [[_COMMUNITY_Community 4|Community 4]]
- [[_COMMUNITY_Community 5|Community 5]]
- [[_COMMUNITY_Community 6|Community 6]]
- [[_COMMUNITY_Community 7|Community 7]]
- [[_COMMUNITY_Community 8|Community 8]]
- [[_COMMUNITY_Community 9|Community 9]]
- [[_COMMUNITY_Community 10|Community 10]]
- [[_COMMUNITY_Community 11|Community 11]]
- [[_COMMUNITY_Community 12|Community 12]]
- [[_COMMUNITY_Community 13|Community 13]]
- [[_COMMUNITY_Community 14|Community 14]]
- [[_COMMUNITY_Community 15|Community 15]]
- [[_COMMUNITY_Community 16|Community 16]]
- [[_COMMUNITY_Community 17|Community 17]]
- [[_COMMUNITY_Community 18|Community 18]]
- [[_COMMUNITY_Community 19|Community 19]]
- [[_COMMUNITY_Community 20|Community 20]]
- [[_COMMUNITY_Community 21|Community 21]]
- [[_COMMUNITY_Community 22|Community 22]]
- [[_COMMUNITY_Community 23|Community 23]]
- [[_COMMUNITY_Community 24|Community 24]]
- [[_COMMUNITY_Community 25|Community 25]]
- [[_COMMUNITY_Community 26|Community 26]]
- [[_COMMUNITY_Community 33|Community 33]]

## God Nodes (most connected - your core abstractions)
1. `load_settings()` - 28 edges
2. `EmbeddingProvider` - 26 edges
3. `BackendError` - 24 edges
4. `chunk_pages()` - 21 edges
5. `log_event()` - 20 edges
6. `Analytiverse Policy RAG — Implementation Plan` - 19 edges
7. `GeminiEmbeddings` - 17 edges
8. `Settings` - 16 edges
9. `LLMProvider` - 16 edges
10. `load_pages()` - 16 edges

## Surprising Connections (you probably didn't know these)
- `test_factory_unknown_backend_raises()` --calls--> `build_llm_provider()`  [INFERRED]
  RAG/tests/test_llm_factory.py → RAG/src/rag/providers/base.py
- `Settings` --uses--> `ConfigError`  [INFERRED]
  RAG/src/rag/config.py → RAG/src/rag/errors.py
- `Settings` --uses--> `Settings`  [INFERRED]
  RAG/src/rag/pipeline.py → RAG/src/rag/config.py
- `Chunk` --uses--> `EmbeddingProvider`  [INFERRED]
  RAG/tests/conftest.py → RAG/src/rag/providers/base.py
- `float` --uses--> `EmbeddingProvider`  [INFERRED]
  RAG/tests/conftest.py → RAG/src/rag/providers/base.py

## Import Cycles
- None detected.

## Communities (34 total, 4 thin omitted)

### Community 0 - "Community 0"
Cohesion: 0.10
Nodes (19): Analytiverse Policy RAG — Implementation Plan, File Structure, Self-Review, Task 0: Project scaffold, Task 10: Ingest pipeline, Task 11: CLI, Task 12: Web UI, Task 13: Golden set + metrics + runner (+11 more)

### Community 1 - "Community 1"
Cohesion: 0.09
Nodes (34): BaseSettings, Answer orchestration: retrieve → gate → generate → cite.  Two-layer refusal:  *, Section-aware chunker for the policy PDF.  Parses the ``N`` / ``N.N`` / ``N.N.x`, PDF text + table extraction via pdfplumber.  Produces one :class:`Page` per PDF, Logger, get_settings(), Runtime configuration via environment / ``.env`` (pydantic-settings).  Two valid, Cached settings loaded from environment / ``.env``. (+26 more)

### Community 2 - "Community 2"
Cohesion: 0.06
Nodes (41): ABC, EmbeddingProvider, float, int, build_embedding_provider(), build_llm_provider(), call_with_retry(), EmbeddingProvider (+33 more)

### Community 3 - "Community 3"
Cohesion: 0.13
Nodes (25): citation_includes(), coverage(), hit_at_k(), mrr(), numbers_present(), policy_of(), Pure metric functions for the evaluation harness.  All functions are side-effect, 1.0 if any expected section id appears in the top-k retrieved, else 0.0.      Ex (+17 more)

### Community 4 - "Community 4"
Cohesion: 0.11
Nodes (28): chunk_pages(), _classify(), _is_noise(), _is_toc_page(), A heading and the body lines accumulating beneath it., Convert loaded pages into section-aware :class:`Chunk` objects., Return ``(level, id, title)`` if ``line`` is a heading, else ``None``., _render_table() (+20 more)

### Community 5 - "Community 5"
Cohesion: 0.11
Nodes (25): load_pages(), Page, Load every page of ``pdf_path`` as a :class:`Page`.      ``pdf_path`` may be abs, IngestionError, Typed exceptions for the RAG system.  Every error carries an actionable, human-r, A path escaped its permitted base directory (traversal attempt)., The source document could not be read or parsed., UnsafePathError (+17 more)

### Community 6 - "Community 6"
Cohesion: 0.06
Nodes (35): For --cluster-only, For git commit hook, For /graphify add, For /graphify explain, For /graphify path, For /graphify query, For native CLAUDE.md integration, For --update (incremental re-extraction) (+27 more)

### Community 7 - "Community 7"
Cohesion: 0.09
Nodes (19): Chunk, Chunk, EmbeddingProvider, int, Settings, str, Chunk, float (+11 more)

### Community 8 - "Community 8"
Cohesion: 0.17
Nodes (11): aggregate, answer_rate, citation_recall, coverage, false_refusal_rate, hit_rate@k, mrr, numeric_faithfulness (+3 more)

### Community 9 - "Community 9"
Cohesion: 0.08
Nodes (21): Answer, Citation, _parse_citations(), build_context(), build_user(), Grounded-answer prompt construction.  Builds the system prompt (grounded-only, c, Return a numbered context string and a ``{n: metadata}`` source map., int (+13 more)

### Community 10 - "Community 10"
Cohesion: 0.25
Nodes (15): Answerer, A query was invalid or retrieval failed., RetrievalError, RetrievalResult, Hit, FakeLLM, FakeRetriever, _hit() (+7 more)

### Community 11 - "Community 11"
Cohesion: 0.08
Nodes (36): Answerer, BaseModel, Exception, ask(), build_answerer(), _fail(), ingest(), Command-line interface: ``rag ingest`` and ``rag ask``.  Shares the same core (p (+28 more)

### Community 12 - "Community 12"
Cohesion: 0.10
Nodes (19): 10. Documentation, 11. Out of Scope (YAGNI), 12. Assumptions, 1. Purpose, 2. Corpus Analysis (inputs to design), 3.1 Functional, 3.2 Non-functional, 3.3 Security & privacy (+11 more)

### Community 13 - "Community 13"
Cohesion: 0.29
Nodes (4): form, input, log, send

### Community 14 - "Community 14"
Cohesion: 0.12
Nodes (16): Analytiverse Policy RAG, Architecture, Ask (CLI), Configuration, Evaluation, Ingest, Key design decisions, Limitations & future work (+8 more)

### Community 15 - "Community 15"
Cohesion: 0.33
Nodes (5): graphify, Key Tools, MCP Tools: code-review-graph, When to use graph tools FIRST, Workflow

### Community 16 - "Community 16"
Cohesion: 0.18
Nodes (10): Assumptions, Backends & platform, CLAUDE.md — Policy RAG, Conventions, Core types (keep names stable), Doc standards, Overview, RAG design decisions (+2 more)

### Community 17 - "Community 17"
Cohesion: 0.48
Nodes (6): _s(), test_factory_routes_to_correct_class(), test_factory_unknown_backend_raises(), test_groq_missing_key_raises_on_generate(), test_missing_key_raises_on_generate_not_construction(), test_model_id_exposed()

### Community 18 - "Community 18"
Cohesion: 0.40
Nodes (4): hooks, PostToolUse, PreToolUse, SessionStart

### Community 19 - "Community 19"
Cohesion: 0.40
Nodes (4): Debug Issue, Steps, Tips, Token Efficiency Rules

### Community 20 - "Community 20"
Cohesion: 0.40
Nodes (4): Explore Codebase, Steps, Tips, Token Efficiency Rules

### Community 21 - "Community 21"
Cohesion: 0.40
Nodes (4): Refactor Safely, Safety Checks, Steps, Token Efficiency Rules

### Community 22 - "Community 22"
Cohesion: 0.40
Nodes (4): Output Format, Review Changes, Steps, Token Efficiency Rules

### Community 33 - "Community 33"
Cohesion: 0.27
Nodes (10): bool, _judge(), _load_cases(), main(), Evaluation runner for the Analytiverse Policy RAG.  Ingests the policy PDF, runs, Optional LLM faithfulness check: is the answer supported by sources?, run(), bool (+2 more)

## Knowledge Gaps
- **139 isolated node(s):** `Request`, `Overview`, `Repository structure`, `Core types (keep names stable)`, `Conventions` (+134 more)
  These have ≤1 connection - possible missing edges or undocumented components.
- **4 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `float` connect `Community 2` to `Community 3`, `Community 7`?**
  _High betweenness centrality (0.065) - this node is a cross-community bridge._
- **Why does `EmbeddingProvider` connect `Community 2` to `Community 1`, `Community 7`?**
  _High betweenness centrality (0.057) - this node is a cross-community bridge._
- **Why does `BackendError` connect `Community 2` to `Community 1`, `Community 11`, `Community 5`, `Community 9`?**
  _High betweenness centrality (0.053) - this node is a cross-community bridge._
- **Are the 17 inferred relationships involving `EmbeddingProvider` (e.g. with `GeminiEmbeddings` and `LocalEmbeddings`) actually correct?**
  _`EmbeddingProvider` has 17 INFERRED edges - model-reasoned connections that need verification._
- **Are the 2 inferred relationships involving `BackendError` (e.g. with `FakeAnswerer` and `FakeAnswerer`) actually correct?**
  _`BackendError` has 2 INFERRED edges - model-reasoned connections that need verification._
- **Are the 7 inferred relationships involving `chunk_pages()` (e.g. with `test_deterministic_ids()` and `test_leaf_chunk_basic_metadata()`) actually correct?**
  _`chunk_pages()` has 7 INFERRED edges - model-reasoned connections that need verification._
- **What connects `Runtime configuration via environment / ``.env`` (pydantic-settings).  Two valid`, `Ensure the API key for each selected backend is present.          Raises :class:`, `Build :class:`Settings`, translating validation failures to ConfigError.      Te` to the rest of the system?**
  _192 weakly-connected nodes found - possible documentation gaps or missing edges._