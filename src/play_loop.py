"""人 vs AI 对战模式。

加载训练产物（优先 *_best.pkl，回退 *_final.pkl）+ mazes.pkl，
人扮演指定角色，AI 扮演对方，pygame 实时渲染 + 键盘控制。

操作：
    方向键 / WASD 控制人类角色
    ESC 或关窗退出
人类动作映射到 game_env.ACTIONS：
    0 不动  1 上  2 下  3 左  4 右
"""
import pygame

from src.checkpoint_io import (
    CKPT,
    load_checkpoints,
    load_neat_config,
    load_run_checkpoints,
)
from src.game_env import GameEnv
from src.controller import controller_from_genome
from src.evaluation_suites import make_demo_suite
from src.renderer import Renderer
from src.human_input import HumanInputBuffer
from src.sensors import allows_stationary_action

# 键 → 动作 ID（与 game_env.ACTIONS 对齐）
KEY_TO_ACTION = {
    pygame.K_UP: 1, pygame.K_w: 1,
    pygame.K_DOWN: 2, pygame.K_s: 2,
    pygame.K_LEFT: 3, pygame.K_a: 3,
    pygame.K_RIGHT: 4, pygame.K_d: 4,
}


def _load_neat_config():
    return load_neat_config()


def _load_checkpoints(
        use_best: bool = False,
        run_root=None,
        demo_index: int = 1,
        ) -> tuple:
    """返回 (maze, chaser_genome, runner_genome)。

    默认严格加载 *_final.pkl；play/watch 传 use_best=True 时，只有双角色
    best 都存在才一起使用，避免混用不同选择状态。
    """
    return _load_runtime_checkpoints(
        use_best=use_best,
        run_root=run_root,
        demo_index=demo_index,
    )[:3]


def _load_runtime_checkpoints(
        use_best: bool = False,
        run_root=None,
        demo_index: int = 1,
        ) -> tuple:
    from src.sensors import LEGACY_SENSOR_VERSION

    demo_mazes = make_demo_suite()
    if not 1 <= demo_index <= len(demo_mazes):
        raise ValueError(
            f"demo_index 必须在 1..{len(demo_mazes)}，收到 {demo_index!r}"
        )
    demo_maze = demo_mazes[demo_index - 1]

    if run_root is not None:
        _mazes, chaser, runner, manifest = load_run_checkpoints(
            run_root,
            use_selected=use_best,
        )
        return demo_maze, chaser, runner, manifest["sensor_version"]
    _maze, chaser, runner = load_checkpoints(use_best=use_best, ckpt_dir=CKPT)
    return demo_maze, chaser, runner, LEGACY_SENSOR_VERSION


def _human_action(pressed_keys, keydown_events=()) -> int:
    """把当前按下的键转成动作。多键时取一个确定优先级（上>下>左>右）。"""
    for key, action in KEY_TO_ACTION.items():
        if pressed_keys[key]:
            return action
    # A quick tap can begin and end between two key-state polls.  Preserve it
    # from the KEYDOWN events returned by Renderer.pump_events().
    for key in keydown_events:
        action = KEY_TO_ACTION.get(key)
        if action is not None:
            return action
    return 0


def format_play_result(human_role: str, result) -> str:
    """Return the stable one-line record used by manual acceptance runs."""
    return (
        f"[play-result] human_role={human_role} winner={result.winner} "
        f"human_won={int(result.winner == human_role)} frame={result.frame}"
    )


def play(human_role: str = "chaser", run_root=None, demo_index: int = 1) -> None:
    """human_role: 'chaser' | 'runner' —— 人扮演谁，AI 扮演对方。"""
    if human_role not in ("chaser", "runner"):
        raise ValueError(f"human_role 必须是 'chaser' 或 'runner'，收到 {human_role!r}")

    maze, chaser_genome, runner_genome, sensor_version = _load_runtime_checkpoints(
        use_best=True,
        run_root=run_root,
        demo_index=demo_index,
    )
    cfg = _load_neat_config()
    ai_role = "runner" if human_role == "chaser" else "chaser"
    ai_genome = runner_genome if ai_role == "runner" else chaser_genome
    ai_ctrl = controller_from_genome(ai_genome, cfg)

    pygame.init()
    env = GameEnv(maze, sensor_version=sensor_version)
    title = f"人 vs AI  你={human_role}（红追/蓝逃）  方向键/WASD 移动  ESC退出"
    renderer = Renderer(maze, title=title)
    input_buffer = HumanInputBuffer(turn_buffer_frames=6)
    navigation_debug = False
    print(f"[play] 你扮演 {human_role}，AI 扮演 {ai_role}")

    try:
        while True:
            events = renderer.pump_events()
            if "__quit__" in events:
                break
            if pygame.K_F3 in events:
                navigation_debug = not navigation_debug

            keys = pygame.key.get_pressed()
            held_actions = {
                action
                for key, action in KEY_TO_ACTION.items()
                if keys[key]
            }
            pressed_actions = [
                KEY_TO_ACTION[key]
                for key in events
                if key in KEY_TO_ACTION
            ]
            human_action = input_buffer.decide(
                held_actions,
                pressed_actions,
                env.legal_actions(human_role),
            )

            if human_role == "chaser":
                decision = ai_ctrl.decide(
                    env.sense(ai_role, sensor_version=sensor_version),
                    env.legal_actions(ai_role),
                    allow_stationary=allows_stationary_action(sensor_version),
                )
                res = env.step(
                    human_action,
                    decision.action,
                    runner_attempted_wall=decision.attempted_wall,
                    runner_requested_action=decision.requested_action,
                    runner_guarded=True,
                )
            else:
                decision = ai_ctrl.decide(
                    env.sense(ai_role, sensor_version=sensor_version),
                    env.legal_actions(ai_role),
                    allow_stationary=allows_stationary_action(sensor_version),
                )
                res = env.step(
                    decision.action,
                    human_action,
                    chaser_attempted_wall=decision.attempted_wall,
                    chaser_requested_action=decision.requested_action,
                    chaser_guarded=True,
                )

            caption = f"你={human_role}  AI={ai_role}"
            renderer.draw(env, {
                "caption": caption,
                "navigation_debug": navigation_debug,
            })

            if res.done:
                print(format_play_result(human_role, res), flush=True)
                # 结束后停留一帧让玩家看到结果，再等 ESC/关窗
                renderer.draw(env, {"caption": caption + "  按ESC退出"})
                _wait_for_exit(renderer)
                break
    finally:
        pygame.quit()


def _wait_for_exit(renderer: Renderer) -> None:
    """游戏结束后阻塞，直到用户 ESC 或关窗。"""
    while True:
        if "__quit__" in renderer.pump_events():
            return
        renderer.clock.tick(15)  # 低帧率空转，省 CPU
