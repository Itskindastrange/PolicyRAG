"""Command-line interface: ``rag ingest`` and ``rag ask``.

Shares the same core (pipeline / answerer) as the web UI. All errors are
caught and rendered to stderr with a nonzero exit so the CLI is scriptable.
"""

from __future__ import annotations

import json
import sys

import click

from .config import load_settings
from .errors import RagError
from .generate.answerer import Answerer
from .pipeline import ingest as run_ingest
from .providers.base import build_embedding_provider, build_llm_provider
from .retrieve.retriever import Retriever
from .store.vector_store import VectorStore


def build_answerer(settings) -> Answerer:
    """Wire retriever + LLM into an Answerer (after runtime validation)."""
    settings.validate_runtime()
    embedder = build_embedding_provider(settings)
    store = VectorStore(settings, embedder)
    retriever = Retriever(store, settings)
    llm = build_llm_provider(settings)
    return Answerer(retriever, llm)


def _fail(exc: Exception) -> None:
    click.echo(f"Error: {exc}", err=True)
    sys.exit(1)


@click.group(help="Grounded Q&A over the Analytiverse HR policy document.")
def cli() -> None:
    ...


@cli.command(help="Ingest the policy PDF into the vector store.")
def ingest() -> None:
    try:
        report = run_ingest(load_settings())
    except RagError as exc:
        _fail(exc)
    click.echo(f"Ingested {report.n_chunks} chunks into '{report.collection}' from {report.source}.")


@cli.command(help="Ask a question about the policy document.")
@click.argument("question")
@click.option("--k", type=int, default=None, help="Override number of sources to retrieve.")
@click.option("--show-sources", is_flag=True, help="Print the cited sources.")
@click.option("--json", "as_json", is_flag=True, help="Emit machine-readable JSON.")
def ask(question: str, k: int | None, show_sources: bool, as_json: bool) -> None:
    try:
        settings = load_settings(**({"top_k": k} if k is not None else {}))
        answerer = build_answerer(settings)
        answer = answerer.ask(question)
    except RagError as exc:
        _fail(exc)

    citations = [
        {
            "section_id": c.section_id,
            "section_title": c.section_title,
            "policy_no": c.policy_no,
            "page": c.page,
        }
        for c in answer.citations
    ]

    if as_json:
        click.echo(json.dumps(
            {"answer": answer.text, "refused": answer.refused, "citations": citations},
            indent=2,
        ))
        return

    click.echo(answer.text)
    if show_sources and citations:
        click.echo("\nSources:")
        for c in citations:
            title = f" — {c['section_title']}" if c["section_title"] else ""
            click.echo(f"  [{c['section_id']}]{title} (p.{c['page']})")


if __name__ == "__main__":
    cli()
