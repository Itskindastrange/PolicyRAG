"""Minimal FastAPI web UI over the same RAG core as the CLI.

Endpoints:
* ``GET /``        — serves the static chat page.
* ``GET /healthz`` — liveness probe.
* ``POST /api/ask`` — ``{question}`` → ``{answer, refused, citations}``.

The answerer is built lazily on first request and cached, so the server can
start without credentials and surface a clean error only when asked.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from ..config import load_settings
from ..errors import RagError, RetrievalError
from ..logging_utils import get_logger
from ..cli import build_answerer

_log = get_logger("rag.web")

app = FastAPI(title="Analytiverse Policy RAG")
_STATIC = Path(__file__).parent / "static"
_answerer = None

# Defense-in-depth headers (the page renders model output via innerHTML).
_SECURITY_HEADERS = {
    "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'",
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
}


@app.middleware("http")
async def security_headers(request: Request, call_next):
    response = await call_next(request)
    for header, value in _SECURITY_HEADERS.items():
        response.headers.setdefault(header, value)
    return response


def _resolve_answerer():
    global _answerer
    if _answerer is None:
        _answerer = build_answerer(load_settings())
    return _answerer


class AskRequest(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.post("/api/ask")
def api_ask(req: AskRequest):
    try:
        answer = _resolve_answerer().ask(req.question)
    except RetrievalError as exc:
        # Validation-style messages are safe and useful to the caller.
        raise HTTPException(status_code=400, detail=str(exc))
    except RagError as exc:
        # Backend/internal errors may embed provider URLs, hosts, or paths —
        # log the detail server-side and return a generic message to the client.
        _log.error("backend error serving /api/ask: %s", exc)
        raise HTTPException(status_code=502, detail="The model backend is unavailable. Please try again later.")

    return {
        "answer": answer.text,
        "refused": answer.refused,
        "citations": [
            {
                "section_id": c.section_id,
                "section_title": c.section_title,
                "policy_no": c.policy_no,
                "page": c.page,
            }
            for c in answer.citations
        ],
    }


@app.get("/")
def index():
    return FileResponse(_STATIC / "index.html")


app.mount("/static", StaticFiles(directory=str(_STATIC)), name="static")
