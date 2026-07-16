"""Behavior-aware coevolution against current, historical, and scripted rivals."""
from __future__ import annotations

from dataclasses import dataclass
import random
from typing import Callable

from config.game_config import (
    CHASER_CAPTURE_REWARD,
    CHASER_PROGRESS_REWARD,
    CHASER_WALL_PENALTY,
    EVAL_OPPONENTS_PER_INDIVIDUAL,
    RUNNER_ESCAPE_PROGRESS_REWARD,
    RUNNER_STAGNATION_PENALTY,
    RUNNER_VISITED_CELL_CAP,
    RUNNER_VISITED_CELL_REWARD,
    RUNNER_WALL_PENALTY,
    TRAINING_FRAME_LIMIT,
)
from src.controller import ActionDecision, Controller
from src.game_env import GameEnv
from src.neat_network import AllocationLightFeedForwardNetwork
from src.policies import route_greedy_action, stationary_action


Actor = Callable[[GameEnv, str], int | ActionDecision]


@dataclass(frozen=True)
class EpisodeOutcome:
    winner: str
    frame: int
    start_distance: float
    closest_distance: float
    chaser_stats: dict
    runner_stats: dict


class SelfPlayEvaluator:
    def __init__(
            self,
            mazes,
            cfg,
            rng=None,
            strict: bool = False,
            hall_of_fame: dict | None = None,
            script_baselines: bool = True,
            ):
        self.mazes = mazes
        self.cfg = cfg
        self.rng = rng or random.Random()
        self.strict = strict
        self.hall_of_fame = hall_of_fame or {"chaser": [], "runner": []}
        self.script_baselines = script_baselines
        self._net_cache: dict[int, object] = {}
        self.last_evaluation_counts = {
            "current": 0,
            "hall_of_fame": 0,
            "script": 0,
        }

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
            - outcome.chaser_stats["wall_attempts"] * CHASER_WALL_PENALTY,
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
            ) -> EpisodeOutcome:
        env = GameEnv(maze)
        while not env.done:
            chaser = self._decision(chaser_actor(env, "chaser"))
            runner = self._decision(runner_actor(env, "runner"))
            result = env.step(
                chaser.action,
                runner.action,
                chaser_attempted_wall=chaser.attempted_wall,
                runner_attempted_wall=runner.attempted_wall,
            )
            if not env.done and env.frame >= TRAINING_FRAME_LIMIT:
                # A training-budget cutoff is not an escape.  Treating it as
                # a runner win taught genomes to loiter far from the chaser
                # until the short evaluator budget expired, even though the
                # real 900-frame match was still undecided.
                result = type(result)(True, None, env.frame)
                break
        chaser_stats = env.telemetry_snapshot("chaser")
        runner_stats = env.telemetry_snapshot("runner")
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
                env.sense(role), env.legal_actions(role),
            ),
            lambda env, role: runner_ctrl.decide(
                env.sense(role), env.legal_actions(role),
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

    def evaluate_generation(self, chaser_genomes, runner_genomes) -> None:
        self._net_cache.clear()
        self.last_evaluation_counts = {
            "current": 0,
            "hall_of_fame": 0,
            "script": 0,
        }
        chaser_totals = {id(genome): 0.0 for genome in chaser_genomes}
        runner_totals = {id(genome): 0.0 for genome in runner_genomes}
        chaser_games = {id(genome): 0 for genome in chaser_genomes}
        runner_games = {id(genome): 0 for genome in runner_genomes}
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
                ) -> None:
            try:
                actual_chaser_actor = chaser_actor or self._actor_for(chaser_genome)
                actual_runner_actor = runner_actor or self._actor_for(runner_genome)
                for maze in mazes:
                    outcome = self._run_actors(
                        actual_chaser_actor,
                        actual_runner_actor,
                        maze,
                    )
                    self.last_evaluation_counts[source] += 1
                    if score_chaser:
                        chaser_totals[id(chaser_genome)] += self._chaser_episode_score(
                            outcome,
                        )
                        chaser_games[id(chaser_genome)] += 1
                    if score_runner:
                        runner_totals[id(runner_genome)] += self._runner_episode_score(
                            outcome,
                        )
                        runner_games[id(runner_genome)] += 1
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
                score_runner=True,
            )

        historical_runners = self._historical("runner")
        historical_chasers = self._historical("chaser")
        if self.mazes and historical_runners:
            for index, chaser in enumerate(chaser_genomes):
                play(
                    chaser,
                    historical_runners[index % len(historical_runners)],
                    self.mazes[:1],
                    "hall_of_fame",
                    score_chaser=True,
                    score_runner=False,
                )
        if self.mazes and historical_chasers:
            for index, runner in enumerate(runner_genomes):
                play(
                    historical_chasers[index % len(historical_chasers)],
                    runner,
                    self.mazes[:1],
                    "hall_of_fame",
                    score_chaser=False,
                    score_runner=True,
                )

        if self.script_baselines and self.mazes:
            # Script pressure must cover every training topology.  A single
            # map let champions specialize around one favourable start.
            maze = self.mazes
            for chaser in chaser_genomes:
                play(
                    chaser,
                    None,
                    maze,
                    "script",
                    score_chaser=True,
                    score_runner=False,
                    runner_actor=stationary_action,
                )
            for runner in runner_genomes:
                play(
                    None,
                    runner,
                    maze,
                    "script",
                    score_chaser=False,
                    score_runner=True,
                    chaser_actor=route_greedy_action,
                )

        for genome in chaser_genomes:
            count = chaser_games[id(genome)]
            genome.fitness = chaser_totals[id(genome)] / count if count else 0.0
        for genome in runner_genomes:
            count = runner_games[id(genome)]
            genome.fitness = runner_totals[id(genome)] / count if count else 0.0
