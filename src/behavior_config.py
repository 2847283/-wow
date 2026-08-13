"""Canonical identity for every training behavior compatibility boundary."""
from __future__ import annotations

import hashlib
import json

from config.game_config import (
    CHASER_SEEDED_RANDOM_EVAL_MAZES,
    CHASER_CAPTURE_REWARD,
    CHASER_PROGRESS_REWARD,
    CHASER_SPEED,
    CHASER_STAGNATION_PENALTY,
    CHASER_PARALLEL_MIN_VERTICAL_CELLS,
    CHASER_PARALLEL_BOUNDARY_CELLS,
    CHASER_PARALLEL_MAX_HORIZONTAL_CELLS,
    CHASER_PARALLEL_STREAK_FRAMES,
    CHASER_TARGET_COMMIT_FRAMES,
    CHASER_TARGET_COOLDOWN_FRAMES,
    CHASER_WALL_PENALTY,
    HALL_OF_FAME_EVAL_MAZES,
    HALL_OF_FAME_SIZE,
    HALL_OF_FAME_STORAGE_POLICY,
    LEGACY_RUNNER_SPEED,
    NAV_BLOCKED_STREAK_FRAMES,
    NAV_ILLEGAL_STREAK_FRAMES,
    NAV_NO_PROGRESS_FRAMES,
    NAV_OSCILLATION_FRAME_PENALTY,
    NAV_OSCILLATION_PENALTY_CAP,
    NAV_PROGRESS_RESET_PIXELS,
    NAV_RECOVERY_COOLDOWN_FRAMES,
    NAV_RECOVERY_MAX_FRAMES,
    NAV_RECOVERY_PENALTY,
    NAV_RECOVERY_PENALTY_CAP,
    NAVIGATION_SEED_GENOMES,
    NUM_MAZES,
    RUNNER_ESCAPE_PROGRESS_REWARD,
    RUNNER_ADVERSARIAL_FRAME_LIMIT,
    RUNNER_HALL_OF_FAME_MATCH_POLICY,
    RUNNER_HALL_OF_FAME_MAZE_POLICY,
    RUNNER_ROUTE_GREEDY_EVAL_MAZES,
    RUNNER_ROUTE_GREEDY_FRAME_LIMIT,
    RUNNER_SPEED,
    RUNNER_STAGNATION_PENALTY,
    RUNNER_TACTICAL_RADIUS,
    RUNNER_BOUNDARY_SAFETY_MARGIN,
    RUNNER_PROJECTED_THREAT_ROUTE_THRESHOLD,
    RUNNER_TARGET_SWITCH_MARGIN,
    RUNNER_VISITED_CELL_CAP,
    RUNNER_VISITED_CELL_REWARD,
    RUNNER_WALL_PENALTY,
    SCRIPT_BASELINE_EVAL_MAZES,
    TRAINING_FRAME_LIMIT,
)
from src.maze import MAZE_VERSION
from src.checkpoint_io import (
    RUNNER_BALANCED_ROUTE_CHAMPION_POLICY,
    RUNNER_ROUTE_CHAMPION_POLICY,
    RUNNER_SELF_CHAMPION_POLICY,
    SELECTION_CANDIDATE_PROTOCOL_VERSION,
)
from src.navigation_guard import NAVIGATION_GUARD_VERSION
from src.navigation_seed import NAVIGATION_INITIALIZER_VERSION
from src.sensors import CURRENT_SENSOR_VERSION, input_size


def behavior_config_payload(
        *,
        state_version: int,
        manifest_version: int,
        ) -> dict:
    return {
        "versions": {
            "manifest": manifest_version,
            "maze": MAZE_VERSION,
            "navigation_guard": NAVIGATION_GUARD_VERSION,
            "sensor": CURRENT_SENSOR_VERSION,
            "state": state_version,
        },
        "speeds": {
            "chaser": CHASER_SPEED,
            "legacy_runner": LEGACY_RUNNER_SPEED,
            "runner": RUNNER_SPEED,
        },
        "initialization": {
            "navigation_seed_genomes": NAVIGATION_SEED_GENOMES,
            "version": NAVIGATION_INITIALIZER_VERSION,
        },
        "navigation": {
            "illegal_streak_frames": NAV_ILLEGAL_STREAK_FRAMES,
            "blocked_streak_frames": NAV_BLOCKED_STREAK_FRAMES,
            "no_progress_frames": NAV_NO_PROGRESS_FRAMES,
            "progress_reset_pixels": NAV_PROGRESS_RESET_PIXELS,
            "recovery_max_frames": NAV_RECOVERY_MAX_FRAMES,
            "recovery_cooldown_frames": NAV_RECOVERY_COOLDOWN_FRAMES,
            "runner_tactical_radius": RUNNER_TACTICAL_RADIUS,
            "runner_target_switch_margin": RUNNER_TARGET_SWITCH_MARGIN,
            "runner_boundary_safety_margin": RUNNER_BOUNDARY_SAFETY_MARGIN,
            "runner_projected_threat_route_threshold": (
                RUNNER_PROJECTED_THREAT_ROUTE_THRESHOLD
            ),
            "chaser_parallel_streak_frames": CHASER_PARALLEL_STREAK_FRAMES,
            "chaser_parallel_min_vertical_cells": (
                CHASER_PARALLEL_MIN_VERTICAL_CELLS
            ),
            "chaser_parallel_boundary_cells": (
                CHASER_PARALLEL_BOUNDARY_CELLS
            ),
            "chaser_parallel_max_horizontal_cells": (
                CHASER_PARALLEL_MAX_HORIZONTAL_CELLS
            ),
            "chaser_target_commit_frames": CHASER_TARGET_COMMIT_FRAMES,
            "chaser_target_cooldown_frames": CHASER_TARGET_COOLDOWN_FRAMES,
        },
        "rewards": {
            "chaser_capture": CHASER_CAPTURE_REWARD,
            "chaser_progress": CHASER_PROGRESS_REWARD,
            "chaser_wall_penalty": CHASER_WALL_PENALTY,
            "chaser_stagnation_penalty": CHASER_STAGNATION_PENALTY,
            "runner_visited_cell": RUNNER_VISITED_CELL_REWARD,
            "runner_visited_cell_cap": RUNNER_VISITED_CELL_CAP,
            "runner_escape_progress": RUNNER_ESCAPE_PROGRESS_REWARD,
            "runner_wall_penalty": RUNNER_WALL_PENALTY,
            "runner_stagnation_penalty": RUNNER_STAGNATION_PENALTY,
            "recovery_penalty": NAV_RECOVERY_PENALTY,
            "recovery_penalty_cap": NAV_RECOVERY_PENALTY_CAP,
            "oscillation_frame_penalty": NAV_OSCILLATION_FRAME_PENALTY,
            "oscillation_penalty_cap": NAV_OSCILLATION_PENALTY_CAP,
        },
        "training": {
            "frame_limit": TRAINING_FRAME_LIMIT,
            "runner_adversarial_frame_limit": RUNNER_ADVERSARIAL_FRAME_LIMIT,
            "num_mazes": NUM_MAZES,
            "hall_of_fame_eval_mazes": HALL_OF_FAME_EVAL_MAZES,
            "hall_of_fame_size": HALL_OF_FAME_SIZE,
            "hall_of_fame_storage_policy": HALL_OF_FAME_STORAGE_POLICY,
            "runner_hall_of_fame_match_policy": (
                RUNNER_HALL_OF_FAME_MATCH_POLICY
            ),
            "runner_hall_of_fame_maze_policy": (
                RUNNER_HALL_OF_FAME_MAZE_POLICY
            ),
            "script_baseline_eval_mazes": SCRIPT_BASELINE_EVAL_MAZES,
            "chaser_seeded_random_eval_mazes": (
                CHASER_SEEDED_RANDOM_EVAL_MAZES
            ),
            "runner_route_greedy_eval_mazes": (
                RUNNER_ROUTE_GREEDY_EVAL_MAZES
            ),
            "runner_route_greedy_frame_limit": (
                RUNNER_ROUTE_GREEDY_FRAME_LIMIT
            ),
            "network_inputs": input_size(),
        },
        "selection": {
            "candidate_protocol_version": (
                SELECTION_CANDIDATE_PROTOCOL_VERSION
            ),
            "runner_self_champion_policy": RUNNER_SELF_CHAMPION_POLICY,
            "runner_route_champion_policy": RUNNER_ROUTE_CHAMPION_POLICY,
            "runner_balanced_route_champion_policy": (
                RUNNER_BALANCED_ROUTE_CHAMPION_POLICY
            ),
        },
    }


def behavior_config_sha256(
        *,
        state_version: int,
        manifest_version: int,
        ) -> str:
    payload = behavior_config_payload(
        state_version=state_version,
        manifest_version=manifest_version,
    )
    serialized = json.dumps(
        payload,
        ensure_ascii=False,
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(serialized).hexdigest()
