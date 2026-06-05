"""Evaluation runner for the Analytiverse Policy RAG.

Ingests the policy PDF, runs every golden case through the real Answerer
(default Gemini stack), aggregates retrieval/grounding/refusal metrics, prints
a table, writes ``eval/report.json``, and exits nonzero if thresholds fail.

Usage:
    python eval/run_eval.py [--judge]

Requires the configured backend's API key (e.g. GOOGLE_API_KEY) in .env.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

import yaml

# Inter-case delay to stay under cloud free-tier rate limits (RPM). Override
# with RAG_EVAL_PACING_SECONDS=0 when using a paid tier or local backend.
_PACING_SECONDS = float(os.environ.get("RAG_EVAL_PACING_SECONDS", "4"))

# Make `rag` (src) and `metrics` (eval) importable when run as a script.
_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT / "src"))
sys.path.insert(0, str(_ROOT / "eval"))

import metrics as M  # noqa: E402
from rag.cli import build_answerer  # noqa: E402
from rag.config import load_settings  # noqa: E402
from rag.generate.prompt import REFUSAL  # noqa: E402
from rag.pipeline import ingest  # noqa: E402

_THRESHOLDS = {
    "hit_rate@k": 0.80,       # a relevant section appears in top-k
    "answer_rate": 0.90,      # answerable cases that were actually answered (anti "refuse-everything")
    "numeric_faithfulness": 0.90,
    "refusal_recall": 0.90,
    "coverage": 7,
}
_GOLDEN = _ROOT / "eval" / "golden_set.yaml"
_REPORT = _ROOT / "eval" / "report.json"


def _load_cases() -> list[dict]:
    with open(_GOLDEN, encoding="utf-8") as fh:
        return yaml.safe_load(fh)["cases"]


def _judge(llm, question: str, answer: str, sources: str) -> bool:
    """Optional LLM faithfulness check: is the answer supported by sources?"""
    verdict = llm.generate(
        "You are a strict grader. Reply with exactly 'YES' or 'NO'.",
        f"Question: {question}\n\nSources:\n{sources}\n\nAnswer:\n{answer}\n\n"
        "Is every claim in the Answer supported by the Sources? Reply YES or NO.",
    )
    return verdict.strip().upper().startswith("YES")


def run(use_judge: bool = False) -> int:
    settings = load_settings()
    print(f"Ingesting {settings.source_pdf} ...")
    report = ingest(settings)
    print(f"  → {report.n_chunks} chunks in '{report.collection}'\n")

    answerer = build_answerer(settings)
    cases = _load_cases()

    rows = []
    answerable, refusals, numeric_cases, substring_cases = [], [], [], []
    for idx, case in enumerate(cases):
        if idx and _PACING_SECONDS:
            time.sleep(_PACING_SECONDS)
        ans = answerer.ask(case["question"])
        retrieved = [h.metadata.get("section_id", "?") for h in ans.retrieved]
        cited = [c.section_id for c in ans.citations]
        expected = case.get("expected_sections", [])
        rec = {
            "id": case["id"],
            "should_refuse": case.get("should_refuse", False),
            "refused": ans.refused,
            "retrieved": retrieved,
            "cited": cited,
            "expected": expected,
        }

        if rec["should_refuse"]:
            rec["pass"] = ans.refused
            refusals.append(rec)
        else:
            rec["hit_at_k"] = M.hit_at_k(retrieved, expected, settings.top_k)
            rec["mrr"] = M.mrr(retrieved, expected)
            rec["citation_hit"] = M.citation_includes(cited, expected)
            rec["answered"] = not ans.refused
            if case.get("numbers"):
                ok = (not ans.refused) and M.numbers_present(ans.text, case["numbers"])
                rec["numeric_ok"] = ok
                numeric_cases.append(rec)
            if case.get("substrings"):
                rec["substring_ok"] = (not ans.refused) and M.substrings_present(ans.text, case["substrings"])
                substring_cases.append(rec)
            if use_judge and not ans.refused:
                sources = "\n".join(f"[{r}] {t}" for r, t in zip(retrieved, [h.text for h in ans.retrieved]))
                rec["judge_ok"] = _judge(answerer.llm, case["question"], ans.text, sources)
            answerable.append(rec)
        rows.append(rec)

    def mean(vals):
        vals = list(vals)
        return sum(vals) / len(vals) if vals else 0.0

    answer_rate = mean(1.0 if r["answered"] else 0.0 for r in answerable)
    agg = {
        "hit_rate@k": mean(r["hit_at_k"] for r in answerable),
        "mrr": mean(r["mrr"] for r in answerable),
        "citation_recall": mean(1.0 if r["citation_hit"] else 0.0 for r in answerable),
        "answer_rate": answer_rate,
        "false_refusal_rate": 1.0 - answer_rate,  # answerable cases wrongly refused
        # vacuously OK (1.0) if there are no numeric cases, rather than failing on mean-of-empty
        "numeric_faithfulness": mean(1.0 if r["numeric_ok"] else 0.0 for r in numeric_cases) if numeric_cases else 1.0,
        # informational (no threshold; wrongly-refused cases are already caught by answer_rate)
        "substring_faithfulness": mean(1.0 if r["substring_ok"] else 0.0 for r in substring_cases) if substring_cases else 1.0,
        "refusal_recall": mean(1.0 if r["pass"] else 0.0 for r in refusals),
        "coverage": M.coverage([r["expected"] for r in answerable]),
    }
    if use_judge:
        judged = [r for r in answerable if "judge_ok" in r]
        agg["judge_faithfulness"] = mean(1.0 if r["judge_ok"] else 0.0 for r in judged)

    # ── Per-case table ──
    print(f"{'case':<26}{'type':<10}{'retr':<6}{'cite':<6}{'num/sub':<9}{'result'}")
    print("-" * 70)
    for r in rows:
        if r["should_refuse"]:
            print(f"{r['id']:<26}{'refuse':<10}{'-':<6}{'-':<6}{'-':<9}{'PASS' if r['pass'] else 'FAIL'}")
        else:
            retr = "Y" if r.get("hit_at_k") else "n"
            cite = "Y" if r.get("citation_hit") else "n"
            ns = r.get("numeric_ok", r.get("substring_ok"))
            ns_s = "-" if ns is None else ("Y" if ns else "n")
            res = "ans" if r["answered"] else "REFUSED"
            print(f"{r['id']:<26}{'answer':<10}{retr:<6}{cite:<6}{ns_s:<9}{res}")

    # ── Aggregate + thresholds ──
    print("\nAggregate metrics:")
    failures = []
    for key, value in agg.items():
        threshold = _THRESHOLDS.get(key)
        mark = ""
        if threshold is not None:
            ok = value >= threshold
            mark = f"  (threshold {threshold}: {'OK' if ok else 'FAIL'})"
            if not ok:
                failures.append(key)
        shown = f"{value:.3f}" if isinstance(value, float) else str(value)
        print(f"  {key:<22}{shown}{mark}")

    _REPORT.write_text(json.dumps({"aggregate": agg, "cases": rows}, indent=2), encoding="utf-8")
    print(f"\nReport written to {_REPORT}")

    if failures:
        print(f"\nFAILED thresholds: {', '.join(failures)}")
        return 1
    print("\nAll thresholds passed.")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the policy RAG evaluation suite.")
    parser.add_argument("--judge", action="store_true", help="Add an LLM faithfulness check per answer.")
    args = parser.parse_args()
    sys.exit(run(use_judge=args.judge))


if __name__ == "__main__":
    main()
