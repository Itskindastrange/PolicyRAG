import logging

from rag.logging_utils import get_logger, log_event


def test_get_logger_returns_named_logger():
    assert get_logger("rag.test").name == "rag.test"


def test_log_event_redacts_secret_named_fields(caplog):
    logger = get_logger("rag.redact")
    with caplog.at_level(logging.INFO, logger="rag.redact"):
        log_event(logger, "auth", backend="gemini", google_api_key="super-secret-value")

    message = caplog.records[-1].getMessage()
    assert "event=auth" in message
    assert "backend=gemini" in message
    assert "super-secret-value" not in message
    assert "google_api_key=***" in message
