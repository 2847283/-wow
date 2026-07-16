"""Headless chase/runner environment with behavior telemetry."""
from __future__ import annotations

from dataclasses import dataclass, field
import math

from config.game_config import (
    CELL,
    CHASER_SPEED,
    RUNNER_SPEED,
    CHASE_RADIUS,
    MAX_FRAMES_PER_EPISODE,
)
from src.maze import Maze
from src.square import Square


ACTIONS = {
    0: (0.0, 0.0),
    1: (0.0, -1.0),
    2: (0.0, 1.0),
    3: (-1.0, 0.0),
    4: (1.0, 0.0),
}
NUM_ACTIONS = len(ACTIONS)
CHASER_COLOR = (220, 60, 60)
RUNNER_COLOR = (60, 140, 240)


def action_delta(action: int, role: str) -> tuple[float, float]:
    dx, dy = ACTIONS[action]
    speed = CHASER_SPEED if role == "chaser" else RUNNER_SPEED
    return dx * speed, dy * speed


def cell_center(cx: int, cy: int) -> tuple[float, float]:
    return cx * CELL + CELL / 2.0, cy * CELL + CELL / 2.0


@dataclass
class StepResult:
    done: bool
    winner: str | None
    frame: int


@dataclass
class RoleTelemetry:
    action_frames: int = 0
    non_stationary_actions: int = 0
    wall_attempts: int = 0
    stagnant_frames: int = 0
    current_stagnation: int = 0
    max_stagnation: int = 0
    visited: set[tuple[int, int]] = field(default_factory=set)
    start_route_distance: float = 0.0
    closest_route_distance: float = 0.0
    farthest_route_distance: float = 0.0
    final_route_distance: float = 0.0


class GameEnv:
    def __init__(self, maze: Maze):
        self.maze = maze
        self.chaser: Square = None  # type: ignore[assignment]
        self.runner: Square = None  # type: ignore[assignment]
        self.frame = 0
        self.done = False
        self.winner: str | None = None
        self.telemetry: dict[str, RoleTelemetry] = {}
        self.reset()

    def reset(self) -> None:
        ccx, ccy = self.maze.chaser_start_cell
        rcx, rcy = self.maze.runner_start_cell
        self.chaser = Square(*cell_center(ccx, ccy), color=CHASER_COLOR)
        self.runner = Square(*cell_center(rcx, rcy), color=RUNNER_COLOR)
        self.frame = 0
        self.done = False
        self.winner = None
        from src.sensors import route_distance_pixels

        distance = route_distance_pixels(
            self.chaser.x,
            self.chaser.y,
            self.runner.x,
            self.runner.y,
            self.maze,
        )
        self.telemetry = {}
        for role, actor in (("chaser", self.chaser), ("runner", self.runner)):
            cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
            self.telemetry[role] = RoleTelemetry(
                visited={cell},
                start_route_distance=distance,
                closest_route_distance=distance,
                farthest_route_distance=distance,
                final_route_distance=distance,
            )

    def _actor(self, role: str) -> Square:
        if role == "chaser":
            return self.chaser
        if role == "runner":
            return self.runner
        raise ValueError(f"unknown role: {role!r}")

    def sense(
            self,
            role: str,
            *,
            sensor_version: str | None = None,
            ) -> list[float]:
        from src.sensors import CURRENT_SENSOR_VERSION, observe

        sensor_version = sensor_version or CURRENT_SENSOR_VERSION
        if role == "chaser":
            features = observe(
                self.chaser.x,
                self.chaser.y,
                self.runner.x,
                self.runner.y,
                self.maze,
                role=role,
                sensor_version=sensor_version,
            )
        elif role == "runner":
            features = observe(
                self.runner.x,
                self.runner.y,
                self.chaser.x,
                self.chaser.y,
                self.maze,
                role=role,
                sensor_version=sensor_version,
            )
        else:
            raise ValueError(f"unknown role: {role!r}")
        legal = self.legal_actions(role)
        for action in (1, 2, 3, 4):
            features.append(1.0 if action in legal else 0.0)
        return features

    def legal_actions(self, role: str) -> set[int]:
        actor = self._actor(role)
        legal = {0}
        for action in range(1, NUM_ACTIONS):
            dx, dy = action_delta(action, role)
            if actor.can_move(dx, dy, self.maze):
                legal.add(action)
        return legal

    def _record_action(
            self,
            role: str,
            action: int,
            before: tuple[float, float],
            attempted_wall: bool,
            ) -> None:
        actor = self._actor(role)
        moved = (actor.x, actor.y) != before
        values = self.telemetry[role]
        values.action_frames += 1
        if action != 0:
            values.non_stationary_actions += 1
        actually_blocked = action != 0 and not moved
        if attempted_wall or actually_blocked:
            values.wall_attempts += 1
        if moved:
            values.current_stagnation = 0
        else:
            values.stagnant_frames += 1
            values.current_stagnation += 1
            values.max_stagnation = max(
                values.max_stagnation,
                values.current_stagnation,
            )
        values.visited.add(
            self.maze.pixel_to_cell(int(actor.x), int(actor.y))
        )

    def _record_route_distance(self) -> None:
        from src.sensors import route_distance_pixels

        distance = route_distance_pixels(
            self.chaser.x,
            self.chaser.y,
            self.runner.x,
            self.runner.y,
            self.maze,
        )
        for values in self.telemetry.values():
            values.closest_route_distance = min(
                values.closest_route_distance, distance,
            )
            values.farthest_route_distance = max(
                values.farthest_route_distance, distance,
            )
            values.final_route_distance = distance

    def step(
            self,
            chaser_action: int,
            runner_action: int,
            *,
            chaser_attempted_wall: bool = False,
            runner_attempted_wall: bool = False,
            ) -> StepResult:
        if self.done:
            return StepResult(True, self.winner, self.frame)

        chaser_before = self.chaser.x, self.chaser.y
        runner_before = self.runner.x, self.runner.y
        self.chaser.move(*action_delta(chaser_action, "chaser"), self.maze)
        self.runner.move(*action_delta(runner_action, "runner"), self.maze)
        self.frame += 1
        self._record_action(
            "chaser", chaser_action, chaser_before, chaser_attempted_wall,
        )
        self._record_action(
            "runner", runner_action, runner_before, runner_attempted_wall,
        )
        self._record_route_distance()

        distance = math.hypot(
            self.chaser.x - self.runner.x,
            self.chaser.y - self.runner.y,
        )
        if distance <= CHASE_RADIUS:
            self.done = True
            self.winner = "chaser"
        elif self.frame >= MAX_FRAMES_PER_EPISODE:
            self.done = True
            self.winner = "runner"
        return StepResult(self.done, self.winner, self.frame)

    def telemetry_snapshot(self, role: str) -> dict[str, float | int]:
        values = self.telemetry[role]
        frames = values.action_frames
        if role == "chaser":
            route_progress = max(
                0.0,
                values.start_route_distance - values.closest_route_distance,
            )
        else:
            route_progress = max(
                0.0,
                values.farthest_route_distance - values.start_route_distance,
            )
        return {
            "action_frames": frames,
            "non_stationary_actions": values.non_stationary_actions,
            "wall_attempts": values.wall_attempts,
            "wall_rate": values.wall_attempts / frames if frames else 0.0,
            "stagnant_frames": values.stagnant_frames,
            "stagnation_rate": values.stagnant_frames / frames if frames else 0.0,
            "max_stagnation": values.max_stagnation,
            "visited_cells": len(values.visited),
            "start_route_distance": values.start_route_distance,
            "closest_route_distance": values.closest_route_distance,
            "farthest_route_distance": values.farthest_route_distance,
            "final_route_distance": values.final_route_distance,
            "route_progress": route_progress,
        }
