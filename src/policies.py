"""Deterministic scripted policies shared by training and evaluation."""
from __future__ import annotations

import random

from src.game_env import GameEnv


def stationary_action(_env: GameEnv, _role: str) -> int:
    return 0


class SeededRandomPolicy:
    def __init__(self, seed: int):
        self.rng = random.Random(seed)

    def __call__(self, env: GameEnv, role: str) -> int:
        legal = sorted(env.legal_actions(role))
        return self.rng.choice(legal)


def route_greedy_action(env: GameEnv, role: str) -> int:
    """Follow the role-aware waypoint using a locally legal cardinal move."""
    route_dx, route_dy = env.sense(role)[:2]
    if abs(route_dx) >= abs(route_dy):
        desired = 4 if route_dx > 0.0 else (3 if route_dx < 0.0 else 0)
    else:
        desired = 2 if route_dy > 0.0 else (1 if route_dy < 0.0 else 0)
    legal = env.legal_actions(role)
    if desired in legal:
        return desired
    preferences = []
    if route_dx > 0.0:
        preferences.append(4)
    elif route_dx < 0.0:
        preferences.append(3)
    if route_dy > 0.0:
        preferences.append(2)
    elif route_dy < 0.0:
        preferences.append(1)
    return next((action for action in preferences if action in legal), 0)
