"""Trace why neural policies trigger NavigationGuard on development maps."""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
from pathlib import Path
from weakref import WeakKeyDictionary

from config.game_config import CELL
from src.checkpoint_io import atomic_json_dump, load_generation, load_neat_config
from src.controller import ActionDecision, controller_from_genome
from src.evaluation_suites import make_development_suite, maze_fingerprint
from src.game_env import GameEnv
from src.performance_eval import GenomeBundle, bundle_from_run
from src.policies import SeededRandomPolicy, route_greedy_action
from src.sensors import CURRENT_SENSOR_VERSION, allows_stationary_action


def _decision(value: int | ActionDecision) -> ActionDecision:
    if isinstance(value, ActionDecision):
        return value
    action = int(value)
    return ActionDecision(action, action, False)


def _aligned_observation(
        env: GameEnv,
        role: str,
        sensor_version: str,
        ) -> list[float]:
    observation = env.sense(role, sensor_version=sensor_version)
    if len(observation) < 11:
        return observation
    actor = _actor(env, role)
    cell = env.maze.pixel_to_cell(int(actor.x), int(actor.y))
    center_x = cell[0] * CELL + CELL / 2
    center_y = cell[1] * CELL + CELL / 2
    offset_x = actor.x - center_x
    offset_y = actor.y - center_y
    if abs(offset_x) < 1e-6 and abs(offset_y) < 1e-6:
        return observation
    gains = [0.0, 0.0, 0.0, 0.0]
    if abs(offset_x) >= abs(offset_y):
        toward = 3 if offset_x > 0 else 4
        away = 4 if offset_x > 0 else 3
    else:
        toward = 1 if offset_y > 0 else 2
        away = 2 if offset_y > 0 else 1
    gains[toward - 1] = 1.0
    gains[away - 1] = -1.0
    return [*observation[:7], *gains]


class _CellCommitmentPolicy:
    """Development-only probe: keep one neural direction to the next centre."""

    def __init__(self, policy, role: str):
        self.policy = policy
        self.role = role
        self._actions = WeakKeyDictionary()

    def __call__(self, env: GameEnv) -> ActionDecision:
        decision = _decision(self.policy(env))
        actor = _actor(env, self.role)
        cell = env.maze.pixel_to_cell(int(actor.x), int(actor.y))
        center = cell[0] * CELL + CELL / 2, cell[1] * CELL + CELL / 2
        centered = (
            abs(actor.x - center[0]) < 1e-6
            and abs(actor.y - center[1]) < 1e-6
        )
        previous = self._actions.get(env)
        legal = env.legal_actions(self.role)
        if centered or previous is None or previous not in legal:
            committed = decision.action
        else:
            committed = previous
        self._actions[env] = committed
        return ActionDecision(
            action=committed,
            requested_action=decision.requested_action,
            attempted_wall=decision.attempted_wall,
        )


def _actor(env: GameEnv, role: str):
    return env.chaser if role == "chaser" else env.runner


def _goal(env: GameEnv, role: str, sensor_version: str) -> tuple[int, int]:
    return env.navigation_goal_cell(
        role,
        sensor_version=sensor_version,
    )


def _goal_distance(
        env: GameEnv,
        role: str,
        sensor_version: str,
        ) -> float:
    return env.navigation_goal_distance_pixels(
        role,
        sensor_version=sensor_version,
    )


def _empty_role_summary() -> dict:
    return {
        "guarded_games": 0,
        "recovery_games": 0,
        "abab_games": 0,
        "subcell_oscillation_games": 0,
        "wall_event_games": 0,
        "recovery_triggers": 0,
        "recovery_reasons": Counter(),
        "abab_events": 0,
        "subcell_oscillation_events": 0,
        "subcell_oscillation_frames": 0,
        "abab_with_guard_transition": 0,
        "abab_with_goal_change": 0,
        "goal_changes": 0,
        "cell_transitions": 0,
        "raw_reverse_frames": 0,
        "raw_waypoint_reverse_frames": 0,
        "waypoint_reverse_frames": 0,
        "raw_waypoint_disagreement_frames": 0,
        "waypoint_gain_disagreement_frames": 0,
        "raw_gain_disagreement_frames": 0,
        "observed_frames": 0,
        "max_illegal_request_streak": 0,
        "max_actual_blocked_streak": 0,
        "max_no_progress_frames": 0,
        "max_recovery_frames": 0,
        "examples": [],
    }


def _merge_role(target: dict, source: dict) -> None:
    for name in (
        "guarded_games",
        "recovery_games",
        "abab_games",
        "subcell_oscillation_games",
        "wall_event_games",
        "recovery_triggers",
        "abab_events",
        "subcell_oscillation_events",
        "subcell_oscillation_frames",
        "abab_with_guard_transition",
        "abab_with_goal_change",
        "goal_changes",
        "cell_transitions",
        "raw_reverse_frames",
        "raw_waypoint_reverse_frames",
        "waypoint_reverse_frames",
        "raw_waypoint_disagreement_frames",
        "waypoint_gain_disagreement_frames",
        "raw_gain_disagreement_frames",
        "observed_frames",
    ):
        target[name] += source[name]
    target["recovery_reasons"].update(source["recovery_reasons"])
    for name in (
        "max_illegal_request_streak",
        "max_actual_blocked_streak",
        "max_no_progress_frames",
        "max_recovery_frames",
    ):
        target[name] = max(target[name], source[name])
    target["examples"].extend(source["examples"][: 8 - len(target["examples"])])


def _trace_match(
        maze,
        chaser_policy,
        runner_policy,
        *,
        sensor_versions: dict[str, str],
        maze_index: int = 0,
        ) -> dict:
    env = GameEnv(maze)
    summaries = {role: _empty_role_summary() for role in ("chaser", "runner")}
    transitions = {role: [] for role in ("chaser", "runner")}
    frame_history = {role: [] for role in ("chaser", "runner")}
    previous_goal = {
        role: _goal(env, role, sensor_versions[role])
        for role in ("chaser", "runner")
    }
    previous_raw = {"chaser": None, "runner": None}
    previous_waypoint = {"chaser": None, "runner": None}
    while not env.done:
        values = {
            "chaser": chaser_policy(env),
            "runner": runner_policy(env),
        }
        decisions = {role: _decision(value) for role, value in values.items()}
        guarded = {
            role: isinstance(values[role], ActionDecision)
            for role in ("chaser", "runner")
        }
        before_cells = {
            role: env.maze.pixel_to_cell(
                int(_actor(env, role).x), int(_actor(env, role).y),
            )
            for role in ("chaser", "runner")
        }
        before_positions = {
            role: [_actor(env, role).x, _actor(env, role).y]
            for role in ("chaser", "runner")
        }
        before_route_distances = {
            role: _goal_distance(env, role, sensor_versions[role])
            for role in ("chaser", "runner")
        }
        before = {
            role: env.navigation_snapshot(role)
            for role in ("chaser", "runner")
        }
        goals = {
            role: _goal(env, role, sensor_versions[role])
            for role in ("chaser", "runner")
        }
        observations = {
            role: env.sense(role, sensor_version=sensor_versions[role])
            for role in ("chaser", "runner")
        }
        for role in ("chaser", "runner"):
            if goals[role] != previous_goal[role]:
                summaries[role]["goal_changes"] += 1
            previous_goal[role] = goals[role]
            raw = decisions[role].requested_action
            if previous_raw[role] is not None and (raw, previous_raw[role]) in {
                (1, 2), (2, 1), (3, 4), (4, 3),
            }:
                summaries[role]["raw_reverse_frames"] += 1
            previous_raw[role] = raw
            if guarded[role]:
                legal = env.legal_actions(role)
                dx, dy = observations[role][:2]
                preferences = []
                if abs(dx) >= abs(dy):
                    if dx > 0:
                        preferences.append(4)
                    elif dx < 0:
                        preferences.append(3)
                    if dy > 0:
                        preferences.append(2)
                    elif dy < 0:
                        preferences.append(1)
                else:
                    if dy > 0:
                        preferences.append(2)
                    elif dy < 0:
                        preferences.append(1)
                    if dx > 0:
                        preferences.append(4)
                    elif dx < 0:
                        preferences.append(3)
                waypoint_action = next(
                    (action for action in preferences if action in legal), 0,
                )
                summaries[role]["observed_frames"] += 1
                if (
                    previous_waypoint[role] is not None
                    and (waypoint_action, previous_waypoint[role]) in {
                        (1, 2), (2, 1), (3, 4), (4, 3),
                    }
                ):
                    summaries[role]["waypoint_reverse_frames"] += 1
                previous_waypoint[role] = waypoint_action
                if raw != waypoint_action:
                    summaries[role]["raw_waypoint_disagreement_frames"] += 1
                if len(observations[role]) >= 11:
                    gain_actions = {
                        action: observations[role][6 + action]
                        for action in range(1, 5)
                        if action in legal
                    }
                    gain_action = max(
                        gain_actions,
                        key=lambda action: (gain_actions[action], -action),
                        default=0,
                    )
                    if waypoint_action != gain_action:
                        summaries[role][
                            "waypoint_gain_disagreement_frames"
                        ] += 1
                    if raw != gain_action:
                        summaries[role]["raw_gain_disagreement_frames"] += 1

        env.step(
            decisions["chaser"].action,
            decisions["runner"].action,
            chaser_attempted_wall=decisions["chaser"].attempted_wall,
            runner_attempted_wall=decisions["runner"].attempted_wall,
            chaser_requested_action=decisions["chaser"].requested_action,
            runner_requested_action=decisions["runner"].requested_action,
            chaser_guarded=guarded["chaser"],
            runner_guarded=guarded["runner"],
        )
        for role in ("chaser", "runner"):
            if not guarded[role]:
                continue
            summaries[role]["guarded_games"] = 1
            after = env.navigation_snapshot(role)
            after_cell = env.maze.pixel_to_cell(
                int(_actor(env, role).x), int(_actor(env, role).y),
            )
            actor = _actor(env, role)
            frame_history[role].append({
                "frame": env.frame,
                "before_cell": list(before_cells[role]),
                "after_cell": list(after_cell),
                "before_position": before_positions[role],
                "after_position": [actor.x, actor.y],
                "goal": list(goals[role]),
                "raw_action": decisions[role].requested_action,
                "controller_action": decisions[role].action,
                "final_action": after["final_action"],
                "legal_actions": list(after["legal_actions"]),
                "waypoint": list(after["waypoint"]),
                "gains": observations[role][7:11],
            })
            frame_history[role] = frame_history[role][-8:]
            if after_cell != before_cells[role]:
                transitions[role].append({
                    "cell": after_cell,
                    "goal": goals[role],
                    "guard_override": (
                        after["final_action"] != after["controller_action"]
                    ),
                })
                transitions[role] = transitions[role][-4:]
                summaries[role]["cell_transitions"] += 1
            trigger_delta = int(after["recovery_triggers"]) - int(
                before[role]["recovery_triggers"]
            )
            if trigger_delta:
                reason = str(after["recovery_reason"])
                summaries[role]["recovery_triggers"] += trigger_delta
                summaries[role]["recovery_reasons"][reason] += trigger_delta
                if len(summaries[role]["examples"]) < 8:
                    summaries[role]["examples"].append({
                        "maze_index": maze_index,
                        "frame": env.frame,
                        "reason": reason,
                        "cell": after_cell,
                        "goal": goals[role],
                        "before_position": before_positions[role],
                        "after_position": [actor.x, actor.y],
                        "route_distance_before": (
                            before_route_distances[role]
                        ),
                        "route_distance_after": _goal_distance(
                            env, role, sensor_versions[role],
                        ),
                        "raw_action": after["raw_action"],
                        "controller_action": after["controller_action"],
                        "final_action": after["final_action"],
                        "legal_actions": list(after["legal_actions"]),
                        "waypoint": list(after["waypoint"]),
                        "history": list(frame_history[role]),
                    })
            abab_delta = int(after["abab_events"]) - int(
                before[role]["abab_events"]
            )
            if abab_delta:
                summaries[role]["abab_events"] += abab_delta
                recent = transitions[role][-4:]
                if any(item["guard_override"] for item in recent):
                    summaries[role]["abab_with_guard_transition"] += abab_delta
                if len({item["goal"] for item in recent}) > 1:
                    summaries[role]["abab_with_goal_change"] += abab_delta
            summaries[role]["subcell_oscillation_events"] += int(
                after["subcell_oscillation_events"]
            ) - int(before[role]["subcell_oscillation_events"])
            summaries[role]["subcell_oscillation_frames"] += int(
                after["subcell_oscillation_frames"]
            ) - int(before[role]["subcell_oscillation_frames"])
            summaries[role]["raw_waypoint_reverse_frames"] += int(
                after["raw_waypoint_reverse_frames"]
            ) - int(before[role]["raw_waypoint_reverse_frames"])
            summaries[role]["max_illegal_request_streak"] = max(
                summaries[role]["max_illegal_request_streak"],
                int(after["max_illegal_request_streak"]),
            )
            summaries[role]["max_actual_blocked_streak"] = max(
                summaries[role]["max_actual_blocked_streak"],
                int(after["max_blocked_streak"]),
            )
            summaries[role]["max_no_progress_frames"] = max(
                summaries[role]["max_no_progress_frames"],
                int(after["max_no_progress_frames"]),
            )
            summaries[role]["max_recovery_frames"] = max(
                summaries[role]["max_recovery_frames"],
                int(after["max_recovery_frames"]),
            )
    for role in ("chaser", "runner"):
        summaries[role]["recovery_games"] = int(
            summaries[role]["recovery_triggers"] > 0
        )
        summaries[role]["abab_games"] = int(summaries[role]["abab_events"] > 0)
        summaries[role]["subcell_oscillation_games"] = int(
            summaries[role]["subcell_oscillation_events"] > 0
        )
        summaries[role]["wall_event_games"] = int(
            env.navigation_snapshot(role)["wall_streak_events"] > 0
        )
    return {
        "winner": env.winner,
        "frames": env.frame,
        "roles": summaries,
    }


def _model_report(
        bundle: GenomeBundle,
        mazes: list,
        seed: int,
        *,
        cell_commitment: bool,
        aligned_gains: bool,
        ) -> dict:
    cfg = load_neat_config()
    controllers = {
        "chaser": controller_from_genome(bundle.chaser, cfg),
        "runner": controller_from_genome(bundle.runner, cfg),
    }

    def neural(role: str):
        policy = lambda env: controllers[role].decide(
            (
                _aligned_observation(env, role, bundle.sensor_version)
                if aligned_gains
                else env.sense(role, sensor_version=bundle.sensor_version)
            ),
            env.legal_actions(role),
            allow_stationary=allows_stationary_action(bundle.sensor_version),
        )
        return (
            _CellCommitmentPolicy(policy, role)
            if cell_commitment
            else policy
        )

    random_runner = SeededRandomPolicy(seed + 1)
    matchups = {
        "ai_self_play": (neural("chaser"), neural("runner")),
        "chaser_vs_random": (
            neural("chaser"), lambda env: random_runner(env, "runner"),
        ),
        "route_greedy_vs_runner": (
            lambda env: route_greedy_action(env, "chaser"), neural("runner"),
        ),
    }
    output = {}
    sensor_versions = {
        "chaser": bundle.sensor_version,
        "runner": bundle.sensor_version,
    }
    for name, (chaser_policy, runner_policy) in matchups.items():
        aggregate = {
            "games": 0,
            "chaser_wins": 0,
            "runner_wins": 0,
            "roles": {
                role: _empty_role_summary()
                for role in ("chaser", "runner")
            },
        }
        for maze_index, maze in enumerate(mazes):
            result = _trace_match(
                maze,
                chaser_policy,
                runner_policy,
                sensor_versions=sensor_versions,
                maze_index=maze_index,
            )
            aggregate["games"] += 1
            aggregate["chaser_wins"] += int(result["winner"] == "chaser")
            aggregate["runner_wins"] += int(result["winner"] == "runner")
            for role in ("chaser", "runner"):
                _merge_role(aggregate["roles"][role], result["roles"][role])
        for role in ("chaser", "runner"):
            aggregate["roles"][role]["recovery_reasons"] = dict(
                aggregate["roles"][role]["recovery_reasons"]
            )
        output[name] = aggregate
    return output


def _generation_bundle(run_root: Path, generation: int) -> GenomeBundle:
    values, manifest = load_generation(run_root, generation)
    return GenomeBundle(
        chaser=values["chaser_champion"],
        runner=values["runner_champion"],
        label=f"{run_root.name}-gen{generation}",
        sensor_version=manifest["sensor_version"],
        legal_mask=True,
        generation=generation,
    )


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--candidate-run", type=Path, required=True)
    parser.add_argument("--generation", type=int, required=True)
    parser.add_argument("--baseline-run", type=Path, required=True)
    parser.add_argument("--seed", type=int, default=2026072001)
    parser.add_argument("--maze-count", type=int, default=24)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--cell-commitment", action="store_true")
    parser.add_argument("--aligned-gains", action="store_true")
    parser.add_argument("--force-current-sensor", action="store_true")
    args = parser.parse_args()
    mazes = make_development_suite(args.maze_count, seed=args.seed)
    bundles = {
        "baseline": bundle_from_run(args.baseline_run),
        "candidate": _generation_bundle(args.candidate_run, args.generation),
    }
    if args.force_current_sensor:
        bundles["candidate"] = replace(
            bundles["candidate"],
            sensor_version=CURRENT_SENSOR_VERSION,
        )
    report = {
        "schema_version": 1,
        "seed": args.seed,
        "maze_count": len(mazes),
        "cell_commitment": args.cell_commitment,
        "aligned_gains": args.aligned_gains,
        "force_current_sensor": args.force_current_sensor,
        "maze_fingerprints": [maze_fingerprint(maze) for maze in mazes],
        "models": {
            name: {
                "label": bundle.label,
                "sensor_version": bundle.sensor_version,
                "generation": bundle.generation,
                "matchups": _model_report(
                    bundle,
                    mazes,
                    args.seed,
                    cell_commitment=args.cell_commitment,
                    aligned_gains=args.aligned_gains,
                ),
            }
            for name, bundle in bundles.items()
        },
    }
    atomic_json_dump(report, args.output)
    print(args.output.resolve())


if __name__ == "__main__":
    main()
