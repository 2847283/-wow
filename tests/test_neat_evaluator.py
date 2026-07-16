"""NEAT 自我对弈评估器测试。"""
import math
import os

import neat

from config.game_config import (
    CHASER_CAPTURE_REWARD,
    MAX_FRAMES_PER_EPISODE,
)
from src.maze import make_maze_set
from src.neat_evaluator import SelfPlayEvaluator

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
        hall_of_fame={
            "chaser": [(0, historical_chaser)],
            "runner": [(0, historical_runner)],
        },
    )

    evaluator.evaluate_generation(chaser, runner)

    assert evaluator.last_evaluation_counts["current"] > 0
    assert evaluator.last_evaluation_counts["hall_of_fame"] > 0
    assert evaluator.last_evaluation_counts["script"] > 0
