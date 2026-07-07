from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

# Ensure .env is loaded even when this module is imported before config.py
load_dotenv(dotenv_path=Path(__file__).resolve().parents[1] / ".env")

_APP_ENV: str = os.getenv("APP_ENV", "development").strip().lower()

# ---------------------------------------------------------------------------
# ANSI colour helpers (used only in development mode)
# ---------------------------------------------------------------------------
_RESET    = "\033[0m"
_BOLD     = "\033[1m"
_DIM      = "\033[2m"

_LEVEL_COLOURS: dict[int, str] = {
    logging.DEBUG:    "\033[36m",    # cyan
    logging.INFO:     "\033[32m",    # green
    logging.WARNING:  "\033[33m",    # yellow
    logging.ERROR:    "\033[31m",    # red
    logging.CRITICAL: "\033[35m",    # magenta
}

_MODULE_COLOUR  = "\033[34m"    # blue       – module name
_MSG_COLOUR     = "\033[97m"    # bright white – message text
_STATE_COLOUR   = "\033[96m"    # bright cyan  – state block header
_AGENT_COLOUR   = "\033[93m"    # bright yellow – agent output header
_KEY_COLOUR     = "\033[35m"    # magenta      – key names inside blocks
_VAL_COLOUR     = "\033[37m"    # light grey   – values inside blocks
_REASON_COLOUR  = "\033[33m"    # yellow       – reasoning text
_BORDER_COLOUR  = "\033[90m"    # dark grey    – box-drawing characters


# ---------------------------------------------------------------------------
# Low-level helpers
# ---------------------------------------------------------------------------

def _box(title: str, body: str, title_colour: str, width: int = 72) -> str:
    """Render a Unicode box with a coloured title and plain body lines."""
    top    = f"{_BORDER_COLOUR}╔{'═' * (width - 2)}╗{_RESET}"
    bottom = f"{_BORDER_COLOUR}╚{'═' * (width - 2)}╝{_RESET}"

    # Title line
    inner_width = width - 4  # 2 borders + 2 spaces padding
    title_text  = f" {title_colour}{_BOLD}{title}{_RESET} "
    # visible length without ANSI escapes for padding
    vis_len     = len(title) + 2
    pad         = max(0, inner_width - vis_len)
    title_line  = (
        f"{_BORDER_COLOUR}║ {_RESET}"
        f"{title_text}"
        f"{' ' * pad}"
        f"{_BORDER_COLOUR} ║{_RESET}"
    )

    sep = f"{_BORDER_COLOUR}╠{'═' * (width - 2)}╣{_RESET}"

    body_lines = []
    for raw in body.splitlines():
        # Truncate very long lines to fit inside the box
        if len(raw) > inner_width:
            raw = raw[: inner_width - 3] + "..."
        pad_r = max(0, inner_width - len(raw))
        body_lines.append(
            f"{_BORDER_COLOUR}║ {_RESET}{raw}{' ' * pad_r}{_BORDER_COLOUR} ║{_RESET}"
        )

    return "\n".join([top, title_line, sep] + body_lines + [bottom])


def _fmt_state_body(state: dict[str, Any]) -> str:
    """Format a LangGraph state dict into readable lines."""
    _SKIP = {"messages", "video_b64", "media_data"}
    lines = []

    # Messages summary
    msgs = state.get("messages", [])
    if msgs:
        lines.append(
            f"{_KEY_COLOUR}messages{_RESET}  "
            f"{_VAL_COLOUR}({len(msgs)} messages){_RESET}"
        )
        for m in msgs[-3:]:          # show only last 3 to keep output short
            role    = type(m).__name__.replace("Message", "").upper()
            content = str(getattr(m, "content", "")).replace("\n", " ")
            if len(content) > 80:
                content = content[:77] + "..."
            lines.append(f"  {_DIM}{role}:{_RESET} {_VAL_COLOUR}{content}{_RESET}")

    # All other non-skipped, non-None fields
    for k, v in state.items():
        if k in _SKIP or v is None:
            continue
        if k == "messages":
            continue
        val_str = str(v).replace("\n", " ")
        if len(val_str) > 80:
            val_str = val_str[:77] + "..."
        lines.append(f"{_KEY_COLOUR}{k}{_RESET}  {_VAL_COLOUR}{val_str}{_RESET}")

    return "\n".join(lines) if lines else "(empty state)"


def _fmt_agent_body(
    agent: str,
    output: Any,
    reasoning: str | None,
) -> str:
    """Format agent output + optional reasoning into readable lines."""
    lines: list[str] = []

    lines.append(f"{_KEY_COLOUR}agent   {_RESET}  {_AGENT_COLOUR}{_BOLD}{agent}{_RESET}")

    # Output
    if isinstance(output, dict):
        for k, v in output.items():
            if k in ("media_data", "video_b64", "audio_b64", "image_b64"):
                val_str = "<binary data omitted>"
            else:
                val_str = str(v).replace("\n", " ")
                if len(val_str) > 80:
                    val_str = val_str[:77] + "..."
            lines.append(f"{_KEY_COLOUR}{k:<16}{_RESET}  {_VAL_COLOUR}{val_str}{_RESET}")
    else:
        out_str = str(output).replace("\n", " ")
        if len(out_str) > 80:
            out_str = out_str[:77] + "..."
        lines.append(f"{_KEY_COLOUR}output  {_RESET}  {_VAL_COLOUR}{out_str}{_RESET}")

    # Reasoning
    if reasoning:
        lines.append("")
        lines.append(f"{_REASON_COLOUR}{_BOLD}Reasoning:{_RESET}")
        for chunk in [reasoning[i: i + 68] for i in range(0, len(reasoning), 68)]:
            lines.append(f"  {_REASON_COLOUR}{chunk}{_RESET}")

    return "\n".join(lines)


# ---------------------------------------------------------------------------
# Production formatter – compact JSON (unchanged behaviour)
# ---------------------------------------------------------------------------
class JsonConsoleFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "time": datetime.fromtimestamp(record.created, tz=timezone.utc)
            .isoformat()
            .replace("+00:00", "Z"),
            "type": getattr(record, "log_type", "app_system"),
            "log": record.getMessage(),
        }

        module_name = getattr(record, "module_name", None)
        if module_name:
            payload["module"] = module_name

        extra_fields = getattr(record, "extra_fields", None)
        if isinstance(extra_fields, dict) and extra_fields:
            payload.update(extra_fields)

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        return json.dumps(payload, ensure_ascii=False)


# ---------------------------------------------------------------------------
# Development formatter – clean, human-readable plain-text
# ---------------------------------------------------------------------------
class DevConsoleFormatter(logging.Formatter):
    """Strips JSON entirely and prints a coloured, readable line:

        [LEVEL]  module_name » message
    """

    def format(self, record: logging.LogRecord) -> str:  # noqa: A003
        # Pre-rendered rich blocks bypass the normal line format
        raw_block: str | None = getattr(record, "_raw_block", None)
        if raw_block is not None:
            return raw_block

        level_colour = _LEVEL_COLOURS.get(record.levelno, "")
        level_label  = f"{_BOLD}{level_colour}[{record.levelname:<8}]{_RESET}"

        module_name: str | None = getattr(record, "module_name", None)
        if module_name:
            module_part = f"  {_MODULE_COLOUR}{_BOLD}{module_name}{_RESET}"
        else:
            module_part = ""

        message = f"  {_MSG_COLOUR}{record.getMessage()}{_RESET}"

        line = f"{level_label}{module_part}{message}"

        if record.exc_info:
            line += "\n" + self.formatException(record.exc_info)

        return line


# ---------------------------------------------------------------------------
# Logger class
# ---------------------------------------------------------------------------
class JSONConsoleLogger:
    def __init__(self, name: str) -> None:
        self._env = _APP_ENV
        self._logger = logging.getLogger(name)
        if not self._logger.handlers:
            handler = logging.StreamHandler(sys.stdout)

            if self._env == "production":
                handler.setFormatter(JsonConsoleFormatter())
            else:
                handler.setFormatter(DevConsoleFormatter())

            self._logger.addHandler(handler)
            # Show DEBUG blocks (dev_state / dev_agent_output) only in dev mode
            self._logger.setLevel(
                logging.DEBUG if self._env != "production" else logging.INFO
            )
            self._logger.propagate = False

    def _log(
        self,
        log_type: str,
        message: str,
        *,
        level: int = logging.INFO,
        module_name: str | None = None,
        extra_fields: dict[str, Any] | None = None,
        exc_info: Any = None,
    ) -> None:
        self._logger.log(
            level,
            message,
            extra={
                "log_type": log_type,
                "module_name": module_name,
                "extra_fields": extra_fields or {},
            },
            exc_info=exc_info,
        )

    # ------------------------------------------------------------------
    # Standard log methods
    # ------------------------------------------------------------------

    def errors(
        self,
        message: str,
        *,
        module_name: str | None = None,
        extra_fields: dict[str, Any] | None = None,
        exc_info: Any = None,
    ) -> None:
        if module_name is None:
            module_name = self._logger.name
        self._log(
            "errors",
            message,
            level=logging.ERROR,
            module_name=module_name,
            extra_fields=extra_fields,
            exc_info=exc_info,
        )

    def agent_history(
        self,
        message: str,
        *,
        module_name: str | None = None,
        extra_fields: dict[str, Any] | None = None,
    ) -> None:
        if module_name is None:
            module_name = self._logger.name
        self._log(
            "agent_history",
            message,
            level=logging.INFO,
            module_name=module_name,
            extra_fields=extra_fields,
        )

    def api_access(
        self,
        message: str,
        *,
        module_name: str | None = None,
        extra_fields: dict[str, Any] | None = None,
    ) -> None:
        if module_name is None:
            module_name = self._logger.name
        self._log(
            "api_access",
            message,
            level=logging.INFO,
            module_name=module_name,
            extra_fields=extra_fields,
        )

    def app_system(
        self,
        message: str,
        *,
        module_name: str | None = None,
        extra_fields: dict[str, Any] | None = None,
    ) -> None:
        if module_name is None:
            module_name = self._logger.name
        self._log(
            "app_system",
            message,
            level=logging.INFO,
            module_name=module_name,
            extra_fields=extra_fields,
        )

    # ------------------------------------------------------------------
    # Development-only rich log methods
    # ------------------------------------------------------------------

    def dev_state(
        self,
        label: str,
        state: dict[str, Any],
        *,
        module_name: str | None = None,
    ) -> None:
        """Print a framed snapshot of the current LangGraph state.

        No-op in production mode.
        """
        if self._env == "production":
            return

        if module_name is None:
            module_name = self._logger.name

        title = f"STATE SNAPSHOT  ·  {label}"
        body  = _fmt_state_body(state)
        block = _box(title, body, _STATE_COLOUR)

        record = self._logger.makeRecord(
            self._logger.name,
            logging.DEBUG,
            "(dev)",
            0,
            "",
            (),
            None,
        )
        record._raw_block = block  # type: ignore[attr-defined]
        self._logger.handle(record)

    def dev_agent_output(
        self,
        agent: str,
        output: Any,
        *,
        reasoning: str | None = None,
        module_name: str | None = None,
    ) -> None:
        """Print a framed block showing an agent's output and reasoning.

        No-op in production mode.
        """
        if self._env == "production":
            return

        if module_name is None:
            module_name = self._logger.name

        title = f"AGENT OUTPUT  ·  {agent.upper()}"
        body  = _fmt_agent_body(agent, output, reasoning)
        block = _box(title, body, _AGENT_COLOUR)

        record = self._logger.makeRecord(
            self._logger.name,
            logging.DEBUG,
            "(dev)",
            0,
            "",
            (),
            None,
        )
        record._raw_block = block  # type: ignore[attr-defined]
        self._logger.handle(record)


def get_logger(name: str) -> JSONConsoleLogger:
    return JSONConsoleLogger(name)


logger = get_logger("content_agent")
