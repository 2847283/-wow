"""Stateful, bounded recovery for neural navigation decisions."""
from __future__ import annotations

from dataclasses import dataclass

from config.game_config import (
    NAV_BLOCKED_STREAK_FRAMES,
    NAV_ILLEGAL_STREAK_FRAMES,
    NAV_NO_PROGRESS_FRAMES,
    NAV_PROGRESS_RESET_PIXELS,
    NAV_RECOVERY_COOLDOWN_FRAMES,
    NAV_RECOVERY_MAX_FRAMES,
)


NAVIGATION_GUARD_VERSION = "complete-cycle-telemetry-v9"
_OPPOSITE_ACTIONS = {(1, 2), (2, 1), (3, 4), (4, 3)}


@dataclass
class NavigationGuard:
    role: str
    consecutive_illegal_requests: int = 0
    max_illegal_request_streak: int = 0
    wall_streak_events: int = 0
    consecutive_actual_blocks: int = 0
    max_actual_blocked_streak: int = 0
    no_progress_frames: int = 0
    max_no_progress_frames: int = 0
    progress_cell: tuple[int, int] | None = None
    progress_goal: tuple[int, int] | None = None
    progress_reference: float | None = None
    transition_cells: list[tuple[int, int]] | None = None
    abab_events: int = 0
    oscillation_frames: int = 0
    oscillation_pair: frozenset[tuple[int, int]] | None = None
    position_samples: list[
        tuple[float, float, tuple[int, int]]
    ] | None = None
    subcell_oscillation_events: int = 0
    subcell_oscillation_frames: int = 0
    subcell_oscillation_pair: frozenset[tuple[float, float]] | None = None
    recovery_triggers: int = 0
    recovery_reason: str | None = None
    recovery_active: bool = False
    recovery_frames: int = 0
    current_recovery_frames: int = 0
    max_recovery_frames: int = 0
    cooldown_frames: int = 0
    recovery_start_cell: tuple[int, int] | None = None
    recovery_start_distance: float | None = None
    recovery_action_this_frame: bool = False
    cooling_down_this_frame: bool = False
    raw_action: int = 0
    controller_action: int = 0
    final_action: int = 0
    waypoint_action: int = 0
    raw_waypoint_reverse_frames: int = 0
    legal_actions: tuple[int, ...] = ()
    waypoint: tuple[float, float] = (0.0, 0.0)

    @staticmethod
    def _waypoint_action(env, role: str) -> int:
        dx, dy = env.sense(role)[:2]
        legal = env.legal_actions(role)
        preferences = []
        if abs(dx) >= abs(dy):
            if dx > 0.0:
                preferences.append(4)
            elif dx < 0.0:
                preferences.append(3)
            if dy > 0.0:
                preferences.append(2)
            elif dy < 0.0:
                preferences.append(1)
        else:
            if dy > 0.0:
                preferences.append(2)
            elif dy < 0.0:
                preferences.append(1)
            if dx > 0.0:
                preferences.append(4)
            elif dx < 0.0:
                preferences.append(3)
        return next((action for action in preferences if action in legal), 0)

    def resolve(
            self,
            env,
            *,
            requested_action: int,
            controller_action: int,
            attempted_wall: bool,
            ) -> int:
        cooling_down = False
        if not self.recovery_active and self.cooldown_frames > 0:
            self.cooldown_frames -= 1
            cooling_down = True
        self.cooling_down_this_frame = cooling_down
        self.raw_action = requested_action
        self.controller_action = controller_action
        self.legal_actions = tuple(sorted(env.legal_actions(self.role)))
        waypoint = env.sense(self.role)[:2]
        self.waypoint = float(waypoint[0]), float(waypoint[1])
        self.waypoint_action = self._waypoint_action(env, self.role)
        is_waypoint_reverse = (
            requested_action, self.waypoint_action
        ) in _OPPOSITE_ACTIONS
        if is_waypoint_reverse:
            self.raw_waypoint_reverse_frames += 1
        if self.progress_cell is None:
            actor = env._actor(self.role)
            self.progress_cell = env.maze.pixel_to_cell(int(actor.x), int(actor.y))
            self.progress_goal = self._goal_cell(env)
            self.progress_reference = self._route_distance(env)
            self.transition_cells = []
            self.position_samples = []
        if attempted_wall:
            self.consecutive_illegal_requests += 1
            self.max_illegal_request_streak = max(
                self.max_illegal_request_streak,
                self.consecutive_illegal_requests,
            )
            if self.consecutive_illegal_requests == NAV_ILLEGAL_STREAK_FRAMES:
                self.wall_streak_events += 1
        else:
            self.consecutive_illegal_requests = 0
        if (
            not cooling_down
            and self.consecutive_illegal_requests >= NAV_ILLEGAL_STREAK_FRAMES
        ):
            self._trigger(env, "illegal-request-streak")
        self.recovery_action_this_frame = self.recovery_active
        if self.recovery_active:
            self.final_action = self._waypoint_action(env, self.role)
        else:
            self.final_action = controller_action
        return self.final_action

    def observe(
            self,
            env,
            *,
            action: int,
            before: tuple[float, float],
            ) -> None:
        actor = env._actor(self.role)
        moved = (actor.x, actor.y) != before
        if action != 0 and not moved:
            self.consecutive_actual_blocks += 1
            self.max_actual_blocked_streak = max(
                self.max_actual_blocked_streak,
                self.consecutive_actual_blocks,
            )
            if self.consecutive_actual_blocks == NAV_BLOCKED_STREAK_FRAMES:
                self.wall_streak_events += 1
        else:
            self.consecutive_actual_blocks = 0
        if (
            self.consecutive_actual_blocks >= NAV_BLOCKED_STREAK_FRAMES
        ):
            self._trigger(env, "actual-blocked-streak")

        cell = env.maze.pixel_to_cell(int(actor.x), int(actor.y))
        goal = self._goal_cell(env)
        distance = self._route_distance(env)
        reference = self.progress_reference
        progressed = False
        if reference is not None:
            progressed = distance <= reference - NAV_PROGRESS_RESET_PIXELS
        previous_cell = self.progress_cell
        if goal != self.progress_goal:
            self.no_progress_frames = 0
            self.progress_cell = cell
            self.progress_goal = goal
            self.progress_reference = distance
        elif cell != self.progress_cell or progressed:
            self.no_progress_frames = 0
            self.progress_cell = cell
            self.progress_reference = distance
        else:
            self.no_progress_frames += 1
            self.max_no_progress_frames = max(
                self.max_no_progress_frames,
                self.no_progress_frames,
            )

        position = actor.x, actor.y
        if self.subcell_oscillation_pair is not None:
            if position in self.subcell_oscillation_pair:
                self.subcell_oscillation_frames += 1
            else:
                self.subcell_oscillation_pair = None
        if self.position_samples is None:
            self.position_samples = []
        self.position_samples.append((actor.x, actor.y, cell))
        self.position_samples = self.position_samples[-4:]
        if (
            len(self.position_samples) == 4
            and self.position_samples[0][:2] == self.position_samples[2][:2]
            and self.position_samples[1][:2] == self.position_samples[3][:2]
            and self.position_samples[0][:2] != self.position_samples[1][:2]
            and len({sample[2] for sample in self.position_samples}) == 1
            and self.subcell_oscillation_pair is None
        ):
            self.subcell_oscillation_events += 1
            self.subcell_oscillation_frames += 4
            self.subcell_oscillation_pair = frozenset(
                sample[:2] for sample in self.position_samples[:2]
            )

        if self.oscillation_pair is not None:
            if cell in self.oscillation_pair:
                self.oscillation_frames += 1
            else:
                self.oscillation_pair = None
        if cell != previous_cell:
            if self.transition_cells is None:
                self.transition_cells = [previous_cell] if previous_cell else []
            self.transition_cells.append(cell)
            self.transition_cells = self.transition_cells[-4:]
            if (
                len(self.transition_cells) == 4
                and self.transition_cells[0] == self.transition_cells[2]
                and self.transition_cells[1] == self.transition_cells[3]
                and self.transition_cells[0] != self.transition_cells[1]
                and self.oscillation_pair is None
            ):
                self.abab_events += 1
                self.oscillation_frames += 4
                self.oscillation_pair = frozenset(self.transition_cells[:2])
                self._trigger(env, "abab-oscillation")
        if (
            self.no_progress_frames >= NAV_NO_PROGRESS_FRAMES
        ):
            self._trigger(env, "no-route-progress")

        if self.recovery_action_this_frame:
            self.recovery_frames += 1
            self.current_recovery_frames += 1
            start_distance = self.recovery_start_distance
            progress = False
            if start_distance is not None:
                progress = distance <= (
                    start_distance - NAV_PROGRESS_RESET_PIXELS
                )
            if (
                cell != self.recovery_start_cell
                or progress
                or self.current_recovery_frames >= NAV_RECOVERY_MAX_FRAMES
            ):
                self._finish_recovery(cell, goal, distance)
        self.recovery_action_this_frame = False
        self.cooling_down_this_frame = False

    def _trigger(self, env, reason: str) -> None:
        if (
            self.recovery_active
            or self.cooldown_frames > 0
            or self.cooling_down_this_frame
        ):
            return
        actor = env._actor(self.role)
        self.recovery_active = True
        self.recovery_reason = reason
        self.recovery_triggers += 1
        self.current_recovery_frames = 0
        self.recovery_start_cell = env.maze.pixel_to_cell(
            int(actor.x), int(actor.y),
        )
        self.recovery_start_distance = self._route_distance(env)

    def _finish_recovery(
            self,
            cell: tuple[int, int],
            goal: tuple[int, int],
            distance: float,
            ) -> None:
        self.max_recovery_frames = max(
            self.max_recovery_frames,
            self.current_recovery_frames,
        )
        self.recovery_active = False
        self.cooldown_frames = NAV_RECOVERY_COOLDOWN_FRAMES
        self.current_recovery_frames = 0
        self.consecutive_illegal_requests = 0
        self.consecutive_actual_blocks = 0
        self.no_progress_frames = 0
        self.progress_cell = cell
        self.progress_goal = goal
        self.progress_reference = distance
        self.transition_cells = []
        self.oscillation_pair = None
        self.position_samples = []
        self.subcell_oscillation_pair = None

    def _route_distance(self, env) -> float:
        return env.navigation_goal_distance_pixels(self.role)

    def _goal_cell(self, env) -> tuple[int, int]:
        return env.navigation_goal_cell(self.role)

    def snapshot(self) -> dict[str, object]:
        return {
            "illegal_request_streak": self.consecutive_illegal_requests,
            "max_illegal_request_streak": self.max_illegal_request_streak,
            "wall_streak_events": self.wall_streak_events,
            "blocked_streak": self.consecutive_actual_blocks,
            "max_blocked_streak": self.max_actual_blocked_streak,
            "no_progress_frames": self.no_progress_frames,
            "max_no_progress_frames": self.max_no_progress_frames,
            "progress_goal": self.progress_goal,
            "abab_events": self.abab_events,
            "oscillation_frames": self.oscillation_frames,
            "subcell_oscillation_events": self.subcell_oscillation_events,
            "subcell_oscillation_frames": self.subcell_oscillation_frames,
            "recovery_triggers": self.recovery_triggers,
            "recovery_reason": self.recovery_reason,
            "recovery_active": self.recovery_active,
            "recovery_frames": self.recovery_frames,
            "current_recovery_frames": self.current_recovery_frames,
            "max_recovery_frames": self.max_recovery_frames,
            "cooldown_frames": self.cooldown_frames,
            "raw_action": self.raw_action,
            "controller_action": self.controller_action,
            "final_action": self.final_action,
            "waypoint_action": self.waypoint_action,
            "raw_waypoint_reverse_frames": self.raw_waypoint_reverse_frames,
            "legal_actions": self.legal_actions,
            "waypoint": self.waypoint,
        }
