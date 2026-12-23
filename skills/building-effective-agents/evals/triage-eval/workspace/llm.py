"""The model client our agents use. Messages and replies follow the Anthropic Messages shape."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class ModelError(Exception):
    """The model call failed (overloaded, network, bad request)."""


@dataclass
class Reply:
    content: list[dict[str, Any]]  # {"type": "text", "text"} or {"type": "tool_use", "id", "name", "input"}
    stop_reason: str  # "end_turn", "tool_use" or "max_tokens"
    usage: dict[str, int] = field(default_factory=dict)


class Client(Protocol):
    def create(self, system: str, messages: list[dict[str, Any]], tools: list[dict[str, Any]]) -> Reply:
        """One model call. A tool result goes back as a user message with content blocks
        {"type": "tool_result", "tool_use_id": ..., "content": str, "is_error": bool}. Raises ModelError."""
        ...
