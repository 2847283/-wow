import random
from src.maze import generate_corridor_maze
from src.game_env import GameEnv, NUM_ACTIONS, ACTIONS, cell_center
from src.sensors import input_size
from config.game_config import (
    CELL, CHASER_SPEED, RUNNER_SPEED, CHASE_RADIUS,
    MAX_FRAMES_PER_EPISODE,
)

maze = generate_corridor_maze(random.Random(1))

def test_reset_places_squares_at_starts():
    env = GameEnv(maze)
    cpx, cpy = cell_center(*maze.chaser_start_cell)
    rpx, rpy = cell_center(*maze.runner_start_cell)
    assert (env.chaser.x, env.chaser.y) == (cpx, cpy)
    assert (env.runner.x, env.runner.y) == (rpx, rpy)
    assert env.frame == 0 and env.done is False and env.winner is None

def test_reset_idempotent_resets_state():
    env = GameEnv(maze)
    env.step(2, 1)  # 动几步
    assert env.frame > 0
    env.reset()
    assert env.frame == 0 and env.done is False

def test_sense_returns_correct_size_for_both_roles():
    env = GameEnv(maze)
    assert len(env.sense("chaser")) == input_size()
    assert len(env.sense("runner")) == input_size()

def test_runner_wins_on_timeout():
    env = GameEnv(maze)
    # 双方都不动（动作0），跑满帧数 → runner 逃脱
    for _ in range(MAX_FRAMES_PER_EPISODE - 1):
        res = env.step(0, 0)
        assert not res.done
    res = env.step(0, 0)
    assert res.done and res.winner == "runner"

def test_chaser_wins_on_capture():
    # 手工把 runner 摆到 chaser 旁边，验证一步即捕获
    env = GameEnv(maze)
    env.reset()
    cx, cy = env.chaser.x, env.chaser.y
    env.runner.x = cx + CHASE_RADIUS  # 刚好在半径边上
    env.runner.y = cy
    res = env.step(0, 0)  # 都不动
    assert res.done and res.winner == "chaser"

def test_step_moves_square_when_unobstructed():
    env = GameEnv(maze)
    before_x = env.chaser.x
    runner_before_y = env.runner.y
    # 追方有速度优势；双方一步位移分别使用各自速度。
    res = env.step(4, 0)
    assert env.chaser.x == before_x + CHASER_SPEED
    assert res.frame == 1
    env.step(0, 1)
    assert env.runner.y == runner_before_y - RUNNER_SPEED

def test_step_after_done_is_safe():
    env = GameEnv(maze)
    env.runner.x = env.chaser.x + 1
    env.runner.y = env.chaser.y
    res = env.step(0, 0)
    assert res.done
    # 再次 step 不应抛异常，状态保持
    res2 = env.step(1, 1)
    assert res2.done and res2.winner == "chaser"

def test_num_actions_is_5():
    assert NUM_ACTIONS == 5
    assert set(ACTIONS.keys()) == {0, 1, 2, 3, 4}


def test_legal_actions_exclude_local_wall_moves():
    env = GameEnv(maze)
    legal = env.legal_actions("chaser")

    assert 0 in legal
    assert 1 not in legal
    assert 3 not in legal
    assert 4 in legal


def test_wall_stagnation_visited_and_route_telemetry():
    env = GameEnv(maze)
    env.step(1, 0)
    blocked = env.telemetry_snapshot("chaser")
    assert blocked["wall_attempts"] == 1
    assert blocked["stagnant_frames"] == 1
    assert blocked["wall_rate"] == 1.0

    for _ in range(4):
        env.step(4, 0)
    moving = env.telemetry_snapshot("chaser")
    assert moving["visited_cells"] >= 2
    assert moving["max_stagnation"] >= 1
    assert "route_progress" in moving


def test_masked_wall_attempt_is_counted_even_when_fallback_moves():
    env = GameEnv(maze)
    before = env.chaser.x
    env.step(4, 0, chaser_attempted_wall=True)

    telemetry = env.telemetry_snapshot("chaser")
    assert env.chaser.x > before
    assert telemetry["wall_attempts"] == 1
