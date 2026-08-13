"""Fresh-population navigation priors remain neural and deterministic."""
import random

import neat
import pytest

from src.checkpoint_io import load_neat_config
from src.controller import controller_from_genome
from src.navigation_seed import seed_navigation_population
from src.sensors import input_size


def test_seeded_profiles_follow_cardinal_waypoints_and_stop_at_goal():
    cfg = load_neat_config()
    random.seed(2026080128)
    population = neat.Population(cfg)

    seeded_ids = seed_navigation_population(
        population, cfg, count=10, role="chaser",
    )

    observations = {
        1: [0.0, -1.0],
        2: [0.0, 1.0],
        3: [-1.0, 0.0],
        4: [1.0, 0.0],
        0: [0.0, 0.0],
    }
    assert len(seeded_ids) == 10
    for genome_id in seeded_ids:
        controller = controller_from_genome(
            population.population[genome_id], cfg,
        )
        for expected, waypoint in observations.items():
            observation = [*waypoint, *([0.0] * (input_size() - 2))]
            assert controller.act(observation, range(5)) == expected


def test_seeded_profiles_correct_quarter_pixel_alignment_offsets():
    from config.game_config import CELL

    cfg = load_neat_config()
    random.seed(2026080134)
    population = neat.Population(cfg)
    seeded_ids = seed_navigation_population(
        population, cfg, count=10, role="runner",
    )
    quarter_pixel = 0.25 / CELL

    for genome_id in seeded_ids:
        controller = controller_from_genome(
            population.population[genome_id], cfg,
        )
        for expected, waypoint in {
                1: [0.0, -quarter_pixel],
                2: [0.0, quarter_pixel],
                3: [-quarter_pixel, 0.0],
                4: [quarter_pixel, 0.0],
                }.items():
            observation = [*waypoint, *([0.0] * (input_size() - 2))]
            assert controller.act(observation, range(5)) == expected


def test_navigation_seed_count_is_bounded_and_uses_stable_genome_ids():
    cfg = load_neat_config()
    random.seed(17)
    population = neat.Population(cfg)
    expected = tuple(sorted(population.population)[:3])

    assert seed_navigation_population(
        population, cfg, count=3, role="runner",
    ) == expected
    with pytest.raises(ValueError, match="between zero and ten"):
        seed_navigation_population(population, cfg, count=-1, role="runner")
    with pytest.raises(ValueError, match="between zero and ten"):
        seed_navigation_population(population, cfg, count=11, role="runner")
    with pytest.raises(ValueError, match="unknown navigation seed role"):
        seed_navigation_population(population, cfg, count=1, role="spectator")


def test_runner_seed_pool_preserves_momentum_and_tactical_diversity():
    cfg = load_neat_config()
    random.seed(2026080137)
    chasers = neat.Population(cfg)
    runners = neat.Population(cfg)
    chaser_ids = seed_navigation_population(
        chasers, cfg, count=10, role="chaser",
    )
    runner_ids = seed_navigation_population(
        runners, cfg, count=10, role="runner",
    )
    observation = [0.0, -1.0, *([0.0] * (input_size() - 2))]
    observation[18] = 1.0  # previous final action = right

    for genome_id in chaser_ids:
        controller = controller_from_genome(chasers.population[genome_id], cfg)
        assert controller.act(observation, range(5)) == 1
    for genome_id in runner_ids:
        controller = controller_from_genome(runners.population[genome_id], cfg)
        assert controller.act(observation, range(5)) == 4

    tactical_escape = list(observation)
    tactical_escape[7] = 1.0  # tactical target says up
    tactical_escape[19] = 1.0  # mirrored-pursuit pressure is saturated
    tactical_actions = [
        controller_from_genome(
            runners.population[genome_id], cfg,
        ).act(tactical_escape, range(5))
        for genome_id in runner_ids
    ]
    assert tactical_actions.count(4) == 8
    assert tactical_actions.count(1) == 2

    at_junction = [0.0, -1.0, *([0.0] * (input_size() - 2))]
    for genome_id in runner_ids:
        controller = controller_from_genome(runners.population[genome_id], cfg)
        assert controller.act(at_junction, range(5)) == 1
