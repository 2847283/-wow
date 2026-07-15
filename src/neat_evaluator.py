"""NEAT 自我对弈评估器。

两个独立种群（追方 / 跑方）以 self-play 形式评估：
每个个体与对面种群的 EVAL_OPPONENTS_PER_INDIVIDUAL 个对手平衡配对，
同一局同时给双方记分，避免把同一组合为两个角色重复模拟。
每对在所有迷宫上各打一局，奖励累加后按各自实际对局数取均值。

奖励函数（决定 AI 学什么）：
    追方：抓住 → 捕获基础分 - frame；另有低于最晚捕获分的路径进展塑形
    跑方：存活整局 → frame * 2；被抓住 → frame（活得越久越好）
"""
import math
import random

import neat

from config.game_config import (
    CHASER_CAPTURE_REWARD,
    CHASER_PROGRESS_REWARD,
    EVAL_OPPONENTS_PER_INDIVIDUAL,
    MAX_FRAMES_PER_EPISODE,
)
from src.game_env import GameEnv
from src.controller import Controller
from src.neat_network import AllocationLightFeedForwardNetwork
from src.sensors import route_distance_pixels


class SelfPlayEvaluator:
    """双种群 self-play 适应度评估器。"""

    def __init__(self, mazes, cfg, rng=None, strict: bool = False):
        self.mazes = mazes
        self.cfg = cfg
        self.rng = rng or random.Random()
        self.strict = strict
        self._net_cache: dict = {}

    def _evaluation_error(self, message: str, error: Exception) -> None:
        """普通模式兜底；长训严格模式让监督器重试整个未提交代。"""
        if self.strict:
            raise RuntimeError(message) from error
        print(f"[warn] {message}: {error}")

    # ---------- 网络缓存 ----------
    def _net_for(self, genome):
        """同一代内反复评估同一个 genome 时复用网络，避免反复 build。"""
        key = id(genome)
        if key not in self._net_cache:
            self._net_cache[key] = AllocationLightFeedForwardNetwork.create(
                genome, self.cfg,
            )
        return self._net_cache[key]

    # ---------- 适应度公式（独立、纯函数、便于单测） ----------
    @staticmethod
    def _score_chaser(winner: str, frame: int) -> float:
        """追方奖励：抓住越快越好；没抓住 0 分。"""
        if winner == "chaser":
            return CHASER_CAPTURE_REWARD - frame
        return 0.0

    @staticmethod
    def _score_chaser_progress(
            start_distance: float, closest_distance: float) -> float:
        """给未捕获追方有限的靠近梯度；不允许超过任何一次捕获的基础分。"""
        if start_distance <= 0.0:
            return 0.0
        progress = max(0.0, min(start_distance - closest_distance, start_distance))
        return CHASER_PROGRESS_REWARD * progress / start_distance

    @staticmethod
    def _score_runner(winner: str, frame: int) -> float:
        """跑方奖励：存活翻倍，被抓也按存活帧计分。"""
        if winner == "runner":
            return frame * 2.0
        return float(frame)

    # ---------- 单局对战 ----------
    def _run_episode(self, chaser_ctrl: Controller, runner_ctrl: Controller, maze):
        env = GameEnv(maze)
        start_distance = route_distance_pixels(
            env.chaser.x, env.chaser.y,
            env.runner.x, env.runner.y, maze,
        )
        closest_distance = start_distance
        while True:
            res = env.step(
                chaser_ctrl.act(env.sense("chaser")),
                runner_ctrl.act(env.sense("runner")),
            )
            closest_distance = min(
                closest_distance,
                route_distance_pixels(
                    env.chaser.x, env.chaser.y,
                    env.runner.x, env.runner.y, maze,
                ),
            )
            if res.done:
                return res.winner, res.frame, start_distance, closest_distance

    # ---------- 平衡配对 ----------
    def _balanced_pairs(self, chaser_genomes, runner_genomes):
        """相同规模种群中，每个个体恰好匹配 k 个不同对手。"""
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

    # ---------- 一代评估（入口） ----------
    def evaluate_generation(self, chaser_genomes, runner_genomes) -> None:
        """评估一代两个种群，把适应度写回每个 genome.fitness。

        任何个体评估抛错都兜底成 0.0，不让单点异常拖垮整代训练。
        """
        self._net_cache.clear()
        chaser_totals = {id(genome): 0.0 for genome in chaser_genomes}
        runner_totals = {id(genome): 0.0 for genome in runner_genomes}
        chaser_games = {id(genome): 0 for genome in chaser_genomes}
        runner_games = {id(genome): 0 for genome in runner_genomes}

        for genome in chaser_genomes + runner_genomes:
            genome.fitness = 0.0

        for chaser, runner in self._balanced_pairs(chaser_genomes, runner_genomes):
            try:
                chaser_ctrl = Controller(self._net_for(chaser))
            except Exception as error:  # noqa: BLE001 —— 坏个体不拖垮整代
                self._evaluation_error(f"chaser {chaser.key} 评估失败", error)
                continue
            try:
                runner_ctrl = Controller(self._net_for(runner))
            except Exception as error:  # noqa: BLE001
                self._evaluation_error(f"runner {runner.key} 评估失败", error)
                continue

            for maze in self.mazes:
                try:
                    winner, frame, start_distance, closest_distance = self._run_episode(
                        chaser_ctrl, runner_ctrl, maze,
                    )
                except Exception as error:  # noqa: BLE001
                    self._evaluation_error(
                        f"pair {chaser.key}/{runner.key} 对局失败", error,
                    )
                    continue

                chaser_totals[id(chaser)] += self._score_chaser(winner, frame)
                chaser_totals[id(chaser)] += self._score_chaser_progress(
                    start_distance, closest_distance,
                )
                runner_totals[id(runner)] += self._score_runner(winner, frame)
                chaser_games[id(chaser)] += 1
                runner_games[id(runner)] += 1

        for genome in chaser_genomes:
            count = chaser_games[id(genome)]
            genome.fitness = chaser_totals[id(genome)] / count if count else 0.0
        for genome in runner_genomes:
            count = runner_games[id(genome)]
            genome.fitness = runner_totals[id(genome)] / count if count else 0.0
