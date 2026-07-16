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
from src.renderer import Renderer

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
        ) -> tuple:
    """返回 (maze, chaser_genome, runner_genome)。

    默认严格加载 *_final.pkl；play/watch 传 use_best=True 时，只有双角色
    best 都存在才一起使用，避免混用不同选择状态。
    """
    if run_root is not None:
        mazes, chaser, runner, _manifest = load_run_checkpoints(
            run_root,
            use_selected=use_best,
        )
        return mazes[0], chaser, runner
    return load_checkpoints(use_best=use_best, ckpt_dir=CKPT)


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


def play(human_role: str = "chaser", run_root=None) -> None:
    """human_role: 'chaser' | 'runner' —— 人扮演谁，AI 扮演对方。"""
    if human_role not in ("chaser", "runner"):
        raise ValueError(f"human_role 必须是 'chaser' 或 'runner'，收到 {human_role!r}")

    maze, chaser_genome, runner_genome = _load_checkpoints(
        use_best=True,
        run_root=run_root,
    )
    cfg = _load_neat_config()
    ai_role = "runner" if human_role == "chaser" else "chaser"
    ai_genome = runner_genome if ai_role == "runner" else chaser_genome
    ai_ctrl = controller_from_genome(ai_genome, cfg)

    pygame.init()
    env = GameEnv(maze)
    title = f"人 vs AI  你={human_role}（红追/蓝逃）  方向键/WASD 移动  ESC退出"
    renderer = Renderer(maze, title=title)
    print(f"[play] 你扮演 {human_role}，AI 扮演 {ai_role}")

    try:
        while True:
            events = renderer.pump_events()
            if "__quit__" in events:
                break

            keys = pygame.key.get_pressed()
            human_action = _human_action(keys, events)

            if human_role == "chaser":
                decision = ai_ctrl.decide(
                    env.sense(ai_role), env.legal_actions(ai_role),
                )
                res = env.step(
                    human_action,
                    decision.action,
                    runner_attempted_wall=decision.attempted_wall,
                )
            else:
                decision = ai_ctrl.decide(
                    env.sense(ai_role), env.legal_actions(ai_role),
                )
                res = env.step(
                    decision.action,
                    human_action,
                    chaser_attempted_wall=decision.attempted_wall,
                )

            caption = f"你={human_role}  AI={ai_role}"
            renderer.draw(env, {"caption": caption})

            if res.done:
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
