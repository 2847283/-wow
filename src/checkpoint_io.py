"""Pure-Python checkpoint/config loading shared by GUI and headless tools."""
import os
import pickle

import neat

from config.game_config import NEAT_CONFIG_PATH


CKPT = os.path.join(os.path.dirname(__file__), "..", "checkpoints")


def load_neat_config() -> neat.Config:
    return neat.Config(
        neat.DefaultGenome,
        neat.DefaultReproduction,
        neat.DefaultSpeciesSet,
        neat.DefaultStagnation,
        NEAT_CONFIG_PATH,
    )


def load_checkpoints(
        use_best: bool = False, ckpt_dir: str = CKPT,
        ) -> tuple:
    """Return ``(maze, chaser_genome, runner_genome)`` without importing SDL."""
    mazes_path = os.path.join(ckpt_dir, "mazes.pkl")
    best_paths = (
        os.path.join(ckpt_dir, "chaser_best.pkl"),
        os.path.join(ckpt_dir, "runner_best.pkl"),
    )
    if use_best and all(os.path.exists(path) for path in best_paths):
        chaser_path, runner_path = best_paths
    else:
        chaser_path = os.path.join(ckpt_dir, "chaser_final.pkl")
        runner_path = os.path.join(ckpt_dir, "runner_final.pkl")
    for path in (mazes_path, chaser_path, runner_path):
        if not os.path.exists(path):
            raise FileNotFoundError(
                f"找不到 {path}。请先运行 `python main.py train` 完成训练。"
            )
    with open(mazes_path, "rb") as handle:
        maze_data = pickle.load(handle)
    maze = maze_data["mazes"][0] if isinstance(maze_data, dict) else maze_data[0]
    with open(chaser_path, "rb") as handle:
        chaser_genome = pickle.load(handle)
    with open(runner_path, "rb") as handle:
        runner_genome = pickle.load(handle)
    return maze, chaser_genome, runner_genome
