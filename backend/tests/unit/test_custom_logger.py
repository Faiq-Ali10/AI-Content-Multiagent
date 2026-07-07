from __future__ import annotations

import json
import logging

from logger.custom_logger import JSONConsoleLogger, JsonConsoleFormatter, get_logger


def test_json_console_formatter_emits_expected_payload_shape():
    formatter = JsonConsoleFormatter()
    record = logging.LogRecord(
        name="content_agent.tests",
        level=logging.INFO,
        pathname=__file__,
        lineno=12,
        msg="hello world",
        args=(),
        exc_info=None,
    )
    record.log_type = "api_access"
    record.module_name = "backend.main"
    record.extra_fields = {"path": "/api/generate", "status": 200}

    payload = json.loads(formatter.format(record))

    assert payload["type"] == "api_access"
    assert payload["log"] == "hello world"
    assert payload["module"] == "backend.main"
    assert payload["path"] == "/api/generate"
    assert payload["status"] == 200
    assert payload["time"].endswith("Z")


def test_get_logger_reuses_handler_for_same_name():
    name = "content_agent.logger.tests.reuse"
    logger_one = get_logger(name)
    logger_two = get_logger(name)

    assert isinstance(logger_one, JSONConsoleLogger)
    assert logger_one is not logger_two
    assert len(logging.getLogger(name).handlers) == 1


def test_logger_helpers_emit_json_lines(capsys, monkeypatch):
    from logger import custom_logger
    monkeypatch.setattr(custom_logger, "_APP_ENV", "production")
    
    logger = get_logger("content_agent.logger.tests.output")

    logger.app_system("boot complete", extra_fields={"phase": "startup"})
    logger.api_access("request received", extra_fields={"route": "/api/generate"})
    logger.agent_history("router selected music")

    try:
        1 / 0
    except ZeroDivisionError:
        logger.errors("division failed", exc_info=True)

    lines = [line for line in capsys.readouterr().out.splitlines() if line.strip()]
    assert len(lines) == 4

    app_system = json.loads(lines[0])
    api_access = json.loads(lines[1])
    agent_history = json.loads(lines[2])
    errors = json.loads(lines[3])

    assert app_system["type"] == "app_system"
    assert app_system["log"] == "boot complete"
    assert app_system["phase"] == "startup"

    assert api_access["type"] == "api_access"
    assert api_access["route"] == "/api/generate"

    assert agent_history["type"] == "agent_history"
    assert agent_history["log"] == "router selected music"

    assert errors["type"] == "errors"
    assert errors["log"] == "division failed"
    assert "ZeroDivisionError" in errors["exception"]
