"""训练生命周期回归：跨代种群必须变化，final 必须来自最后已评估代。"""
import os
import pickle
import random

from src import training_loop


SMALL_CFG = os.path.join(
    os.path.dirname(__file__), "..", "config", "neat_config_small.txt"
)


def _load(path):
    with open(path, "rb") as handle:
        return pickle.load(handle)


def _signature(genome):
    """提取足以区分 NEAT genome 的稳定结构/参数签名。"""
    nodes = tuple(sorted(
        (key, node.bias, node.response, node.activation, node.aggregation)
        for key, node in genome.nodes.items()
    ))
    connections = tuple(sorted(
        (key, connection.weight, connection.enabled)
        for key, connection in genome.connections.items()
    ))
    return genome.key, nodes, connections


def test_two_generations_change_genomes_and_final_is_last_evaluated(
        tmp_path, monkeypatch):
    class FakeEvaluator:
        def __init__(self, *args, **kwargs):
            self.generation = 0

        def evaluate_generation(self, chasers, runners):
            for genomes in (chasers, runners):
                for index, genome in enumerate(genomes):
                    genome.fitness = self.generation * 100.0 + index
            self.generation += 1

    random.seed(7)
    monkeypatch.setattr(training_loop, "CKPT", str(tmp_path))
    monkeypatch.setattr(training_loop, "SelfPlayEvaluator", FakeEvaluator)

    training_loop.run(generations=2, neat_config_path=SMALL_CFG, seed=7)

    for role in ("chaser", "runner"):
        gen0 = _load(tmp_path / f"{role}_gen0.pkl")
        gen1 = _load(tmp_path / f"{role}_gen1.pkl")
        final = _load(tmp_path / f"{role}_final.pkl")

        assert _signature(gen0) != _signature(gen1)
        assert _signature(final) == _signature(gen1)
        assert final.fitness == gen1.fitness
