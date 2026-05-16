"""L1 conversation buffer — ring buffer of recent session turns."""

from __future__ import annotations

from collections import defaultdict, deque
from typing import Literal

Role = Literal["user", "assistant"]


class ConversationBuffer:
    """FIFO ring buffer of (role, content) tuples per session."""

    def __init__(self, *, max_turns: int = 20) -> None:
        self._max_turns = max_turns
        self._buffers: dict[str, deque[tuple[Role, str]]] = defaultdict(
            lambda: deque(maxlen=self._max_turns),
        )

    def append(self, session_id: str, role: Role, content: str) -> None:
        """Append a turn to the session buffer."""
        self._buffers[session_id].append((role, content))

    def get_turns(self, session_id: str) -> list[tuple[Role, str]]:
        """Return a copy of turns for the session."""
        return list(self._buffers.get(session_id, []))

    def to_messages(self, session_id: str) -> list[dict[str, str]]:
        """Return turns in Anthropic message list format."""
        return [{"role": role, "content": content} for role, content in self.get_turns(session_id)]

    def clear(self, session_id: str) -> None:
        """Clear conversation history for a session."""
        self._buffers.pop(session_id, None)
