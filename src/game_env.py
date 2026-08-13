"""Headless chase/runner environment with behavior telemetry."""
from __future__ import annotations

from dataclasses import dataclass, field
import math

from config.game_config import (
    CELL,
    CHASER_PARALLEL_BOUNDARY_CELLS,
    CHASER_PARALLEL_MAX_HORIZONTAL_CELLS,
    CHASER_PARALLEL_MIN_VERTICAL_CELLS,
    CHASER_PARALLEL_STREAK_FRAMES,
    CHASER_TARGET_COMMIT_FRAMES,
    CHASER_TARGET_COOLDOWN_FRAMES,
    CHASER_SPEED,
    LEGACY_RUNNER_SPEED,
    LEGACY_CHASER_PARALLEL_STREAK_FRAMES,
    RUNNER_SPEED,
    RUNNER_BOUNDARY_SAFETY_MARGIN,
    RUNNER_PROJECTED_THREAT_ROUTE_THRESHOLD,
    RUNNER_TACTICAL_RADIUS,
    RUNNER_TARGET_SWITCH_MARGIN,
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


def action_delta(
        action: int,
        role: str,
        sensor_version: str | None = None,
        ) -> tuple[float, float]:
    dx, dy = ACTIONS[action]
    if role == "chaser":
        speed = CHASER_SPEED
    elif role == "runner":
        from src.sensors import (
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        )

        speed = (
            RUNNER_SPEED
            if sensor_version in (
                None,
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
                NONBACKTRACKING_SENSOR_VERSION,
                JUNCTION_ALIGNMENT_SENSOR_VERSION,
                SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
                INNER_FRONTIER_SENSOR_VERSION,
            )
            else LEGACY_RUNNER_SPEED
        )
    else:
        raise ValueError(f"unknown role: {role!r}")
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
    def __init__(self, maze: Maze, *, sensor_version: str | None = None):
        from src.sensors import CURRENT_SENSOR_VERSION, sensor_input_size

        self.maze = maze
        self.initial_sensor_version = sensor_version or CURRENT_SENSOR_VERSION
        sensor_input_size(self.initial_sensor_version)
        self.chaser: Square = None  # type: ignore[assignment]
        self.runner: Square = None  # type: ignore[assignment]
        self.frame = 0
        self.done = False
        self.winner: str | None = None
        self.telemetry: dict[str, RoleTelemetry] = {}
        self.navigation_guards = {}
        self.entered_from_cells: dict[str, tuple[int, int] | None] = {}
        self.previous_center_cells: dict[str, tuple[int, int] | None] = {}
        self.last_center_cells: dict[str, tuple[int, int]] = {}
        self.traversal_actions: dict[str, int] = {}
        self.last_actions: dict[str, int] = {}
        self.sensor_versions: dict[str, str] = {}
        self.runner_tactical_goal: tuple[int, int] | None = None
        self.chaser_pursuit_goal: tuple[int, int] | None = None
        self.chaser_pursuit_goal_frame = 0
        self.chaser_parallel_streak = 0
        self.chaser_pursuit_cooldown_until = 0
        self.runner_goal_cache_key: tuple[object, ...] | None = None
        self.runner_goal_cache_value: tuple[int, int] | None = None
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
        from src.navigation_guard import NavigationGuard

        self.navigation_guards = {
            "chaser": NavigationGuard("chaser"),
            "runner": NavigationGuard("runner"),
        }
        self.entered_from_cells = {"chaser": None, "runner": None}
        self.previous_center_cells = {"chaser": None, "runner": None}
        self.last_center_cells = {
            "chaser": (ccx, ccy),
            "runner": (rcx, rcy),
        }
        self.traversal_actions = {"chaser": 0, "runner": 0}
        self.last_actions = {"chaser": 0, "runner": 0}
        self.sensor_versions = {
            "chaser": self.initial_sensor_version,
            "runner": self.initial_sensor_version,
        }
        self.runner_tactical_goal = None
        self.chaser_pursuit_goal = None
        self.chaser_pursuit_goal_frame = 0
        self.chaser_parallel_streak = 0
        self.chaser_pursuit_cooldown_until = 0
        self.runner_goal_cache_key = None
        self.runner_goal_cache_value = None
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

    def _floor_nonbacktracking_gains(
            self,
            role: str,
            gains: list[float],
            legal_actions: set[int],
            ) -> list[float]:
        """Prefer any non-backtracking exit when centered at a junction."""
        actor = self._actor(role)
        cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
        if (actor.x, actor.y) != cell_center(*cell):
            return gains
        previous = self.previous_center_cells[role]
        if previous is None:
            return gains
        delta = previous[0] - cell[0], previous[1] - cell[1]
        back_action = {
            (0, -1): 1,
            (0, 1): 2,
            (-1, 0): 3,
            (1, 0): 4,
        }.get(delta)
        moving = set(legal_actions) - {0}
        alternatives = moving - ({back_action} if back_action else set())
        if back_action not in moving or not alternatives:
            return gains
        floored = list(gains)
        floored[back_action - 1] = -1.0
        for action in alternatives:
            floored[action - 1] = max(0.0, floored[action - 1])
        return floored

    def _project_position(
            self,
            role: str,
            action: int,
            ) -> tuple[float, float]:
        """Project one action through the same movement and collision physics."""
        actor = self._actor(role)
        projected = Square(actor.x, actor.y, actor.color)
        dx, dy = self._movement_delta(role, action)
        projected.move(dx, dy, self.maze)
        return projected.x, projected.y

    def _projected_runner_threat_gains(
            self,
            legal_actions: set[int],
            fallback_gains: list[float],
            *,
            promote_best_safe: bool,
            ) -> list[float] | None:
        """Expose avoidable next-frame captures inside the local threat window."""
        chaser_action = self.last_actions["chaser"]
        if chaser_action == 0:
            return None
        from src.sensors import route_distance_pixels

        current_route = route_distance_pixels(
            self.chaser.x,
            self.chaser.y,
            self.runner.x,
            self.runner.y,
            self.maze,
        )
        if current_route > RUNNER_PROJECTED_THREAT_ROUTE_THRESHOLD:
            return None

        projected_chaser = self._project_position("chaser", chaser_action)
        outcomes: dict[int, tuple[bool, float, float]] = {}
        for action in sorted(legal_actions - {0}):
            projected_runner = self._project_position("runner", action)
            euclidean = math.hypot(
                projected_runner[0] - projected_chaser[0],
                projected_runner[1] - projected_chaser[1],
            )
            route = route_distance_pixels(
                projected_chaser[0],
                projected_chaser[1],
                projected_runner[0],
                projected_runner[1],
                self.maze,
            )
            outcomes[action] = (euclidean > CHASE_RADIUS, route, euclidean)
        if not outcomes:
            return None

        safe = [action for action, values in outcomes.items() if values[0]]
        unsafe = [action for action, values in outcomes.items() if not values[0]]
        gains = [0.0, 0.0, 0.0, 0.0]
        if safe and unsafe:
            for action in unsafe:
                gains[action - 1] = -1.0
            if promote_best_safe:
                best_safe = max(
                    safe,
                    key=lambda action: (
                        outcomes[action][1],
                        outcomes[action][2],
                        -action,
                    ),
                )
                gains[best_safe - 1] = 1.0
            else:
                for action in safe:
                    gains[action - 1] = max(
                        0.0, fallback_gains[action - 1],
                    )
            return gains

        projected_current_route = route_distance_pixels(
            projected_chaser[0],
            projected_chaser[1],
            self.runner.x,
            self.runner.y,
            self.maze,
        )
        for action, (_is_safe, route, _euclidean) in outcomes.items():
            gains[action - 1] = max(
                -1.0,
                min((route - projected_current_route) / CELL, 1.0),
            )
        return gains

    def sense(
            self,
            role: str,
            *,
            sensor_version: str | None = None,
            ) -> list[float]:
        from src.sensors import (
            ACTION_HISTORY_SENSOR_VERSION,
            BALANCED_BIPOLAR_SENSOR_VERSION,
            BIPOLAR_LEGALITY_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
            CENTER_AWARE_EXIT_SENSOR_VERSION,
            CELL_EXIT_LEGALITY_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
            observe,
        )

        if sensor_version is None:
            sensor_version = self.sensor_versions.get(
                role, CURRENT_SENSOR_VERSION,
            )
        else:
            self.sensor_versions[role] = sensor_version
        goal_cell = self.navigation_goal_cell(
            role, sensor_version=sensor_version,
        )
        if role == "chaser":
            features = observe(
                self.chaser.x,
                self.chaser.y,
                self.runner.x,
                self.runner.y,
                self.maze,
                role=role,
                sensor_version=sensor_version,
                goal_cell=goal_cell,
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
                goal_cell=goal_cell,
            )
        else:
            raise ValueError(f"unknown role: {role!r}")
        legal = self.legal_actions(role, sensor_version=sensor_version)
        for action in (1, 2, 3, 4):
            features.append(
                1.0
                if action in legal
                else (
                    -1.0
                    if sensor_version in (
                        CURRENT_SENSOR_VERSION,
                        PROJECTED_THREAT_SENSOR_VERSION,
                        THREAT_AWARE_SENSOR_VERSION,
                        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                        INTERCEPT_ESCAPE_SENSOR_VERSION,
                        NONBACKTRACKING_SENSOR_VERSION,
                        JUNCTION_ALIGNMENT_SENSOR_VERSION,
                        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
                        DUAL_ACTION_STATE_SENSOR_VERSION,
                        INNER_FRONTIER_SENSOR_VERSION,
                        TRAVERSAL_HISTORY_SENSOR_VERSION,
                        CELL_TRAVERSAL_SENSOR_VERSION,
                        ACTION_HISTORY_SENSOR_VERSION,
                        BALANCED_BIPOLAR_SENSOR_VERSION,
                        NONSTATIONARY_POLICY_SENSOR_VERSION,
                        CENTER_AWARE_EXIT_SENSOR_VERSION,
                        CELL_EXIT_LEGALITY_SENSOR_VERSION,
                        BIPOLAR_LEGALITY_SENSOR_VERSION,
                    )
                    else 0.0
                )
            )
        from src.sensors import (
            ACTION_HISTORY_SENSOR_VERSION,
            ALIGNED_GAIN_SENSOR_VERSION,
            BALANCED_BIPOLAR_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
            ENTRY_ALIGNED_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            STABLE_TARGET_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            TACTICAL_GAIN_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
        )
        if sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
            ACTION_HISTORY_SENSOR_VERSION,
            BALANCED_BIPOLAR_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            CENTER_AWARE_EXIT_SENSOR_VERSION,
            CELL_EXIT_LEGALITY_SENSOR_VERSION,
            BIPOLAR_LEGALITY_SENSOR_VERSION,
            STABLE_TARGET_SENSOR_VERSION,
            ENTRY_ALIGNED_SENSOR_VERSION,
            ALIGNED_GAIN_SENSOR_VERSION,
            TACTICAL_GAIN_SENSOR_VERSION,
        ):
            from src.sensors import direction_target_gains

            actor = self._actor(role)
            opponent = self.runner if role == "chaser" else self.chaser
            target_gains = direction_target_gains(
                actor.x,
                actor.y,
                opponent.x,
                opponent.y,
                self.maze,
                role=role,
                align_entered_cell=(
                    sensor_version == ALIGNED_GAIN_SENSOR_VERSION
                ),
                align_departure=(
                    sensor_version in (
                        NONSTATIONARY_POLICY_SENSOR_VERSION,
                        CENTER_AWARE_EXIT_SENSOR_VERSION,
                        CELL_EXIT_LEGALITY_SENSOR_VERSION,
                    )
                    or (
                        role == "runner"
                        and sensor_version in (
                            CURRENT_SENSOR_VERSION,
                            PROJECTED_THREAT_SENSOR_VERSION,
                            THREAT_AWARE_SENSOR_VERSION,
                            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                            INTERCEPT_ESCAPE_SENSOR_VERSION,
                            NONBACKTRACKING_SENSOR_VERSION,
                            JUNCTION_ALIGNMENT_SENSOR_VERSION,
                        )
                    )
                ),
                entered_from_cell=(
                    self.entered_from_cells[role]
                    if sensor_version in (
                        CURRENT_SENSOR_VERSION,
                        PROJECTED_THREAT_SENSOR_VERSION,
                        THREAT_AWARE_SENSOR_VERSION,
                        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                        INTERCEPT_ESCAPE_SENSOR_VERSION,
                        NONBACKTRACKING_SENSOR_VERSION,
                        JUNCTION_ALIGNMENT_SENSOR_VERSION,
                        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
                        DUAL_ACTION_STATE_SENSOR_VERSION,
                        INNER_FRONTIER_SENSOR_VERSION,
                        TRAVERSAL_HISTORY_SENSOR_VERSION,
                        ACTION_HISTORY_SENSOR_VERSION,
                        BALANCED_BIPOLAR_SENSOR_VERSION,
                        NONSTATIONARY_POLICY_SENSOR_VERSION,
                        CENTER_AWARE_EXIT_SENSOR_VERSION,
                        CELL_EXIT_LEGALITY_SENSOR_VERSION,
                        BIPOLAR_LEGALITY_SENSOR_VERSION,
                        STABLE_TARGET_SENSOR_VERSION,
                        ENTRY_ALIGNED_SENSOR_VERSION,
                    )
                    else None
                ),
                committed_action=(
                    self.traversal_actions[role]
                    if sensor_version == CELL_TRAVERSAL_SENSOR_VERSION
                    else 0
                ),
                goal_cell=(
                    goal_cell
                    if (
                        sensor_version in (
                            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                            INTERCEPT_ESCAPE_SENSOR_VERSION,
                        )
                        or (
                            sensor_version in (
                                CURRENT_SENSOR_VERSION,
                                PROJECTED_THREAT_SENSOR_VERSION,
                                THREAT_AWARE_SENSOR_VERSION,
                            )
                            and role == "chaser"
                        )
                    )
                    else None
                ),
            )
            floored_target = target_gains
            if sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
                NONBACKTRACKING_SENSOR_VERSION,
            ):
                floored_target = self._floor_nonbacktracking_gains(
                    role, target_gains, legal,
                )
            projected_threat = None
            if role == "runner" and sensor_version in (
                    CURRENT_SENSOR_VERSION,
                    PROJECTED_THREAT_SENSOR_VERSION,
                    ):
                projected_threat = self._projected_runner_threat_gains(
                    legal,
                    floored_target,
                    promote_best_safe=(
                        sensor_version == PROJECTED_THREAT_SENSOR_VERSION
                    ),
                )
            target_gains = (
                projected_threat
                if projected_threat is not None
                else floored_target
            )
            features.extend(target_gains)
        if sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
        ):
            traversal_action = self.traversal_actions[role]
            features.extend(
                1.0 if traversal_action == action else 0.0
                for action in (1, 2, 3, 4)
            )
        if sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
        ):
            previous_action = self.last_actions[role]
            features.extend(
                1.0 if previous_action == action else 0.0
                for action in (1, 2, 3, 4)
            )
        elif sensor_version == ACTION_HISTORY_SENSOR_VERSION:
            previous_action = self.last_actions[role]
            features.extend(
                1.0 if previous_action == action else 0.0
                for action in (1, 2, 3, 4)
            )
        if sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
        ):
            features.append(min(
                self.chaser_parallel_streak
                / CHASER_PARALLEL_STREAK_FRAMES,
                1.0,
            ))
        return features

    def navigation_goal_cell(
            self,
            role: str,
            *,
            sensor_version: str | None = None,
            ) -> tuple[int, int]:
        from src.sensors import (
            ACTION_HISTORY_SENSOR_VERSION,
            BALANCED_BIPOLAR_SENSOR_VERSION,
            BIPOLAR_LEGALITY_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
            CENTER_AWARE_EXIT_SENSOR_VERSION,
            CELL_EXIT_LEGALITY_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            STABLE_TARGET_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
            role_goal_cell,
            runner_tactical_target,
        )

        sensor_version = sensor_version or self.sensor_versions.get(
            role, CURRENT_SENSOR_VERSION,
        )
        actor = self._actor(role)
        opponent = self.runner if role == "chaser" else self.chaser
        if role == "chaser" and sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
        ):
            chaser_cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
            runner_cell = self.maze.pixel_to_cell(
                int(opponent.x), int(opponent.y),
            )
            if self.chaser_pursuit_goal is not None:
                expired = (
                    self.frame - self.chaser_pursuit_goal_frame
                    >= CHASER_TARGET_COMMIT_FRAMES
                )
                reached = self.chaser_pursuit_goal == chaser_cell
                if not expired and not reached:
                    return self.chaser_pursuit_goal
                self.chaser_pursuit_goal = None
                self.chaser_parallel_streak = 0
                self.chaser_pursuit_cooldown_until = max(
                    self.chaser_pursuit_cooldown_until,
                    self.frame + CHASER_TARGET_COOLDOWN_FRAMES,
                )
            return runner_cell
        if role != "runner" or sensor_version not in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            DUAL_ACTION_STATE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            TRAVERSAL_HISTORY_SENSOR_VERSION,
            CELL_TRAVERSAL_SENSOR_VERSION,
            ACTION_HISTORY_SENSOR_VERSION,
            BALANCED_BIPOLAR_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            CENTER_AWARE_EXIT_SENSOR_VERSION,
            CELL_EXIT_LEGALITY_SENSOR_VERSION,
            BIPOLAR_LEGALITY_SENSOR_VERSION,
            STABLE_TARGET_SENSOR_VERSION,
        ):
            return role_goal_cell(
                actor.x,
                actor.y,
                opponent.x,
                opponent.y,
                self.maze,
                role=role,
                sensor_version=sensor_version,
            )

        runner_cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
        chaser_cell = self.maze.pixel_to_cell(
            int(opponent.x), int(opponent.y),
        )
        cache_key = (
            self.frame,
            actor.x,
            actor.y,
            opponent.x,
            opponent.y,
        )
        if self.runner_goal_cache_key == cache_key:
            cached = self.runner_goal_cache_value
            if cached is not None:
                return cached
        current = self.runner_tactical_goal
        center_x, center_y = cell_center(*runner_cell)
        centered = (
            abs(actor.x - center_x) < 1e-6
            and abs(actor.y - center_y) < 1e-6
        )
        reached_current = (
            current == runner_cell
            and (
                centered
                or self.last_center_cells["runner"] == runner_cell
            )
        )
        if current == runner_cell and not reached_current:
            self.runner_goal_cache_key = cache_key
            self.runner_goal_cache_value = current
            return current
        target = runner_tactical_target(
            runner_cell,
            chaser_cell,
            self.maze,
            radius=RUNNER_TACTICAL_RADIUS,
            current_target=current,
            switch_margin=RUNNER_TARGET_SWITCH_MARGIN,
            avoid_first_step=(
                self.previous_center_cells["runner"]
                if (
                    sensor_version in (
                        CURRENT_SENSOR_VERSION,
                        PROJECTED_THREAT_SENSOR_VERSION,
                        THREAT_AWARE_SENSOR_VERSION,
                        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                        INTERCEPT_ESCAPE_SENSOR_VERSION,
                        NONBACKTRACKING_SENSOR_VERSION,
                        JUNCTION_ALIGNMENT_SENSOR_VERSION,
                        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
                        INNER_FRONTIER_SENSOR_VERSION,
                    )
                    and current == runner_cell
                    and reached_current
                )
                else None
            ),
            boundary_safety_margin=(
                RUNNER_BOUNDARY_SAFETY_MARGIN
                if sensor_version in (
                    CURRENT_SENSOR_VERSION,
                    PROJECTED_THREAT_SENSOR_VERSION,
                    THREAT_AWARE_SENSOR_VERSION,
                    BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                    REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                    GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                    INTERCEPT_ESCAPE_SENSOR_VERSION,
                )
                else 0
            ),
        )
        self.runner_tactical_goal = target
        self.runner_goal_cache_key = cache_key
        self.runner_goal_cache_value = target
        return target

    def navigation_goal_distance_pixels(
            self,
            role: str,
            *,
            sensor_version: str | None = None,
            ) -> float:
        from src.sensors import CURRENT_SENSOR_VERSION, role_goal_distance_pixels

        sensor_version = sensor_version or self.sensor_versions.get(
            role, CURRENT_SENSOR_VERSION,
        )
        actor = self._actor(role)
        opponent = self.runner if role == "chaser" else self.chaser
        goal_cell = self.navigation_goal_cell(
            role, sensor_version=sensor_version,
        )
        return role_goal_distance_pixels(
            actor.x,
            actor.y,
            opponent.x,
            opponent.y,
            self.maze,
            role=role,
            sensor_version=sensor_version,
            goal_cell=goal_cell,
        )

    def _record_cell_entry(
            self,
            role: str,
            before: tuple[float, float],
            action: int,
            ) -> None:
        actor = self._actor(role)
        before_cell = self.maze.pixel_to_cell(int(before[0]), int(before[1]))
        after_cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
        moved = (actor.x, actor.y) != before
        if (
            self.traversal_actions[role] == 0
            and action != 0
            and moved
            and before == cell_center(*before_cell)
        ):
            self.traversal_actions[role] = action
        if after_cell != before_cell:
            self.entered_from_cells[role] = before_cell
        center_x, center_y = cell_center(*after_cell)
        at_center = (
            abs(actor.x - center_x) < 1e-6
            and abs(actor.y - center_y) < 1e-6
        )
        crossed_center = (
            action in (3, 4)
            and abs(before[1] - actor.y) < 1e-6
            and min(before[0], actor.x) < center_x < max(before[0], actor.x)
        ) or (
            action in (1, 2)
            and abs(before[0] - actor.x) < 1e-6
            and min(before[1], actor.y) < center_y < max(before[1], actor.y)
        )
        if at_center or crossed_center:
            if self.entered_from_cells[role] is not None:
                self.previous_center_cells[role] = self.entered_from_cells[role]
            self.entered_from_cells[role] = None
            self.last_center_cells[role] = after_cell
            self.traversal_actions[role] = 0

    def _movement_delta(self, role: str, action: int) -> tuple[float, float]:
        sensor_version = self.sensor_versions[role]
        dx, dy = action_delta(action, role, sensor_version)
        if role != "runner" or action == 0:
            return dx, dy
        from src.sensors import (
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        )

        opposite = {1: 2, 2: 1, 3: 4, 4: 3}
        if sensor_version not in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            INNER_FRONTIER_SENSOR_VERSION,
        ):
            return dx, dy
        actor = self._actor(role)
        cell = self.maze.pixel_to_cell(int(actor.x), int(actor.y))
        unit_x, unit_y = ACTIONS[action]
        terminal_wall = (
            sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
                NONBACKTRACKING_SENSOR_VERSION,
                JUNCTION_ALIGNMENT_SENSOR_VERSION,
                SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
            )
            and self.maze.is_wall(
                cell[0] + int(unit_x),
                cell[1] + int(unit_y),
            )
        )
        perpendicular = (
            ((0, -1), (0, 1))
            if unit_x
            else ((-1, 0), (1, 0))
        )
        junction = (
            sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
                NONBACKTRACKING_SENSOR_VERSION,
                JUNCTION_ALIGNMENT_SENSOR_VERSION,
            )
            and any(
                not self.maze.is_wall(cell[0] + px, cell[1] + py)
                for px, py in perpendicular
            )
        )
        if (
            opposite[action] != self.last_actions[role]
            and not terminal_wall
            and not junction
        ):
            return dx, dy
        center_x, center_y = cell_center(*cell)
        if dx and (actor.x - center_x) * dx < 0.0 and abs(dx) >= abs(
                actor.x - center_x):
            dx = center_x - actor.x
        if dy and (actor.y - center_y) * dy < 0.0 and abs(dy) >= abs(
                actor.y - center_y):
            dy = center_y - actor.y
        return dx, dy

    def legal_actions(
            self,
            role: str,
            *,
            sensor_version: str | None = None,
            ) -> set[int]:
        from src.sensors import (
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CENTER_AWARE_EXIT_SENSOR_VERSION,
            CELL_EXIT_LEGALITY_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
            JUNCTION_ALIGNMENT_SENSOR_VERSION,
            NONBACKTRACKING_SENSOR_VERSION,
            NONSTATIONARY_POLICY_SENSOR_VERSION,
            SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        )

        actor = self._actor(role)
        sensor_version = sensor_version or self.sensor_versions.get(
            role, CURRENT_SENSOR_VERSION,
        )
        cell_x, cell_y = self.maze.pixel_to_cell(
            int(actor.x), int(actor.y),
        )
        center_x, center_y = cell_center(cell_x, cell_y)
        legal = {0}
        for action in range(1, NUM_ACTIONS):
            if sensor_version == self.sensor_versions[role]:
                dx, dy = self._movement_delta(role, action)
            else:
                dx, dy = action_delta(action, role, sensor_version)
            unit_x, unit_y = ACTIONS[action]
            neighbor_open = not self.maze.is_wall(
                cell_x + int(unit_x),
                cell_y + int(unit_y),
            )
            moving_toward_center = (
                (actor.x - center_x) * unit_x
                + (actor.y - center_y) * unit_y
                < -1e-6
            )
            exit_is_legal = (
                sensor_version not in (
                    NONSTATIONARY_POLICY_SENSOR_VERSION,
                    CENTER_AWARE_EXIT_SENSOR_VERSION,
                    CELL_EXIT_LEGALITY_SENSOR_VERSION,
                )
                or neighbor_open
                or (
                    sensor_version in (
                        NONSTATIONARY_POLICY_SENSOR_VERSION,
                        CENTER_AWARE_EXIT_SENSOR_VERSION,
                    )
                    and moving_toward_center
                )
            )
            if actor.can_move(dx, dy, self.maze) and exit_is_legal:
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

    def _update_chaser_parallel_pursuit(
            self,
            chaser_action: int,
            runner_action: int,
            chaser_before: tuple[float, float],
            runner_before: tuple[float, float],
            chaser_guarded: bool,
            ) -> None:
        """Commit to a vertical gateway after a proven boundary mirror trap."""
        from src.sensors import (
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
            INTERCEPT_ESCAPE_SENSOR_VERSION,
        )

        sensor_version = self.sensor_versions["chaser"]
        if (
            sensor_version not in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
            )
            or (
                sensor_version in (
                    CURRENT_SENSOR_VERSION,
                    PROJECTED_THREAT_SENSOR_VERSION,
                    THREAT_AWARE_SENSOR_VERSION,
                    BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                    REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                    GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                )
                and not chaser_guarded
            )
        ):
            self.chaser_parallel_streak = 0
            return
        if self.chaser_pursuit_goal is not None:
            return
        if self.frame < self.chaser_pursuit_cooldown_until:
            self.chaser_parallel_streak = 0
            return
        chaser_cell = self.maze.pixel_to_cell(
            int(self.chaser.x), int(self.chaser.y),
        )
        runner_cell = self.maze.pixel_to_cell(
            int(self.runner.x), int(self.runner.y),
        )
        boundary_trap = (
            sensor_version not in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            )
            or min(
                runner_cell[0],
                runner_cell[1],
                self.maze.cols - 1 - runner_cell[0],
                self.maze.rows - 1 - runner_cell[1],
            ) <= CHASER_PARALLEL_BOUNDARY_CELLS
        )
        mirrored_horizontal = (
            boundary_trap
            and (
                sensor_version not in (
                    CURRENT_SENSOR_VERSION,
                    PROJECTED_THREAT_SENSOR_VERSION,
                    THREAT_AWARE_SENSOR_VERSION,
                    BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                )
                or abs(chaser_cell[0] - runner_cell[0])
                <= CHASER_PARALLEL_MAX_HORIZONTAL_CELLS
            )
            and chaser_action == runner_action
            and chaser_action in (3, 4)
            and self.chaser.x != chaser_before[0]
            and self.runner.x != runner_before[0]
            and abs(chaser_cell[1] - runner_cell[1])
            >= CHASER_PARALLEL_MIN_VERTICAL_CELLS
        )
        if mirrored_horizontal:
            self.chaser_parallel_streak += 1
        elif sensor_version in (
            CURRENT_SENSOR_VERSION,
            PROJECTED_THREAT_SENSOR_VERSION,
            THREAT_AWARE_SENSOR_VERSION,
            BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
        ):
            chaser_before_cell = self.maze.pixel_to_cell(
                int(chaser_before[0]), int(chaser_before[1]),
            )
            failed_vertical_probe = (
                chaser_action in (1, 2)
                and runner_action in (3, 4)
                and chaser_before_cell[1] == chaser_cell[1]
            )
            if not failed_vertical_probe:
                self.chaser_parallel_streak = 0
        elif (
            self.maze.pixel_to_cell(
                int(chaser_before[0]), int(chaser_before[1]),
            )[1]
            != chaser_cell[1]
        ):
            self.chaser_parallel_streak = 0
        else:
            self.chaser_parallel_streak = max(
                0, self.chaser_parallel_streak - 1,
            )
        trigger_frames = (
            CHASER_PARALLEL_STREAK_FRAMES
            if sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
            )
            else LEGACY_CHASER_PARALLEL_STREAK_FRAMES
        )
        if self.chaser_parallel_streak >= trigger_frames:
            if sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
            ):
                self.chaser_pursuit_goal = runner_cell
            else:
                from src.sensors import first_vertical_route_cell

                self.chaser_pursuit_goal = first_vertical_route_cell(
                    chaser_cell, runner_cell, self.maze,
                )
            self.chaser_pursuit_goal_frame = self.frame
            self.chaser_parallel_streak = 0

    def step(
            self,
            chaser_action: int,
            runner_action: int,
            *,
            chaser_attempted_wall: bool = False,
            runner_attempted_wall: bool = False,
            chaser_requested_action: int | None = None,
            runner_requested_action: int | None = None,
            chaser_guarded: bool = False,
            runner_guarded: bool = False,
            ) -> StepResult:
        if self.done:
            return StepResult(True, self.winner, self.frame)

        chaser_before = self.chaser.x, self.chaser.y
        runner_before = self.runner.x, self.runner.y
        if chaser_guarded:
            chaser_action = self.navigation_guards["chaser"].resolve(
                self,
                requested_action=(
                    chaser_action
                    if chaser_requested_action is None
                    else chaser_requested_action
                ),
                controller_action=chaser_action,
                attempted_wall=chaser_attempted_wall,
            )
        if runner_guarded:
            runner_action = self.navigation_guards["runner"].resolve(
                self,
                requested_action=(
                    runner_action
                    if runner_requested_action is None
                    else runner_requested_action
                ),
                controller_action=runner_action,
                attempted_wall=runner_attempted_wall,
            )
        self.chaser.move(*self._movement_delta("chaser", chaser_action), self.maze)
        self.runner.move(*self._movement_delta("runner", runner_action), self.maze)
        self._record_cell_entry("chaser", chaser_before, chaser_action)
        self._record_cell_entry("runner", runner_before, runner_action)
        self.frame += 1
        self._record_action(
            "chaser", chaser_action, chaser_before, chaser_attempted_wall,
        )
        self._record_action(
            "runner", runner_action, runner_before, runner_attempted_wall,
        )
        self.last_actions["chaser"] = chaser_action
        self.last_actions["runner"] = runner_action
        self._update_chaser_parallel_pursuit(
            chaser_action,
            runner_action,
            chaser_before,
            runner_before,
            chaser_guarded,
        )
        if chaser_guarded:
            self.navigation_guards["chaser"].observe(
                self, action=chaser_action, before=chaser_before,
            )
        if runner_guarded:
            self.navigation_guards["runner"].observe(
                self, action=runner_action, before=runner_before,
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

    def navigation_snapshot(self, role: str) -> dict[str, object]:
        self._actor(role)
        return self.navigation_guards[role].snapshot()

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
