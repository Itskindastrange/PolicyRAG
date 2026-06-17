# Agentic AI — Learning Notes

> Running notebook for learning agentic AI / AI systems.
> Append as we go. Each session dated.
> Maintainer: Mohsin · Started: 2026-06-17

---

## Table of Contents

1. [Session 2026-06-17 — Domain Map & Core Concepts](#session-2026-06-17--domain-map--core-concepts)
   - [What "Agentic AI" Means](#1-what-agentic-ai-means)
   - [The Full Domain Map (8 areas)](#2-the-full-domain-map)
   - [RAG (Retrieval-Augmented Generation)](#3-rag--retrieval-augmented-generation)
   - [Eval & Eval Harness](#4-eval--eval-harness)
   - [What Is a Harness](#5-what-is-a-harness)
   - [Test vs Eval](#6-test-vs-eval)
   - [Candidate Projects](#7-candidate-projects-for-me)
   - [Decisions / Open Questions](#8-decisions--open-questions)
   - [Glossary](#9-glossary)

---

# Session 2026-06-17 — Domain Map & Core Concepts

Goal: understand what agentic AI is and what sub-fields exist **beyond n8n workflows** (n8n orchestration already covered in `n8n-guide.md`). No build yet — concepts first.

---

## 1. What "Agentic AI" Means

Plain LLM = input text → output text.

**Agentic AI** = LLM + loop + tools + memory. The model decides *what to do next*, calls a tool, observes the result, decides again — repeating until the goal is met.

Core parts:
- **LLM brain** — reasons, plans, picks the next action
- **Tools** — functions the model can call (search, API, run code, query a DB)
- **Loop** — observe → think → act → repeat (the "agent loop")
- **Memory** — short-term (context window) + long-term (vector store / DB)

The n8n payroll system (WF-A → WF-B → WF-C) is a *baby* agent: webhook → AI validation (Groq) → branch → act. But the flow is **hardcoded**. A real agent picks the branches itself.

---

## 2. The Full Domain Map

Agentic AI / AI systems splits into ~8 areas. n8n covers a thin slice of #2/#3 (visual orchestration).

```
                  AGENTIC AI / AI SYSTEMS
   ┌──────────────┬──────────────┬──────────────┬─────────────┐
   │ 1. RETRIEVAL │ 2. AGENTS    │ 3. TOOLS/    │ 4. SERVING/ │
   │   (RAG)      │  & REASONING │   PROTOCOLS  │   INFRA     │
   └──────────────┴──────────────┴──────────────┴─────────────┘
   ┌──────────────┬──────────────┬──────────────┬─────────────┐
   │ 5. EVAL/     │ 6. FINE-TUNE │ 7. MULTIMODAL│ 8. SAFETY/  │
   │   OBSERVE    │  & MODELS    │              │   GOVERN    │
   └──────────────┴──────────────┴──────────────┴─────────────┘
```

### 1. Retrieval / RAG family
Give the model knowledge it lacks.
- Basic RAG — embed docs, retrieve, answer
- Agentic RAG — agent decides *when* and *what* to fetch
- **GraphRAG** — retrieve over a knowledge graph, not flat chunks (we already have one in `graphify-out/` — 285 nodes, 1577 edges)
- Hybrid search — keyword (BM25) + vector
- Re-ranking — second model reorders retrieved chunks
- Multi-hop RAG — chain retrievals
- Vector DBs — Qdrant, Chroma, pgvector, Weaviate, FAISS
- Document parsing — PDF/table/image extraction (unstructured, LlamaParse)

### 2. Agents & reasoning
The "thinking" layer.
- Single agent / ReAct (reason→act loop)
- Tool-use / function calling
- Planning agents (decompose goal, then execute)
- Multi-agent systems (planner + workers + critic, handoff, debate)
- Reflection / self-critique (review own output, retry)
- Memory systems (short / long / episodic)
- Frameworks — LangGraph, LlamaIndex, CrewAI, AutoGen, OpenAI Agents SDK, Claude Agent SDK
- Code agents (write + run code)

### 3. Tools / protocols
How agents touch the world.
- **MCP (Model Context Protocol)** — standard for plugging tools into models. We already *use* MCP (code-review-graph, context7). Could *build* one.
- Function/tool schemas (JSON contracts)
- Computer use / browser agents
- API orchestration
- Sandboxed code execution

### 4. Serving / infra
Run models in production.
- Inference serving — vLLM, TGI, Ollama (local), llama.cpp
- Model gateways — LiteLLM, OpenRouter
- Prompt caching, batching, streaming
- GPU / quantization (GGUF, AWQ)
- Local-first (Ollama + open models, no cloud)

### 5. Eval / observability
Know if the system actually works. **Most skipped, most important.**
- Eval frameworks — Ragas (RAG), DeepEval, promptfoo
- LLM-as-judge
- Tracing — LangSmith, Langfuse, Phoenix
- Regression testing
- Golden datasets

### 6. Fine-tuning & models
Change the brain itself.
- Prompt engineering (cheapest, do first)
- Few-shot / in-context learning
- RAG (add knowledge without retraining — usually beats fine-tune)
- Fine-tuning / LoRA / QLoRA (cheap adapter training)
- Full training (rare, expensive)
- Distillation (big model teaches small)

> **Order rule:** prompt → few-shot → RAG → fine-tune. Fine-tuning is the last resort, not the first move — it's expensive, brittle, and can't add fresh facts.

### 7. Multimodal
Beyond text — vision (image input), speech (STT/TTS), image gen (diffusion), doc AI (OCR + layout), video understanding.

### 8. Safety / governance
- Guardrails (NeMo Guardrails, Llama Guard)
- Prompt-injection defense
- PII redaction
- Hallucination detection / grounding checks
- Cost limits, rate limits, audit logs

---

## 3. RAG — Retrieval-Augmented Generation

**Why:** a model can't know your private docs / rules / codebase. RAG fetches relevant chunks at query time and stuffs them into the prompt.

**Pipeline (5 steps):**
1. **Ingest** — load docs (PDF, MD, sheets)
2. **Chunk** — split into ~500-token pieces
3. **Embed** — each chunk → vector via an embedding model
4. **Store** — vectors in a DB (Chroma, Qdrant, pgvector, FAISS)
5. **Retrieve** — query → embed → find nearest chunks → feed to LLM

- **RAG** = retrieval only.
- **Agentic RAG** = the agent decides *when* to retrieve, *what* to query, and *retries* if results are bad.

---

## 4. Eval & Eval Harness

**Problem:** LLM output is non-deterministic. Same question twice → two different (both maybe-correct) answers. Can't do `assert output == expected`. So how do we know the system works, or that a change made it better?

**Eval harness** = a test rig for AI. Three pieces:

```
1. DATASET        2. RUN              3. SCORE
   Q → expected      run system on       grade each output
   (golden set)      every Q             → a number
```

**Scoring methods:**

| Method | How | Use when |
|--------|-----|----------|
| Exact match | `got == expect` | short factual (number, name) |
| Keyword / contains | expected words present? | "must mention SIF" |
| Embedding similarity | cosine(got, expect) > 0.8 | paraphrase OK |
| LLM-as-judge | another LLM grades 1–5 / PASS-FAIL | open-ended answers |

**RAG-specific metrics** (RAG has two failure points — retrieval AND generation):
- **Context precision** — did the retriever fetch *relevant* chunks?
- **Context recall** — did it fetch *all* needed chunks?
- **Faithfulness** — does the answer stick to retrieved text (not hallucinate)?
- **Answer relevance** — does the answer address the question?

> Splitting retrieval vs generation tells you *where* a wrong answer failed → different fix. Tool **Ragas** computes these four automatically.

**Toy harness (the whole idea, ~20 lines):**
```python
dataset = [
    {"q": "WF-B trigger?",     "expect": "schedule"},
    {"q": "Bank file format?", "expect": "SIF"},
]

def score(got, expect):
    return expect.lower() in got.lower()   # cheap keyword method

passed = 0
for c in dataset:
    got = my_rag(c["q"])            # the system under test
    ok = score(got, c["expect"])
    passed += ok
    print(f"[{'PASS' if ok else 'FAIL'}] {c['q']}  → {got[:40]}")

print(f"\nScore: {passed}/{len(dataset)} = {passed/len(dataset):.0%}")
```

Tools when ready: **Ragas** (RAG metrics), **promptfoo** (YAML evals), **Langfuse / LangSmith** (tracing + eval).

---

## 5. What Is a Harness

**Harness** = scaffolding code that *runs and controls* the real thing, so you don't drive it by hand.

(From horses: the horse pulls; the harness straps/steers it. The harness doesn't do the work — it controls the thing that does.)

```
        HARNESS (the rig around it)
   ┌────────────────────────────────────────────┐
   │  setup → RUN [your thing] → collect → report │
   └────────────────────────────────────────────┘
                 ↑ does the real work
```

- **Test harness** — runs all tests, tallies pass/fail (e.g. pytest)
- **Eval harness** — feeds questions to a RAG, scores, reports %
- **Benchmark harness** — runs code 1000×, times it

In the toy code above, `my_rag()` is *the thing*; the loop + `score()` + print = *the harness*.

> We already built manual harnesses: the payroll e2e verification (run WF-A→B→C, check SIF reconciles to 35258.55, count 8 PDFs) is an eval harness done by hand.

---

## 6. Test vs Eval

Core split = **determinism**.

| | Test | Eval |
|--|------|------|
| Subject | code logic | model output |
| Output | True / False | 0.0–1.0 or 1–5 |
| Runs needed | 1 | many (variance) |
| Verdict | pass / fail | threshold (>80%) |
| Scoring | `==` | keyword / embedding / LLM-judge |
| Catches | bugs | quality drift, hallucination |
| Frequency | every commit | every prompt / model change |
| Tools | pytest, jest | Ragas, promptfoo, LangSmith |

- **Test** = "did it break?" (yes/no) — for deterministic plumbing
- **Eval** = "is it good?" (how much) — for non-deterministic intelligence

One AI project needs **both**: tests on the plumbing (chunker, DB connect, JSON parse), evals on the smart part (answer quality, retrieval relevance, faithfulness).

---

## 7. Candidate Projects (for me)

Ranked by fit to my background:

| Project | Why it fits | Domain |
|---------|-------------|--------|
| Codebase Q&A over the graph | already have graphify graph + MCP | GraphRAG |
| Doc-Q&A RAG over `n8n-guide.md` | own the content, can judge answers | RAG |
| Build my own MCP server | already consume MCP daily | Tools |
| Payroll agent (model-driven) | n8n version exists; make it agentic | Agents |
| Eval harness for the above | learn the skipped-but-vital skill | Eval |
| Local Ollama setup | no API cost, runs offline | Infra |

**Hot vs hype:**
- Worth learning now: RAG, tool/function calling, MCP, multi-agent orchestration, eval/tracing, local serving.
- Skip early: fine-tuning from scratch, building your own framework, "do-everything" agents.
- Sleeper-important (everyone skips): **evaluation**.

---

## 8. Decisions / Open Questions

- **Decided:** concepts first, no build yet. When building, start with a **toy dataset** to learn mechanics.
- **Open:** which stack — n8n nodes vs Python (LangChain / LlamaIndex)?
- **Open:** first real knowledge source — own graph vs `n8n-guide.md` vs new domain docs?
- **Leaning:** GraphRAG over the existing graph (rare head-start) OR build an MCP server (already live in MCP).

---

## 9. Glossary

| Term | Meaning |
|------|---------|
| Agent | LLM + loop + tools + memory; decides next action itself |
| Agent loop | observe → think → act → repeat |
| RAG | fetch relevant chunks at query time, feed to LLM |
| Agentic RAG | agent decides when/what to retrieve, retries on bad results |
| GraphRAG | RAG that retrieves over a knowledge graph |
| Embedding | text → vector (number array) for similarity search |
| Vector DB | stores embeddings, finds nearest neighbours |
| Chunk | a small split of a doc (~500 tokens) |
| Re-ranking | second model reorders retrieved chunks |
| Tool / function calling | model invokes a real function |
| MCP | Model Context Protocol — standard for plugging tools into models |
| ReAct | Reason + Act agent pattern |
| Harness | scaffolding that runs + measures the real thing |
| Eval | scoring non-deterministic model output (spectrum) |
| Test | pass/fail check of deterministic code |
| LLM-as-judge | use one LLM to grade another's output |
| Faithfulness | answer sticks to retrieved text (no hallucination) |
| Golden dataset | fixed Q→expected pairs to score against |
| LoRA / QLoRA | cheap fine-tuning via small adapters |
| Guardrails | block bad input/output |

---

*Next session: pick stack + first project, then build a toy RAG + its eval harness.*
