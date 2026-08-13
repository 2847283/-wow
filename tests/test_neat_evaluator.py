"""NEAT 自我对弈评估器测试。"""
import math
import os
from types import SimpleNamespace

import neat

from config.game_config import (
    CHASER_CAPTURE_REWARD,
    MAX_FRAMES_PER_EPISODE,
)
from src.maze import make_maze_set
from src.controller import ActionDecision
from src.neat_evaluator import SelfPlayEvaluator
from src.neat_evaluator import EpisodeOutcome
from src.neat_evaluator import navigation_stats_are_clean
from src.policies import stationary_action

CFG_PATH = os.path.join(os.path.dirname(__file__), "..", "config", "neat_config.txt")


def _make_cfg() -> neat.Config:
    return neat.Config(
        neat.DefaultGenome, neat.DefaultReproduction,
        neat.DefaultSpeciesSet, neat.DefaultStagnation, CFG_PATH,
    )


def _fresh_genomes(cfg: neat.Config, n: int = 3) -> list:
    pop = neat.Population(cfg)
    return list(pop.population.values())[:n]


def test_evaluate_assigns_finite_fitness_to_all():
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=123)
    ev = SelfPlayEvaluator(mazes, cfg)
    chasers = _fresh_genomes(cfg, 3)
    runners = _fresh_genomes(cfg, 3)
    ev.evaluate_generation(chasers, runners)
    for genome in chasers + runners:
        assert genome.fitness is not None
        assert genome.fitness >= 0
        assert math.isfinite(genome.fitness)


def test_config_dims_match_network():
    """NEAT 配置的输入/输出维度必须和 sensors/game_env 对齐。"""
    cfg = _make_cfg()
    from src.sensors import input_size
    from src.game_env import NUM_ACTIONS
    assert cfg.genome_config.num_inputs == input_size()
    assert cfg.genome_config.num_outputs == NUM_ACTIONS

    # 长训使用的低分配执行器必须与 neat-python 官方前馈网络逐输出一致。
    from src.neat_network import AllocationLightFeedForwardNetwork
    genome = _fresh_genomes(cfg, 1)[0]
    builtin = neat.nn.FeedForwardNetwork.create(genome, cfg)
    allocation_light = AllocationLightFeedForwardNetwork.create(genome, cfg)
    observation = [index / input_size() for index in range(input_size())]
    expected = builtin.activate(observation)
    actual = list(allocation_light.activate(observation))
    assert all(
        math.isclose(left, right, rel_tol=1e-12, abs_tol=1e-12)
        for left, right in zip(actual, expected)
    )

    signature = [
        (node, tuple((source, weight) for source, weight in links))
        for node, _activation, _bias, _response, links
        in allocation_light.node_evals
    ]
    genome.connections = dict(reversed(list(genome.connections.items())))
    reordered = AllocationLightFeedForwardNetwork.create(genome, cfg)
    reordered_signature = [
        (node, tuple((source, weight) for source, weight in links))
        for node, _activation, _bias, _response, links in reordered.node_evals
    ]
    assert reordered_signature == signature


def test_runner_who_survives_scores_more_than_caught():
    """跑方存活越久分越高：构造一个被立刻抓住 vs 一个撑满回合的对照。

    直接用内部 _score_runner 验证奖励公式形状，避免依赖网络策略。
    """
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=7)
    ev = SelfPlayEvaluator(mazes, cfg)
    survive = ev._score_runner("runner", MAX_FRAMES_PER_EPISODE)
    caught = ev._score_runner("chaser", 5)      # 5 帧被抓
    assert survive > caught
    assert survive == MAX_FRAMES_PER_EPISODE * 2
    assert caught == 5                           # 仅 frames_survived


def test_training_cutoff_is_not_scored_as_escape():
    """A short evaluator budget must not manufacture a runner victory."""
    assert SelfPlayEvaluator._score_runner("truncated", 450) == 450
    assert SelfPlayEvaluator._score_runner("runner", 450) == 900


def test_navigation_cleanliness_rejects_each_selection_event_family():
    clean = {
        "wall_streak_events": 0,
        "abab_events": 0,
        "recovery_triggers": 0,
        "max_blocked_streak": 29,
    }
    assert navigation_stats_are_clean(clean)
    for field, value in (
            ("wall_streak_events", 1),
            ("abab_events", 1),
            ("recovery_triggers", 1),
            ("max_blocked_streak", 30),
            ):
        assert not navigation_stats_are_clean({**clean, field: value})


def test_evaluator_exposes_role_local_navigation_eligible_genomes(monkeypatch):
    cfg = _make_cfg()
    chaser = _fresh_genomes(cfg, 1)[0]
    runner = _fresh_genomes(cfg, 1)[0]
    evaluator = SelfPlayEvaluator(
        make_maze_set(1, seed=41), cfg, script_baselines=False,
    )
    clean = {
        "wall_attempts": 0,
        "stagnant_frames": 0,
        "recovery_triggers": 0,
        "oscillation_frames": 0,
        "subcell_oscillation_frames": 0,
        "wall_streak_events": 0,
        "abab_events": 0,
        "max_blocked_streak": 0,
        "visited_cells": 10,
        "route_progress": 20.0,
        "start_route_distance": 100.0,
    }
    dirty = {**clean, "recovery_triggers": 1}
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda *_args, **_kwargs: EpisodeOutcome(
            "truncated", 100, 100.0, 50.0, dirty, clean,
        ),
    )

    evaluator.evaluate_generation([chaser], [runner])

    assert evaluator.last_navigation_eligible == {
        "chaser": set(),
        "runner": {id(runner)},
    }


def test_full_horizon_episode_reaches_real_runner_win():
    cfg = _make_cfg()
    maze = make_maze_set(1, seed=40)[0]
    evaluator = SelfPlayEvaluator([maze], cfg)

    truncated = evaluator._run_actors(
        stationary_action,
        stationary_action,
        maze,
        frame_limit=450,
    )
    full = evaluator._run_actors(
        stationary_action,
        stationary_action,
        maze,
        frame_limit=MAX_FRAMES_PER_EPISODE,
    )

    assert truncated.winner == "truncated"
    assert truncated.frame == 450
    assert full.winner == "runner"
    assert full.frame == MAX_FRAMES_PER_EPISODE


def test_chaser_who_catches_scores_more_than_misses():
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=7)
    ev = SelfPlayEvaluator(mazes, cfg)
    fast = ev._score_chaser("chaser", 5)   # 5 帧抓住
    miss = ev._score_chaser("runner", MAX_FRAMES_PER_EPISODE)
    assert fast == CHASER_CAPTURE_REWARD - 5
    assert miss == 0

    no_progress = ev._score_chaser_progress(100.0, 100.0)
    half_progress = ev._score_chaser_progress(100.0, 50.0)
    full_progress = ev._score_chaser_progress(100.0, 0.0)
    assert no_progress == 0.0
    assert 0.0 < half_progress < full_progress
    # 即使最后一帧才捕获，胜利基础分也高于未捕获的最大塑形分。
    assert ev._score_chaser(
        "chaser", MAX_FRAMES_PER_EPISODE,
    ) > full_progress


def test_chaser_episode_score_penalizes_stagnation_without_overriding_a_win():
    base_stats = {
        "wall_attempts": 0,
        "stagnant_frames": 0,
        "recovery_triggers": 0,
        "oscillation_frames": 0,
    }
    moving = EpisodeOutcome(
        "chaser", 900, 100.0, 0.0, base_stats, {},
    )
    stalled = EpisodeOutcome(
        "chaser", 900, 100.0, 0.0,
        {**base_stats, "stagnant_frames": 900}, {},
    )

    assert SelfPlayEvaluator._chaser_episode_score(moving) > (
        SelfPlayEvaluator._chaser_episode_score(stalled)
    )
    assert SelfPlayEvaluator._chaser_episode_score(stalled) > 0.0


def test_runner_behavior_score_rewards_exploration_and_escape():
    explored = {
        "visited_cells": 25,
        "route_progress": 300.0,
        "wall_attempts": 2,
        "stagnant_frames": 20,
        "start_route_distance": 500.0,
    }
    stuck = {
        "visited_cells": 1,
        "route_progress": 0.0,
        "wall_attempts": 400,
        "stagnant_frames": 850,
        "start_route_distance": 500.0,
    }

    assert SelfPlayEvaluator._score_runner_behavior(explored) > (
        SelfPlayEvaluator._score_runner_behavior(stuck)
    )


def test_evaluator_uses_current_hof_and_script_opponents():
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=31)
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    historical_chaser = _fresh_genomes(cfg, 1)[0]
    historical_runner = _fresh_genomes(cfg, 1)[0]
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        generation=3,
        hall_of_fame={
            "chaser": [(0, historical_chaser)],
            "runner": [(0, historical_runner)],
        },
    )

    evaluator.evaluate_generation(chaser, runner)

    assert evaluator.last_evaluation_counts["current"] > 0
    assert evaluator.last_evaluation_counts["hall_of_fame"] > 0
    assert evaluator.last_evaluation_counts["script"] > 0
    assert evaluator.last_evaluation_counts["seeded_random"] > 0
    assert evaluator.last_evaluation_frame_limits["current"] == {
        450, MAX_FRAMES_PER_EPISODE,
    }
    assert evaluator.last_evaluation_frame_limits["hall_of_fame"] == {
        450, MAX_FRAMES_PER_EPISODE,
    }


def test_only_runner_current_fitness_uses_full_adversarial_horizon(monkeypatch):
    cfg = _make_cfg()
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_maze_set(1, seed=311), cfg, script_baselines=False,
    )

    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda *_args, frame_limit: EpisodeOutcome(
            "truncated", frame_limit, 0.0, 0.0, {}, {},
        ),
    )
    monkeypatch.setattr(
        evaluator, "_chaser_episode_score", lambda outcome: outcome.frame,
    )
    monkeypatch.setattr(
        evaluator, "_runner_episode_score", lambda outcome: outcome.frame,
    )

    evaluator.evaluate_generation(chaser, runner)

    assert chaser[0].fitness == 450
    assert runner[0].fitness == MAX_FRAMES_PER_EPISODE


def test_only_runner_hof_fitness_uses_full_adversarial_horizon(monkeypatch):
    cfg = _make_cfg()
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_maze_set(1, seed=312),
        cfg,
        script_baselines=False,
        hall_of_fame={
            "chaser": [(0, _fresh_genomes(cfg, 1)[0])],
            "runner": [(0, _fresh_genomes(cfg, 1)[0])],
        },
    )

    monkeypatch.setattr(evaluator, "_balanced_pairs", lambda *_args: [])
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda *_args, frame_limit: EpisodeOutcome(
            "truncated", frame_limit, 0.0, 0.0, {}, {},
        ),
    )
    monkeypatch.setattr(
        evaluator, "_chaser_episode_score", lambda outcome: outcome.frame,
    )
    monkeypatch.setattr(
        evaluator, "_runner_episode_score", lambda outcome: outcome.frame,
    )

    evaluator.evaluate_generation(chaser, runner)

    assert chaser[0].fitness == 450
    assert runner[0].fitness == MAX_FRAMES_PER_EPISODE


def test_runner_adversarial_metrics_separate_current_and_hof_survival(
        monkeypatch,
        ):
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=315)
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    historical_chaser = _fresh_genomes(cfg, 1)[0]
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        script_baselines=False,
        hall_of_fame={
            "chaser": [(0, historical_chaser)],
            "runner": [],
        },
    )

    monkeypatch.setattr(
        evaluator,
        "_actor_for",
        lambda genome: SimpleNamespace(genome=genome),
    )

    def run_actors(chaser_actor, _runner_actor, _maze, *, frame_limit):
        winner = "runner" if chaser_actor.genome is chaser[0] else "chaser"
        return EpisodeOutcome(winner, frame_limit, 0.0, 0.0, {}, {})

    monkeypatch.setattr(evaluator, "_run_actors", run_actors)
    monkeypatch.setattr(
        evaluator,
        "_runner_episode_score",
        lambda outcome: float(outcome.frame),
    )
    evaluator.evaluate_generation(chaser, runner)

    metrics = evaluator.last_runner_adversarial_metrics[id(runner[0])]
    assert (metrics.current_games, metrics.current_expected_games) == (2, 2)
    assert metrics.current_survivals == 2
    assert (metrics.hall_of_fame_games, metrics.hall_of_fame_expected_games) == (
        2,
        2,
    )
    assert metrics.hall_of_fame_survivals == 0
    assert metrics.survival_rate == 0.5


def test_runner_adversarial_score_uses_its_own_frame_limit(monkeypatch):
    import src.neat_evaluator as evaluator_module

    cfg = _make_cfg()
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_maze_set(1, seed=316), cfg, script_baselines=False,
    )
    monkeypatch.setattr(
        evaluator_module, "RUNNER_ADVERSARIAL_FRAME_LIMIT", 100,
    )
    monkeypatch.setattr(
        evaluator_module, "RUNNER_ROUTE_GREEDY_FRAME_LIMIT", 200,
    )
    runner_stats = {
        "visited_cells": 60,
        "route_progress": 1.0,
        "start_route_distance": 1.0,
        "wall_attempts": 0,
        "stagnant_frames": 0,
    }
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda *_args, frame_limit: EpisodeOutcome(
            "runner", frame_limit, 0.0, 0.0, {}, runner_stats,
        ),
    )
    monkeypatch.setattr(evaluator, "_chaser_episode_score", lambda _outcome: 0.0)

    evaluator.evaluate_generation(chaser, runner)

    metrics = evaluator.last_runner_adversarial_metrics[id(runner[0])]
    assert metrics.current_normalized_score == 1.0


def test_runner_hof_reuses_one_historical_chaser_across_two_mazes(monkeypatch):
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=313)
    runners = _fresh_genomes(cfg, 4)
    historical_chasers = _fresh_genomes(cfg, 3)
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        script_baselines=False,
        hall_of_fame={
            "chaser": list(enumerate(historical_chasers)),
            "runner": [],
        },
    )
    calls = []

    monkeypatch.setattr(evaluator, "_balanced_pairs", lambda *_args: [])
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)
    monkeypatch.setattr(
        evaluator,
        "_actor_for",
        lambda genome: SimpleNamespace(genome=genome),
    )

    def run_actors(chaser_actor, runner_actor, maze, *, frame_limit):
        calls.append((chaser_actor, runner_actor, maze, frame_limit))
        return EpisodeOutcome("truncated", frame_limit, 0.0, 0.0, {}, {})

    monkeypatch.setattr(evaluator, "_run_actors", run_actors)
    evaluator.evaluate_generation([], runners)

    assert evaluator.last_evaluation_counts["hall_of_fame"] == 8
    assert [call[0].genome for call in calls] == [
        historical_chasers[0], historical_chasers[0],
        historical_chasers[1], historical_chasers[1],
        historical_chasers[2], historical_chasers[2],
        historical_chasers[0], historical_chasers[0],
    ]
    assert all(call[3] == MAX_FRAMES_PER_EPISODE for call in calls)
    for offset in range(0, len(calls), 2):
        assert calls[offset][1] is calls[offset + 1][1]
        assert calls[offset][0] is calls[offset + 1][0]


def test_runner_hof_single_chaser_preserves_two_game_actor_state(monkeypatch):
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=314)
    runner = _fresh_genomes(cfg, 1)
    historical_chaser = _fresh_genomes(cfg, 1)[0]
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        script_baselines=False,
        hall_of_fame={
            "chaser": [(0, historical_chaser)],
            "runner": [],
        },
    )
    calls = []

    monkeypatch.setattr(evaluator, "_balanced_pairs", lambda *_args: [])
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)
    monkeypatch.setattr(
        evaluator,
        "_actor_for",
        lambda genome: SimpleNamespace(genome=genome),
    )

    def run_actors(chaser_actor, runner_actor, maze, *, frame_limit):
        calls.append((chaser_actor, runner_actor, maze, frame_limit))
        return EpisodeOutcome("truncated", frame_limit, 0.0, 0.0, {}, {})

    monkeypatch.setattr(evaluator, "_run_actors", run_actors)
    evaluator.evaluate_generation([], runner)

    assert len(calls) == 2
    assert calls[0][0] is calls[1][0]
    assert calls[0][1] is calls[1][1]
    assert [call[2] for call in calls] == [mazes[1], mazes[0]]
    assert all(call[3] == MAX_FRAMES_PER_EPISODE for call in calls)


def test_runner_hof_mazes_complement_stationary_across_generations(
        monkeypatch,
        ):
    from src.evaluation_suites import make_training_suite

    cfg = _make_cfg()
    mazes = make_training_suite(3, seed=317)
    runner = _fresh_genomes(cfg, 1)
    historical_chaser = _fresh_genomes(cfg, 1)[0]
    observed = []

    for generation in range(3):
        evaluator = SelfPlayEvaluator(
            mazes,
            cfg,
            generation=generation,
            script_baselines=False,
            hall_of_fame={
                "chaser": [(0, historical_chaser)],
                "runner": [],
            },
        )
        monkeypatch.setattr(
            evaluator,
            "_run_actors",
            lambda _chaser, _runner, maze, *, frame_limit: EpisodeOutcome(
                "truncated", frame_limit, 0.0, 0.0, {}, {},
            ),
        )
        monkeypatch.setattr(
            evaluator, "_runner_episode_score", lambda _outcome: 0.0,
        )
        evaluator.evaluate_generation([], runner)
        observed.append([
            maze.kind for maze in evaluator.last_runner_hof_mazes
        ])

    assert observed == [
        ["rooms", "sparse"],
        ["sparse", "corridor"],
        ["corridor", "rooms"],
    ]


def test_runner_scored_games_are_balanced_across_training_topologies(
        monkeypatch,
        ):
    from collections import Counter
    from src.evaluation_suites import make_training_suite

    cfg = _make_cfg()
    chasers = _fresh_genomes(cfg, 2)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_training_suite(3, seed=318),
        cfg,
        generation=1,
        hall_of_fame={
            "chaser": [(0, _fresh_genomes(cfg, 1)[0])],
            "runner": [],
        },
    )
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda _chaser, _runner, _maze, *, frame_limit: EpisodeOutcome(
            "truncated", frame_limit, 0.0, 0.0, {}, {},
        ),
    )
    monkeypatch.setattr(evaluator, "_chaser_episode_score", lambda _outcome: 0.0)
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)

    evaluator.evaluate_generation(chasers, runner)

    kinds = evaluator.last_runner_scored_maze_kinds[id(runner[0])]
    assert len(kinds) == 12
    assert Counter(kinds) == {"corridor": 4, "rooms": 4, "sparse": 4}


def test_fresh_gen0_keeps_existing_ten_game_topology_mix(monkeypatch):
    from collections import Counter
    from src.evaluation_suites import make_training_suite

    cfg = _make_cfg()
    chasers = _fresh_genomes(cfg, 2)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_training_suite(3, seed=321),
        cfg,
        generation=0,
        hall_of_fame={"chaser": [], "runner": []},
    )
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda _chaser, _runner, _maze, *, frame_limit: EpisodeOutcome(
            "truncated", frame_limit, 0.0, 0.0, {}, {},
        ),
    )
    monkeypatch.setattr(evaluator, "_chaser_episode_score", lambda _outcome: 0.0)
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)

    evaluator.evaluate_generation(chasers, runner)

    kinds = evaluator.last_runner_scored_maze_kinds[id(runner[0])]
    assert len(kinds) == 10
    assert Counter(kinds) == {"corridor": 4, "rooms": 3, "sparse": 3}


def test_runner_hof_short_suite_does_not_duplicate_its_only_maze(monkeypatch):
    from src.evaluation_suites import make_training_suite

    cfg = _make_cfg()
    mazes = make_training_suite(1, seed=319)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        script_baselines=False,
        hall_of_fame={
            "chaser": [(0, _fresh_genomes(cfg, 1)[0])],
            "runner": [],
        },
    )
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda _chaser, _runner, _maze, *, frame_limit: EpisodeOutcome(
            "truncated", frame_limit, 0.0, 0.0, {}, {},
        ),
    )
    monkeypatch.setattr(evaluator, "_runner_episode_score", lambda _outcome: 0.0)

    evaluator.evaluate_generation([], runner)

    assert evaluator.last_runner_hof_mazes == mazes
    assert evaluator.last_evaluation_counts["hall_of_fame"] == 1


def test_chaser_hof_keeps_fixed_first_two_training_topologies(monkeypatch):
    from src.evaluation_suites import make_training_suite

    cfg = _make_cfg()
    chaser = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        make_training_suite(3, seed=320),
        cfg,
        generation=1,
        script_baselines=False,
        hall_of_fame={
            "chaser": [],
            "runner": [(0, _fresh_genomes(cfg, 1)[0])],
        },
    )
    observed = []
    monkeypatch.setattr(
        evaluator,
        "_run_actors",
        lambda _chaser, _runner, maze, *, frame_limit: (
            observed.append(maze.kind)
            or EpisodeOutcome("truncated", frame_limit, 0.0, 0.0, {}, {})
        ),
    )
    monkeypatch.setattr(evaluator, "_chaser_episode_score", lambda _outcome: 0.0)

    evaluator.evaluate_generation(chaser, [])

    assert observed == ["corridor", "rooms"]


def test_hall_of_fame_pressure_covers_multiple_training_topologies():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=32)
    chaser = _fresh_genomes(cfg, 1)
    runner = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(
        mazes,
        cfg,
        hall_of_fame={
            "chaser": [(0, _fresh_genomes(cfg, 1)[0])],
            "runner": [(0, _fresh_genomes(cfg, 1)[0])],
        },
    )

    evaluator.evaluate_generation(chaser, runner)

    assert evaluator.last_evaluation_counts["hall_of_fame"] == 4


def test_runner_training_includes_stationary_navigation_episode():
    cfg = _make_cfg()
    mazes = make_maze_set(2, seed=37)
    chasers = _fresh_genomes(cfg, 1)
    runners = _fresh_genomes(cfg, 2)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_counts["stationary_runner"] == len(runners)
    assert evaluator.last_evaluation_counts["script"] == len(chasers)
    assert evaluator.last_evaluation_counts["route_greedy_chaser"] == (
        len(runners) * len(mazes)
    )
    assert evaluator.last_evaluation_counts["seeded_random"] == (
        len(chasers) * len(mazes)
    )


def test_runner_route_greedy_pressure_covers_each_training_topology():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=39)
    chasers = _fresh_genomes(cfg, 1)
    runners = _fresh_genomes(cfg, 2)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_counts["route_greedy_chaser"] == (
        len(runners) * len(mazes)
    )
    assert set(evaluator.last_runner_route_greedy_metrics) == {
        id(runner) for runner in runners
    }
    for metrics in evaluator.last_runner_route_greedy_metrics.values():
        assert metrics.games == len(mazes)
        assert 0 <= metrics.survivals <= metrics.games
        assert 0.0 <= metrics.normalized_score <= 1.0
    assert evaluator.last_runner_route_greedy_expected_games == len(mazes)


def test_runner_route_metrics_are_rebuilt_for_each_generation():
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=40)
    evaluator = SelfPlayEvaluator(mazes, cfg)
    first_runner = _fresh_genomes(cfg, 1)
    second_runner = _fresh_genomes(cfg, 1)

    evaluator.evaluate_generation(_fresh_genomes(cfg, 1), first_runner)
    first_id = id(first_runner[0])
    assert first_id in evaluator.last_runner_route_greedy_metrics

    evaluator.evaluate_generation(_fresh_genomes(cfg, 1), second_runner)
    assert first_id not in evaluator.last_runner_route_greedy_metrics
    assert set(evaluator.last_runner_route_greedy_metrics) == {
        id(second_runner[0])
    }


def test_chaser_seeded_random_pressure_covers_each_training_topology():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=42)
    chasers = _fresh_genomes(cfg, 2)
    runners = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_counts["seeded_random"] == (
        len(chasers) * len(mazes)
    )
    assert evaluator.last_evaluation_frame_limits["seeded_random"] == {450}


def test_adversarial_training_uses_full_horizon_but_scripts_stay_bounded():
    cfg = _make_cfg()
    mazes = make_maze_set(1, seed=41)
    chasers = _fresh_genomes(cfg, 1)
    runners = _fresh_genomes(cfg, 1)
    evaluator = SelfPlayEvaluator(mazes, cfg)

    evaluator.evaluate_generation(chasers, runners)

    assert evaluator.last_evaluation_frame_limits["current"] == {
        450, MAX_FRAMES_PER_EPISODE,
    }
    assert evaluator.last_evaluation_frame_limits["script"] == {450}
    assert evaluator.last_evaluation_frame_limits["stationary_runner"] == {450}
    assert evaluator.last_evaluation_frame_limits["seeded_random"] == {450}
    assert evaluator.last_evaluation_frame_limits["route_greedy_chaser"] == {
        MAX_FRAMES_PER_EPISODE
    }


def test_script_opponent_maps_rotate_deterministically():
    cfg = _make_cfg()
    mazes = make_maze_set(3, seed=38)
    evaluator = SelfPlayEvaluator(mazes, cfg, generation=4)

    assert evaluator._rotating_maze(0) is mazes[1]
    assert evaluator._rotating_maze(1) is mazes[2]


def test_navigation_penalties_are_bounded_below_win_rewards():
    penalty = SelfPlayEvaluator._navigation_penalty({
        "recovery_triggers": 99,
        "oscillation_frames": 1000,
    })

    assert penalty == 150.0
    assert penalty < SelfPlayEvaluator._score_chaser("chaser", 900)
    assert penalty < SelfPlayEvaluator._score_runner("runner", 900)


def test_subcell_oscillation_uses_existing_bounded_penalty_budget():
    thrashing = {
        "recovery_triggers": 0,
        "oscillation_frames": 0,
        "subcell_oscillation_events": 1,
        "subcell_oscillation_frames": 1000,
        "wall_streak_events": 0,
        "abab_events": 0,
    }

    assert SelfPlayEvaluator._navigation_penalty(thrashing) == 50.0


def test_waypoint_reversals_are_not_navigation_penalties():
    reversing = {
        "recovery_triggers": 0,
        "oscillation_frames": 0,
        "subcell_oscillation_events": 0,
        "subcell_oscillation_frames": 0,
        "raw_waypoint_reverse_frames": 1000,
        "wall_streak_events": 0,
        "abab_events": 0,
    }

    assert SelfPlayEvaluator._navigation_penalty(reversing) == 0.0


def test_episode_guards_neural_decisions_but_not_script_actions():
    cfg = _make_cfg()
    evaluator = SelfPlayEvaluator(make_maze_set(1, seed=41), cfg)
    neural = ActionDecision(4, 1, True)

    outcome = evaluator._run_actors(
        lambda _env, _role: neural,
        lambda _env, _role: 0,
        evaluator.mazes[0],
    )

    assert outcome.chaser_stats["recovery_triggers"] > 0
    assert outcome.runner_stats["recovery_triggers"] == 0
