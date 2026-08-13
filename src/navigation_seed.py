"""Deterministic neural navigation priors for fresh NEAT populations."""
from __future__ import annotations


NAVIGATION_INITIALIZER_VERSION = "mixed-momentum-tactical-prior-v8"
_CHASER_PROFILES = tuple(
    (gain, stop_bias, 0.0, 0.0, 0.0)
    for gain in (2.0, 3.0, 4.0, 5.0, 6.0)
    for stop_bias in (0.01, 0.02)
)
_RUNNER_PROFILES = (
    (1.75, 0.01, 0.0, 0.0, 4.0),
    (1.75, 0.02, 0.0, 0.0, 4.0),
    (2.0, 0.01, 0.0, 0.0, 5.0),
    (2.0, 0.02, 0.0, 0.0, 5.0),
    (2.5, 0.01, 0.0, 0.0, 6.0),
    (2.5, 0.02, 0.0, 0.0, 6.0),
    (3.0, 0.01, 0.0, 0.0, 7.0),
    (3.0, 0.02, 0.0, 0.0, 7.0),
    (4.0, 0.01, 9.0, 0.0, 9.0),
    (4.0, 0.02, 9.0, 0.0, 9.0),
)


def seed_navigation_population(
        population,
        config,
        *,
        count: int,
        role: str,
        ) -> tuple[int, ...]:
    """Replace the first ``count`` fresh genomes with waypoint priors."""
    if role == "chaser":
        profiles = _CHASER_PROFILES
    elif role == "runner":
        profiles = _RUNNER_PROFILES
    else:
        raise ValueError(f"unknown navigation seed role: {role!r}")
    if (
        count < 0
        or count > len(profiles)
        or count > len(population.population)
    ):
        raise ValueError("navigation seed count must be between zero and ten")
    genome_ids = tuple(sorted(population.population))[:count]
    input_x, input_y = config.genome_config.input_keys[:2]
    stop, up, down, left, right = config.genome_config.output_keys
    for genome_id, (gain, stop_bias, safety, traversal, momentum) in zip(
            genome_ids, profiles,
            ):
        genome = population.population[genome_id]
        for connection in genome.connections.values():
            connection.weight = 0.0
            connection.enabled = True
        for node in genome.nodes.values():
            node.bias = 0.0
        genome.nodes[stop].bias = stop_bias
        genome.connections[(input_y, up)].weight = -gain
        genome.connections[(input_y, down)].weight = gain
        genome.connections[(input_x, left)].weight = -gain
        genome.connections[(input_x, right)].weight = gain
        if safety:
            target_gains = config.genome_config.input_keys[7:11]
            for input_key, output_key in zip(
                    target_gains,
                    (up, down, left, right),
                ):
                genome.connections[(input_key, output_key)].weight = safety
        if traversal:
            traversal_actions = config.genome_config.input_keys[11:15]
            for input_key, output_key in zip(
                    traversal_actions,
                    (up, down, left, right),
                    ):
                genome.connections[(input_key, output_key)].weight = traversal
        if momentum:
            previous_actions = config.genome_config.input_keys[15:19]
            for input_key, output_key in zip(
                    previous_actions,
                    (up, down, left, right),
                    ):
                genome.connections[(input_key, output_key)].weight = momentum
    if genome_ids:
        population.species.speciate(
            config, population.population, population.generation,
        )
    return genome_ids
