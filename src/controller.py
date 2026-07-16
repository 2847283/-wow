"""Map network outputs to deterministic, locally legal game actions."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from src.game_env import NUM_ACTIONS
from src.neat_network import AllocationLightFeedForwardNetwork


@dataclass(frozen=True)
class ActionDecision:
    action: int
    requested_action: int
    attempted_wall: bool


class Controller:
    def __init__(self, net):
        self.net = net

    def decide(
            self,
            obs: list[float],
            legal_actions: Iterable[int] | None = None,
            ) -> ActionDecision:
        outputs = self.net.activate(obs)
        if len(outputs) < NUM_ACTIONS:
            raise ValueError(
                f"network returned {len(outputs)} outputs; expected {NUM_ACTIONS}"
            )
        requested = max(
            range(NUM_ACTIONS),
            key=lambda index: (outputs[index], -index),
        )
        legal = set(range(NUM_ACTIONS)) if legal_actions is None else {
            action for action in legal_actions if 0 <= action < NUM_ACTIONS
        }
        if not legal:
            raise ValueError("legal_actions must contain at least one action")
        selected = max(
            legal,
            key=lambda index: (outputs[index], -index),
        )
        return ActionDecision(
            action=selected,
            requested_action=requested,
            attempted_wall=requested != 0 and requested not in legal,
        )

    def act(
            self,
            obs: list[float],
            legal_actions: Iterable[int] | None = None,
            ) -> int:
        return self.decide(obs, legal_actions).action


def controller_from_genome(genome, config) -> Controller:
    net = AllocationLightFeedForwardNetwork.create(genome, config)
    return Controller(net)
