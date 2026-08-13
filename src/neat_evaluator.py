"""Behavior-aware coevolution against current, historical, and scripted rivals."""
from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Callable

from config.game_config import (
    CHASER_SEEDED_RANDOM_EVAL_MAZES,
    CHASER_CAPTURE_REWARD,
    CHASER_PROGRESS_REWARD,
    CHASER_STAGNATION_PENALTY,
    CHASER_WALL_PENALTY,
    EVAL_OPPONENTS_PER_INDIVIDUAL,
    HALL_OF_FAME_EVAL_MAZES,
    RUNNER_ESCAPE_PROGRESS_REWARD,
    RUNNER_ADVERSARIAL_FRAME_LIMIT,
    RUNNER_HALL_OF_FAME_MATCH_POLICY,
    RUNNER_HALL_OF_FAME_MAZE_POLICY,
    RUNNER_STAGNATION_PENALTY,
    RUNNER_ROUTE_GREEDY_EVAL_MAZES,
    RUNNER_ROUTE_GREEDY_FRAME_LIMIT,
    RUNNER_VISITED_CELL_CAP,
    RUNNER_VISITED_CELL_REWARD,
    RUNNER_WALL_PENALTY,
    SCRIPT_BASELINE_EVAL_MAZES,
    TRAINING_FRAME_LIMIT,
    NAV_OSCILLATION_FRAME_PENALTY,
    NAV_OSCILLATION_PENALTY_CAP,
    NAV_RECOVERY_PENALTY,
    NAV_RECOVERY_PENALTY_CAP,
)
from src.controller import ActionDecision, Controller
from src.game_env import GameEnv
from src.neat_network import AllocationLightFeedForwardNetwork
from src.policies import SeededRandomPolicy, route_greedy_action, stationary_action
from src.sensors import CURRENT_SENSOR_VERSION, allows_stationary_action


Actor = Callable[[GameEnv, str], int | ActionDecision]


@dataclass(frozen=True)
class EpisodeOutcome:
    winner: str
    frame: int
    start_distance: float
    closest_distance: float
    chaser_stats: dict
    runner_stats: dict


@dataclass(frozen=True)
class RunnerRouteGreedyMetrics:
    games: int
    survivals: int
    normalized_score: float

    @property
    def survival_rate(self) -> float:
        return self.survivals / self.games if self.games else 0.0


@dataclass(frozen=True)
class RunnerAdversarialMetrics:
    current_games: int
    current_expected_games: int
    current_survivals: int
    current_normalized_score: float
    hall_of_fame_games: int
    hall_of_fame_expected_games: int
    hall_of_fame_survivals: int
    hall_of_fame_normalized_score: float

    @property
    def games(self) -> int:
        return self.current_games + self.hall_of_fame_games

    @property
    def expected_games(self) -> int:
        return self.current_expected_games + self.hall_of_fame_expected_games

    @property
    def survivals(self) -> int:
        return self.current_survivals + self.hall_of_fame_survivals

    @property
    def survival_rate(self) -> float:
        return self.survivals / self.games if self.games else 0.0

    @property
    def hall_of_fame_survival_rate(self) -> float:
        if self.hall_of_fame_games:
            return self.hall_of_fame_survivals / self.hall_of_fame_games
        return (
            self.current_survivals / self.current_games
            if self.current_games else 0.0
        )

    @property
    def normalized_score(self) -> float:
        if not self.games:
            return 0.0
        return (
            self.current_normalized_score * self.current_games
            + self.hall_of_fame_normalized_score * self.hall_of_fame_games
        ) / self.games


def navigation_stats_are_clean(stats: dict) -> bool:
    """Match the event families used by the held-out navigation hard gates."""
    return (
        int(stats.get("wall_streak_events", 0)) == 0
        and int(stats.get("abab_events", 0)) == 0
        and int(stats.get("recovery_triggers", 0)) == 0
        and int(stats.get("max_blocked_streak", 0)) < 30
    )


class SelfPlayEvaluator:
    def __init__(
            self,
            mazes,
            cfg,
            rng=None,
            strict: bool = False,
            hall_of_fame: dict | None = None,
            script_baselines: bool = True,
            generation: int = 0,
            ):
        self.mazes = mazes
        self.cfg = cfg
        self.rng = rng or random.Random()
        self.strict = strict
        self.hall_of_fame = hall_of_fame or {"chaser": [], "runner": []}
        self.script_baselines = script_baselines
        self.generation = generation
        self._net_cache: dict[int, object] = {}
        self.last_evaluation_counts = {
            "current": 0,
            "hall_of_fame": 0,
            "script": 0,
            "route_greedy_chaser": 0,
            "seeded_random": 0,
            "stationary_runner": 0,
        }
        self.last_evaluation_frame_limits = {
            source: set() for source in self.last_evaluation_counts
        }
        self.last_navigation_eligible = {
            "chaser": set(),
            "runner": set(),
        }
        self.last_runner_route_greedy_metrics: dict[
            int, RunnerRouteGreedyMetrics
        ] = {}
        self.last_runner_route_greedy_expected_games = 0
        self.last_runner_adversarial_metrics: dict[
            int, RunnerAdversarialMetrics
        ] = {}
        self.last_runner_hof_mazes = []
        self.last_runner_scored_maze_kinds: dict[int, list[str]] = {}

    def _evaluation_error(self, message: str, error: Exception) -> None:
        if self.strict:
            raise RuntimeError(message) from error
        print(f"[warn] {message}: {error}")

    def _net_for(self, genome):
        key = id(genome)
        if key not in self._net_cache:
            self._net_cache[key] = AllocationLightFeedForwardNetwork.create(
                genome, self.cfg,
            )
        return self._net_cache[key]

    def _actor_for(self, genome) -> Actor:
        controller = Controller(self._net_for(genome))

        def actor(env: GameEnv, role: str) -> ActionDecision:
            return controller.decide(
                env.sense(role),
                env.legal_actions(role),
                allow_stationary=allows_stationary_action(
                    CURRENT_SENSOR_VERSION,
                ),
            )

        return actor

    @staticmethod
    def _score_chaser(winner: str, frame: int) -> float:
        if winner == "chaser":
            return CHASER_CAPTURE_REWARD - frame
        return 0.0

    @staticmethod
    def _score_chaser_progress(
            start_distance: float,
            closest_distance: float,
            ) -> float:
        if start_distance <= 0.0:
            return 0.0
        progress = max(
            0.0,
            min(start_distance - closest_distance, start_distance),
        )
        return CHASER_PROGRESS_REWARD * progress / start_distance

    @staticmethod
    def _score_runner(winner: str, frame: int) -> float:
        if winner == "runner":
            return frame * 2.0
        return float(frame)

    @staticmethod
    def _score_runner_behavior(stats: dict) -> float:
        visited = min(
            max(1, int(stats["visited_cells"])),
            RUNNER_VISITED_CELL_CAP,
        )
        start_distance = max(1.0, float(stats["start_route_distance"]))
        escape_fraction = min(
            max(0.0, float(stats["route_progress"])) / start_distance,
            1.0,
        )
        return (
            (visited - 1) * RUNNER_VISITED_CELL_REWARD
            + escape_fraction * RUNNER_ESCAPE_PROGRESS_REWARD
            - float(stats["wall_attempts"]) * RUNNER_WALL_PENALTY
            - float(stats["stagnant_frames"]) * RUNNER_STAGNATION_PENALTY
            - SelfPlayEvaluator._navigation_penalty(stats)
        )

    @staticmethod
    def _navigation_penalty(stats: dict) -> float:
        oscillation_frames = (
            float(stats.get("oscillation_frames", 0))
            + float(stats.get("subcell_oscillation_frames", 0))
        )
        return (
            min(
                NAV_RECOVERY_PENALTY_CAP,
                float(stats.get("recovery_triggers", 0))
                * NAV_RECOVERY_PENALTY,
            )
            + min(
                NAV_OSCILLATION_PENALTY_CAP,
                oscillation_frames * NAV_OSCILLATION_FRAME_PENALTY,
            )
        )

    @classmethod
    def _chaser_episode_score(cls, outcome: EpisodeOutcome) -> float:
        return max(
            0.0,
            cls._score_chaser(outcome.winner, outcome.frame)
            + cls._score_chaser_progress(
                outcome.start_distance,
                outcome.closest_distance,
            )
            - outcome.chaser_stats["wall_attempts"] * CHASER_WALL_PENALTY
            - outcome.chaser_stats["stagnant_frames"]
            * CHASER_STAGNATION_PENALTY
            - cls._navigation_penalty(outcome.chaser_stats)
        )

    @classmethod
    def _runner_episode_score(cls, outcome: EpisodeOutcome) -> float:
        return max(
            0.0,
            cls._score_runner(outcome.winner, outcome.frame)
            + cls._score_runner_behavior(outcome.runner_stats),
        )

    @staticmethod
    def _decision(value: int | ActionDecision) -> ActionDecision:
        if isinstance(value, ActionDecision):
            return value
        return ActionDecision(
            action=int(value),
            requested_action=int(value),
            attempted_wall=False,
        )

    def _run_actors(
            self,
            chaser_actor: Actor,
            runner_actor: Actor,
            maze,
            *,
            frame_limit: int = TRAINING_FRAME_LIMIT,
            ) -> EpisodeOutcome:
        env = GameEnv(maze)
        while not env.done:
            chaser_value = chaser_actor(env, "chaser")
            runner_value = runner_actor(env, "runner")
            chaser_guarded = isinstance(chaser_value, ActionDecision)
            runner_guarded = isinstance(runner_value, ActionDecision)
            chaser = self._decision(chaser_value)
            runner = self._decision(runner_value)
            result = env.step(
                chaser.action,
                runner.action,
                chaser_attempted_wall=chaser.attempted_wall,
                runner_attempted_wall=runner.attempted_wall,
                chaser_requested_action=chaser.requested_action,
                runner_requested_action=runner.requested_action,
                chaser_guarded=chaser_guarded,
                runner_guarded=runner_guarded,
            )
            if not env.done and env.frame >= frame_limit:
                # A training-budget cutoff is not an escape.  Treating it as
                # a runner win taught genomes to loiter far from the chaser
                # until the short evaluator budget expired, even though the
                # real 900-frame match was still undecided.
                result = type(result)(True, None, env.frame)
                break
        chaser_stats = env.telemetry_snapshot("chaser")
        runner_stats = env.telemetry_snapshot("runner")
        chaser_stats.update(env.navigation_snapshot("chaser"))
        runner_stats.update(env.navigation_snapshot("runner"))
        return EpisodeOutcome(
            winner=result.winner or "truncated",
            frame=result.frame,
            start_distance=float(chaser_stats["start_route_distance"]),
            closest_distance=float(chaser_stats["closest_route_distance"]),
            chaser_stats=chaser_stats,
            runner_stats=runner_stats,
        )

    def _run_episode(
            self,
            chaser_ctrl: Controller,
            runner_ctrl: Controller,
            maze,
            ) -> EpisodeOutcome:
        return self._run_actors(
            lambda env, role: chaser_ctrl.decide(
                env.sense(role),
                env.legal_actions(role),
                allow_stationary=allows_stationary_action(
                    CURRENT_SENSOR_VERSION,
                ),
            ),
            lambda env, role: runner_ctrl.decide(
                env.sense(role),
                env.legal_actions(role),
                allow_stationary=allows_stationary_action(
                    CURRENT_SENSOR_VERSION,
                ),
            ),
            maze,
        )

    def _balanced_pairs(self, chaser_genomes, runner_genomes):
        if not chaser_genomes or not runner_genomes:
            return []
        chasers = self.rng.sample(chaser_genomes, len(chaser_genomes))
        runners = self.rng.sample(runner_genomes, len(runner_genomes))
        k = min(EVAL_OPPONENTS_PER_INDIVIDUAL, len(runners))
        return [
            (chaser, runners[(index + offset) % len(runners)])
            for offset in range(k)
            for index, chaser in enumerate(chasers)
        ]

    def _historical(self, role: str) -> list:
        return [entry[1] for entry in self.hall_of_fame.get(role, [])]

    def _rotating_maze(self, offset: int):
        if not self.mazes:
            raise ValueError("cannot rotate an empty training suite")
        return self.mazes[(self.generation + offset) % len(self.mazes)]

    def evaluate_generation(self, chaser_genomes, runner_genomes) -> None:
        self._net_cache.clear()
        self.last_evaluation_counts = {
            "current": 0,
            "hall_of_fame": 0,
            "script": 0,
            "route_greedy_chaser": 0,
            "seeded_random": 0,
            "stationary_runner": 0,
        }
        self.last_evaluation_frame_limits = {
            source: set() for source in self.last_evaluation_counts
        }
        chaser_totals = {id(genome): 0.0 for genome in chaser_genomes}
        runner_totals = {id(genome): 0.0 for genome in runner_genomes}
        chaser_games = {id(genome): 0 for genome in chaser_genomes}
        runner_games = {id(genome): 0 for genome in runner_genomes}
        navigation_dirty = {"chaser": set(), "runner": set()}
        runner_route_totals = {id(genome): 0.0 for genome in runner_genomes}
        runner_route_games = {id(genome): 0 for genome in runner_genomes}
        runner_route_survivals = {
            id(genome): 0 for genome in runner_genomes
        }
        self.last_runner_scored_maze_kinds = {
            id(genome): [] for genome in runner_genomes
        }
        runner_adversarial_games = {
            source: {id(genome): 0 for genome in runner_genomes}
            for source in ("current", "hall_of_fame")
        }
        runner_adversarial_expected_games = {
            source: {id(genome): 0 for genome in runner_genomes}
            for source in ("current", "hall_of_fame")
        }
        runner_adversarial_survivals = {
            source: {id(genome): 0 for genome in runner_genomes}
            for source in ("current", "hall_of_fame")
        }
        runner_adversarial_score_totals = {
            source: {id(genome): 0.0 for genome in runner_genomes}
            for source in ("current", "hall_of_fame")
        }
        runner_behavior_score_maximum = (
            (RUNNER_VISITED_CELL_CAP - 1) * RUNNER_VISITED_CELL_REWARD
            + RUNNER_ESCAPE_PROGRESS_REWARD
        )
        route_score_maximum = (
            2.0 * RUNNER_ROUTE_GREEDY_FRAME_LIMIT
            + runner_behavior_score_maximum
        )
        adversarial_score_maximum = (
            2.0 * RUNNER_ADVERSARIAL_FRAME_LIMIT
            + runner_behavior_score_maximum
        )
        self.last_runner_route_greedy_metrics = {}
        self.last_runner_route_greedy_expected_games = 0
        for genome in chaser_genomes + runner_genomes:
            genome.fitness = 0.0

        def play(
                chaser_genome,
                runner_genome,
                mazes,
                source: str,
                *,
                score_chaser: bool,
                score_runner: bool,
                chaser_actor: Actor | None = None,
                runner_actor: Actor | None = None,
                frame_limit: int = TRAINING_FRAME_LIMIT,
                ) -> None:
            if score_runner and source in runner_adversarial_expected_games:
                runner_adversarial_expected_games[source][
                    id(runner_genome)
                ] += len(mazes)
            try:
                actual_chaser_actor = chaser_actor or self._actor_for(chaser_genome)
                actual_runner_actor = runner_actor or self._actor_for(runner_genome)
                for maze in mazes:
                    self.last_evaluation_frame_limits[source].add(frame_limit)
                    outcome = self._run_actors(
                        actual_chaser_actor,
                        actual_runner_actor,
                        maze,
                        frame_limit=frame_limit,
                    )
                    self.last_evaluation_counts[source] += 1
                    if score_chaser:
                        chaser_totals[id(chaser_genome)] += self._chaser_episode_score(
                            outcome,
                        )
                        chaser_games[id(chaser_genome)] += 1
                        if not navigation_stats_are_clean(outcome.chaser_stats):
                            navigation_dirty["chaser"].add(id(chaser_genome))
                    if score_runner:
                        runner_id = id(runner_genome)
                        runner_score = self._runner_episode_score(outcome)
                        runner_totals[runner_id] += runner_score
                        runner_games[runner_id] += 1
                        self.last_runner_scored_maze_kinds[runner_id].append(
                            maze.kind,
                        )
                        if source in runner_adversarial_games:
                            runner_adversarial_games[source][runner_id] += 1
                            runner_adversarial_survivals[source][
                                runner_id
                            ] += int(outcome.winner == "runner")
                            runner_adversarial_score_totals[source][
                                runner_id
                            ] += max(
                                0.0,
                                min(
                                    runner_score
                                    / adversarial_score_maximum,
                                    1.0,
                                ),
                            )
                        if source == "route_greedy_chaser":
                            runner_route_games[runner_id] += 1
                            runner_route_survivals[runner_id] += int(
                                outcome.winner == "runner"
                            )
                            runner_route_totals[runner_id] += max(
                                0.0,
                                min(runner_score / route_score_maximum, 1.0),
                            )
                        if not navigation_stats_are_clean(outcome.runner_stats):
                            navigation_dirty["runner"].add(runner_id)
            except Exception as error:  # noqa: BLE001
                self._evaluation_error(
                    f"{source} pair evaluation failed", error,
                )

        for chaser, runner in self._balanced_pairs(chaser_genomes, runner_genomes):
            play(
                chaser,
                runner,
                self.mazes,
                "current",
                score_chaser=True,
                score_runner=False,
            )
            play(
                chaser,
                runner,
                self.mazes,
                "current",
                score_chaser=False,
                score_runner=True,
                frame_limit=RUNNER_ADVERSARIAL_FRAME_LIMIT,
            )

        historical_runners = self._historical("runner")
        historical_chasers = self._historical("chaser")
        historical_mazes = self.mazes[:HALL_OF_FAME_EVAL_MAZES]
        if RUNNER_HALL_OF_FAME_MAZE_POLICY != (
                "rotating-complementary-training-topologies-v1"
                ):
            raise RuntimeError(
                "unsupported runner Hall of Fame maze policy: "
                f"{RUNNER_HALL_OF_FAME_MAZE_POLICY}"
            )
        runner_historical_count = min(
            HALL_OF_FAME_EVAL_MAZES,
            len(self.mazes),
        )
        self.last_runner_hof_mazes = [
            self._rotating_maze(SCRIPT_BASELINE_EVAL_MAZES + offset)
            for offset in range(runner_historical_count)
        ]
        if self.mazes and historical_runners:
            for index, chaser in enumerate(chaser_genomes):
                play(
                    chaser,
                    historical_runners[index % len(historical_runners)],
                    historical_mazes,
                    "hall_of_fame",
                    score_chaser=True,
                    score_runner=False,
                )
        if self.mazes and historical_chasers:
            if RUNNER_HALL_OF_FAME_MATCH_POLICY != (
                    "single-historical-chaser-two-mazes-v1"
                    ):
                raise RuntimeError(
                    "unsupported runner Hall of Fame match policy: "
                    f"{RUNNER_HALL_OF_FAME_MATCH_POLICY}"
                )
            for index, runner in enumerate(runner_genomes):
                play(
                    historical_chasers[index % len(historical_chasers)],
                    runner,
                    self.last_runner_hof_mazes,
                    "hall_of_fame",
                    score_chaser=False,
                    score_runner=True,
                    frame_limit=RUNNER_ADVERSARIAL_FRAME_LIMIT,
                )

        if self.script_baselines and self.mazes:
            stationary_maze = [
                self._rotating_maze(offset)
                for offset in range(SCRIPT_BASELINE_EVAL_MAZES)
            ]
            route_count = min(
                RUNNER_ROUTE_GREEDY_EVAL_MAZES,
                len(self.mazes),
            )
            route_mazes = [
                self._rotating_maze(
                    SCRIPT_BASELINE_EVAL_MAZES + offset,
                )
                for offset in range(route_count)
            ]
            random_count = min(
                CHASER_SEEDED_RANDOM_EVAL_MAZES,
                len(self.mazes),
            )
            random_mazes = [
                self._rotating_maze(
                    SCRIPT_BASELINE_EVAL_MAZES + route_count + offset,
                )
                for offset in range(random_count)
            ]
            for chaser in chaser_genomes:
                play(
                    chaser,
                    None,
                    stationary_maze,
                    "script",
                    score_chaser=True,
                    score_runner=False,
                    runner_actor=stationary_action,
                )
            for runner in runner_genomes:
                play(
                    None,
                    runner,
                    stationary_maze,
                    "stationary_runner",
                    score_chaser=False,
                    score_runner=True,
                    chaser_actor=stationary_action,
                )
                play(
                    None,
                    runner,
                    route_mazes,
                    "route_greedy_chaser",
                    score_chaser=False,
                    score_runner=True,
                    chaser_actor=route_greedy_action,
                    frame_limit=RUNNER_ROUTE_GREEDY_FRAME_LIMIT,
                )
            for index, chaser in enumerate(chaser_genomes):
                random_policy = SeededRandomPolicy(
                    (self.generation + 1) * 1_000_003 + index,
                )
                play(
                    chaser,
                    None,
                    random_mazes,
                    "seeded_random",
                    score_chaser=True,
                    score_runner=False,
                    runner_actor=random_policy,
                )

        for genome in chaser_genomes:
            count = chaser_games[id(genome)]
            genome.fitness = chaser_totals[id(genome)] / count if count else 0.0
        for genome in runner_genomes:
            count = runner_games[id(genome)]
            genome.fitness = runner_totals[id(genome)] / count if count else 0.0
        self.last_runner_route_greedy_expected_games = (
            min(RUNNER_ROUTE_GREEDY_EVAL_MAZES, len(self.mazes))
            if self.script_baselines and self.mazes
            else 0
        )
        self.last_runner_route_greedy_metrics = {
            runner_id: RunnerRouteGreedyMetrics(
                games=runner_route_games[runner_id],
                survivals=runner_route_survivals[runner_id],
                normalized_score=(
                    runner_route_totals[runner_id]
                    / runner_route_games[runner_id]
                    if runner_route_games[runner_id]
                    else 0.0
                ),
            )
            for runner_id in runner_route_games
        }
        self.last_runner_adversarial_metrics = {
            runner_id: RunnerAdversarialMetrics(
                current_games=runner_adversarial_games["current"][runner_id],
                current_expected_games=(
                    runner_adversarial_expected_games["current"][runner_id]
                ),
                current_survivals=(
                    runner_adversarial_survivals["current"][runner_id]
                ),
                current_normalized_score=(
                    runner_adversarial_score_totals["current"][runner_id]
                    / runner_adversarial_games["current"][runner_id]
                    if runner_adversarial_games["current"][runner_id]
                    else 0.0
                ),
                hall_of_fame_games=(
                    runner_adversarial_games["hall_of_fame"][runner_id]
                ),
                hall_of_fame_expected_games=(
                    runner_adversarial_expected_games[
                        "hall_of_fame"
                    ][runner_id]
                ),
                hall_of_fame_survivals=(
                    runner_adversarial_survivals["hall_of_fame"][runner_id]
                ),
                hall_of_fame_normalized_score=(
                    runner_adversarial_score_totals[
                        "hall_of_fame"
                    ][runner_id]
                    / runner_adversarial_games["hall_of_fame"][runner_id]
                    if runner_adversarial_games["hall_of_fame"][runner_id]
                    else 0.0
                ),
            )
            for runner_id in runner_adversarial_games["current"]
        }
        self.last_navigation_eligible = {
            "chaser": {
                id(genome) for genome in chaser_genomes
                if chaser_games[id(genome)]
                and id(genome) not in navigation_dirty["chaser"]
            },
            "runner": {
                id(genome) for genome in runner_genomes
                if runner_games[id(genome)]
                and id(genome) not in navigation_dirty["runner"]
            },
        }
