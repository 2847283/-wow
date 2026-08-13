"""观看 AI 自我对弈模式。

加载训练产物（优先 chaser_best / runner_best）+ mazes.pkl，
让两个 champion AI 在每个迷宫上各打一局，pygame 实时渲染。

操作：
    R —— 重开当前局
    N —— 跳到下一个迷宫
    ESC / 关窗 —— 退出
    每局结束自动短暂停顿后切下一局；所有迷宫打完循环回第一个。
"""
import time

import pygame

from src.game_env import GameEnv
from src.controller import controller_from_genome
from src.evaluation_suites import make_demo_suite
from src.renderer import Renderer
from src.play_loop import _load_neat_config, _load_runtime_checkpoints
from src.sensors import allows_stationary_action

# 一局结束后停留多久再切下一局（秒）
END_PAUSE = 1.5


def _make_controllers(cfg, run_root=None):
    """加载双 champion，返回 (chaser_ctrl, runner_ctrl)。"""
    _, chaser_genome, runner_genome, sensor_version = _load_runtime_checkpoints(
        use_best=True,
        run_root=run_root,
    )
    chaser_ctrl = controller_from_genome(chaser_genome, cfg)
    runner_ctrl = controller_from_genome(runner_genome, cfg)
    return chaser_ctrl, runner_ctrl, sensor_version


def _load_mazes(run_root=None):
    del run_root
    return make_demo_suite()


def watch(fps: int | None = None, run_root=None) -> None:
    """fps=None 用配置默认；可传整数加速/减速观战。

    循环逻辑：当前局结束 → 停 END_PAUSE 秒 → 下一迷宫 → 全部打完回到第 0 个。
    """
    cfg = _load_neat_config()
    chaser_ctrl, runner_ctrl, sensor_version = _make_controllers(
        cfg, run_root=run_root,
    )
    mazes = _load_mazes(run_root=run_root)
    if not mazes:
        raise FileNotFoundError("mazes.pkl 为空，请先运行 `python main.py train`。")

    pygame.init()
    renderer = Renderer(mazes[0], title="观看 AI 自我对弈  R重开 N下一局 ESC退出")
    print(f"[watch] 共 {len(mazes)} 个迷宫，chaser vs runner 对战开始")

    maze_idx = 0
    env = GameEnv(mazes[maze_idx], sensor_version=sensor_version)
    navigation_debug = False

    try:
        while True:
            events = renderer.pump_events()
            if "__quit__" in events:
                break
            if pygame.K_F3 in events:
                navigation_debug = not navigation_debug
            if pygame.K_n in events:
                maze_idx = (maze_idx + 1) % len(mazes)
                env = GameEnv(
                    mazes[maze_idx], sensor_version=sensor_version,
                )
                renderer.maze = mazes[maze_idx]
                renderer._wall_surface = renderer._build_wall_surface(mazes[maze_idx])
                continue
            if pygame.K_r in events:
                env = GameEnv(
                    mazes[maze_idx], sensor_version=sensor_version,
                )
                continue

            if not env.done:
                chaser = chaser_ctrl.decide(
                    env.sense("chaser", sensor_version=sensor_version),
                    env.legal_actions("chaser"),
                    allow_stationary=allows_stationary_action(sensor_version),
                )
                runner = runner_ctrl.decide(
                    env.sense("runner", sensor_version=sensor_version),
                    env.legal_actions("runner"),
                    allow_stationary=allows_stationary_action(sensor_version),
                )
                res = env.step(
                    chaser.action,
                    runner.action,
                    chaser_attempted_wall=chaser.attempted_wall,
                    runner_attempted_wall=runner.attempted_wall,
                    chaser_requested_action=chaser.requested_action,
                    runner_requested_action=runner.requested_action,
                    chaser_guarded=True,
                    runner_guarded=True,
                )
                caption = f"迷宫 {maze_idx + 1}/{len(mazes)}"
                renderer.draw(env, {
                    "caption": caption,
                    "fps": fps,
                    "navigation_debug": navigation_debug,
                })
                if res.done:
                    winner = "追方捕获！" if res.winner == "chaser" else "跑方逃脱！"
                    print(f"[watch] 迷宫 {maze_idx + 1}: {winner} (帧 {res.frame})")
                    time.sleep(END_PAUSE)
                    maze_idx = (maze_idx + 1) % len(mazes)
                    env = GameEnv(
                        mazes[maze_idx], sensor_version=sensor_version,
                    )
                    renderer.maze = mazes[maze_idx]
                    renderer._wall_surface = renderer._build_wall_surface(mazes[maze_idx])
            else:
                # 结束后空转一帧等用户/或停顿结束切场
                renderer.draw(env, {"caption": f"迷宫 {maze_idx + 1}/{len(mazes)}"})
    finally:
        pygame.quit()
