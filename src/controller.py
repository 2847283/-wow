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
            *,
            allow_stationary: bool = True,
            ) -> ActionDecision:
        inputs = getattr(self.net, "input_nodes", None)
        if inputs is not None:
            expected = len(inputs)
            if len(obs) > expected:
                raise ValueError(
                    f"observation has {len(obs)} values; network expects {expected}"
                )
            if len(obs) < expected:
                obs = [*obs, *([0.0] * (expected - len(obs)))]
        outputs = self.net.activate(obs)
        if len(outputs) < NUM_ACTIONS:
            raise ValueError(
                f"network returned {len(outputs)} outputs; expected {NUM_ACTIONS}"
            )
        requested_candidates = (
            range(NUM_ACTIONS) if allow_stationary else range(1, NUM_ACTIONS)
        )
        requested = max(
            requested_candidates,
            key=lambda index: (outputs[index], -index),
        )
        legal = set(range(NUM_ACTIONS)) if legal_actions is None else {
            action for action in legal_actions if 0 <= action < NUM_ACTIONS
        }
        if not legal:
            raise ValueError("legal_actions must contain at least one action")
        selectable = legal
        if not allow_stationary:
            moving = legal - {0}
            if moving:
                selectable = moving
        selected = max(
            selectable,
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
            *,
            allow_stationary: bool = True,
            ) -> int:
        return self.decide(
            obs,
            legal_actions,
            allow_stationary=allow_stationary,
        ).action


def controller_from_genome(genome, config) -> Controller:
    net = AllocationLightFeedForwardNetwork.create(genome, config)
    return Controller(net)
