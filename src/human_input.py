"""Stateful keyboard action ordering independent of pygame."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class HumanInputBuffer:
    turn_buffer_frames: int = 6
    _held_recency: list[int] = field(default_factory=list)
    _buffered_action: int | None = None
    _buffer_remaining: int = 0

    def decide(
            self,
            held_actions: set[int],
            pressed_actions: list[int],
            legal_actions: set[int],
            ) -> int:
        held = {action for action in held_actions if action != 0}
        self._held_recency = [
            action for action in self._held_recency if action in held
        ]
        for action in sorted(held):
            if action not in self._held_recency:
                self._held_recency.append(action)

        for action in pressed_actions:
            if action == 0:
                continue
            if action in self._held_recency:
                self._held_recency.remove(action)
            if action in held:
                self._held_recency.append(action)
            self._buffered_action = action
            self._buffer_remaining = self.turn_buffer_frames

        candidates: list[int] = []
        if self._buffered_action is not None and self._buffer_remaining > 0:
            candidates.append(self._buffered_action)
        candidates.extend(reversed(self._held_recency))
        selected = next(
            (action for action in candidates if action in legal_actions),
            0,
        )

        if self._buffer_remaining > 0:
            self._buffer_remaining -= 1
            if self._buffer_remaining == 0:
                self._buffered_action = None
        return selected
