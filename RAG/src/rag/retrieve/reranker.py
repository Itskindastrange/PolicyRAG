"""Optional cross-encoder reranker (default OFF).

When ``settings.rerank`` is false this is a pure passthrough. When enabled it
lazily loads a sentence-transformers CrossEncoder — which requires torch and
therefore raises a clear :class:`BackendError` on platforms where torch is
unavailable.
"""

from __future__ import annotations

from ..config import Settings
from ..errors import BackendError

_CROSS_ENCODER_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"


def maybe_rerank(query: str, hits: list, settings: Settings) -> list:
    """Return hits reordered by a cross-encoder, or unchanged if disabled."""
    if not settings.rerank or not hits:
        return hits

    try:
        from sentence_transformers import CrossEncoder
    except ImportError as exc:
        raise BackendError(
            "RERANK=true needs sentence-transformers (and torch), unavailable on "
            "Intel-mac/py3.13. Set RERANK=false or install on a supported platform."
        ) from exc

    model = CrossEncoder(_CROSS_ENCODER_MODEL)
    scores = model.predict([(query, h.text) for h in hits])
    order = sorted(range(len(hits)), key=lambda i: float(scores[i]), reverse=True)
    return [hits[i] for i in order]
