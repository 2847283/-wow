import random
from src.maze import generate_corridor_maze
from src.game_env import GameEnv, NUM_ACTIONS, ACTIONS, cell_center
from src.sensors import input_size
from config.game_config import (
    CELL, CHASER_SPEED, LEGACY_RUNNER_SPEED, RUNNER_SPEED, CHASE_RADIUS,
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


def test_v24_chaser_commits_only_after_boundary_parallel_pursuit_streak():
    from config.game_config import (
        CHASER_PARALLEL_STREAK_FRAMES,
        CHASER_TARGET_COMMIT_FRAMES,
    )
    from src import sensors
    from src.maze import Maze

    cols, rows = 30, 12
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (12, 2), (12, 10)))

    assert env.navigation_goal_cell("chaser") == (12, 10)
    env.runner.x, env.runner.y = cell_center(13, 10)
    assert env.navigation_goal_cell("chaser") == (13, 10)

    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        env.step(4, 4)
    assert env.chaser_pursuit_goal is None

    v21 = GameEnv(
        Maze(cols, rows, grid, (2, 2), (12, 3)),
        sensor_version=sensors.INTERCEPT_ESCAPE_SENSOR_VERSION,
    )
    v21.runner.x, v21.runner.y = cell_center(13, 3)
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        v21.step(4, 4)
    assert v21.chaser_pursuit_goal is not None

    v22 = GameEnv(
        Maze(cols, rows, grid, (2, 2), (12, 3)),
        sensor_version=sensors.GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
    )
    v22.runner.x, v22.runner.y = cell_center(13, 3)
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        v22.step(4, 4)
    assert v22.chaser_pursuit_goal is None
    v22.reset()
    v22.runner.x, v22.runner.y = cell_center(13, 3)
    from config.game_config import LEGACY_CHASER_PARALLEL_STREAK_FRAMES
    for _ in range(LEGACY_CHASER_PARALLEL_STREAK_FRAMES):
        v22.step(4, 4, chaser_guarded=True)
    assert v22.chaser_pursuit_goal is not None

    env.reset()
    env.runner.x, env.runner.y = cell_center(13, 10)
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        env.step(4, 4, chaser_guarded=True)
    committed = env.chaser_pursuit_goal
    runner_cell = env.maze.pixel_to_cell(
        int(env.runner.x), int(env.runner.y),
    )
    chaser_cell = env.maze.pixel_to_cell(
        int(env.chaser.x), int(env.chaser.y),
    )
    assert committed is not None and committed[1] != chaser_cell[1]
    assert committed == runner_cell

    env.runner.x += CELL
    assert env.navigation_goal_cell("chaser") == committed
    old = env.navigation_goal_cell(
        "chaser", sensor_version=sensors.NONBACKTRACKING_SENSOR_VERSION,
    )
    assert old != committed

    env.frame = env.chaser_pursuit_goal_frame + CHASER_TARGET_COMMIT_FRAMES
    assert env.navigation_goal_cell("chaser") != committed
    assert env.chaser_pursuit_goal is None

    env.reset()
    assert env.chaser_pursuit_goal is None
    assert env.chaser_parallel_streak == 0


def test_v24_parallel_intercept_does_not_fire_in_map_interior():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src import sensors
    from src.maze import Maze

    cols, rows = 40, 20
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"

    current = GameEnv(Maze(cols, rows, grid, (2, 8), (15, 10)))
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        current.step(4, 4, chaser_guarded=True)
    assert current.chaser_parallel_streak == 0
    assert current.chaser_pursuit_goal is None

    far_across_boundary = GameEnv(
        Maze(cols, rows, grid, (2, 8), (15, 18)),
    )
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        far_across_boundary.step(4, 4, chaser_guarded=True)
    assert far_across_boundary.chaser_parallel_streak == 0
    assert far_across_boundary.chaser_pursuit_goal is None

    historical_v23 = GameEnv(
        Maze(cols, rows, grid, (2, 8), (15, 10)),
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        historical_v23.step(4, 4, chaser_guarded=True)
    assert historical_v23.chaser_pursuit_goal is not None


def test_v23_guarded_interior_mirror_triggers_gateway_on_frame_30_only():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src import sensors
    from src.maze import Maze

    cols, rows = 40, 20
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    mirror_maze = Maze(cols, rows, grid, (2, 8), (15, 10))

    unguarded = GameEnv(
        mirror_maze,
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES):
        unguarded.step(4, 4)
    assert unguarded.chaser_pursuit_goal is None

    guarded = GameEnv(
        mirror_maze,
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES - 1):
        guarded.step(4, 4, chaser_guarded=True)
    assert guarded.chaser_pursuit_goal is None

    guarded.step(4, 4, chaser_guarded=True)
    chaser_cell = guarded.maze.pixel_to_cell(
        int(guarded.chaser.x), int(guarded.chaser.y),
    )
    runner_cell = guarded.maze.pixel_to_cell(
        int(guarded.runner.x), int(guarded.runner.y),
    )
    gateway = sensors.first_vertical_route_cell(
        chaser_cell, runner_cell, guarded.maze,
    )

    assert guarded.frame == CHASER_PARALLEL_STREAK_FRAMES
    assert guarded.chaser_pursuit_goal == gateway
    assert gateway != runner_cell


def test_v24_chaser_observation_routes_to_committed_intercept_cell():
    from src.maze import Maze

    cols, rows = 12, 9
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    # The direct route to the runner begins down.  The committed old runner
    # cell begins right, proving both waypoint and gains use the stable goal.
    env = GameEnv(Maze(cols, rows, grid, (3, 3), (7, 3)))
    env.chaser_pursuit_goal = (7, 3)
    env.chaser_pursuit_goal_frame = env.frame
    env.runner.x, env.runner.y = cell_center(3, 6)

    features = env.sense("chaser")

    assert features[0] > 0.0
    assert features[1] == 0.0
    assert features[8] < features[10]  # down is worse than right


def test_v24_boundary_pressure_tolerates_failed_vertical_dither():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src.maze import Maze

    cols, rows = 40, 12
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (15, 2), (15, 10)))

    while env.chaser_pursuit_goal is None:
        for _ in range(8):
            env.step(4, 4, chaser_guarded=True)
            if env.chaser_pursuit_goal is not None:
                break
        if env.chaser_pursuit_goal is not None:
            break
        # These two sub-cell moves cancel.  They must not erase the evidence
        # of a long mirrored chase, because no new vertical cell was reached.
        env.step(2, 4, chaser_guarded=True)
        env.step(1, 4, chaser_guarded=True)
        assert env.frame <= CHASER_PARALLEL_STREAK_FRAMES * 2

    assert env.frame > CHASER_PARALLEL_STREAK_FRAMES
    assert env.chaser_pursuit_goal is not None


def test_v24_observation_exposes_normalized_boundary_pressure():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src import sensors
    from src.maze import Maze

    cols, rows = 40, 12
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (15, 2), (15, 10)))
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES // 2):
        env.step(4, 4, chaser_guarded=True)

    assert env.sense("chaser")[-1] == 0.5
    assert env.sense("runner")[-1] == 0.5
    assert len(env.sense(
        "runner",
        sensor_version=sensors.GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
    )) == 19


def test_v23_chaser_and_runner_observations_keep_pressure_at_index_19():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src import sensors
    from src.maze import Maze

    cols, rows = 40, 20
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(
        Maze(cols, rows, grid, (8, 8), (15, 10)),
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    for _ in range(CHASER_PARALLEL_STREAK_FRAMES // 2):
        env.step(4, 4, chaser_guarded=True)

    chaser = env.sense(
        "chaser",
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    runner = env.sense(
        "runner",
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )

    assert len(chaser) == len(runner) == 20
    assert chaser[19] == runner[19] == 0.5


def test_mixed_v23_v24_parallel_event_uses_the_chaser_version():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src import sensors
    from src.maze import Maze

    cols, rows = 40, 20
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    mirror_maze = Maze(cols, rows, grid, (8, 8), (15, 10))
    half_window = CHASER_PARALLEL_STREAK_FRAMES // 2

    v24_chaser = GameEnv(mirror_maze)
    v24_chaser.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )
    v24_chaser.sense(
        "runner",
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    for _ in range(half_window):
        v24_chaser.step(4, 4, chaser_guarded=True)

    v23_chaser = GameEnv(mirror_maze)
    v23_chaser.sense(
        "chaser",
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    v23_chaser.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )
    for _ in range(half_window):
        v23_chaser.step(4, 4, chaser_guarded=True)

    assert v24_chaser.chaser_parallel_streak == 0
    assert v24_chaser.sense(
        "runner",
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )[19] == 0.0
    assert v23_chaser.chaser_parallel_streak == half_window
    assert v23_chaser.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[19] == 0.5


def test_v24_separate_boundary_mirror_bursts_do_not_accumulate():
    from config.game_config import CHASER_PARALLEL_STREAK_FRAMES
    from src.maze import Maze

    cols, rows = 40, 12
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (15, 2), (15, 10)))

    for _ in range(CHASER_PARALLEL_STREAK_FRAMES - 5):
        env.step(4, 4, chaser_guarded=True)
    assert env.chaser_parallel_streak == CHASER_PARALLEL_STREAK_FRAMES - 5

    env.step(3, 4, chaser_guarded=True)
    assert env.chaser_parallel_streak == 0
    for _ in range(5):
        env.step(4, 4, chaser_guarded=True)
    assert env.chaser_pursuit_goal is None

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


def test_v23_runner_keeps_425_speed_and_nonstationary_action_contract():
    from src import sensors
    from src.maze import Maze

    cols, rows = 12, 10
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(
        Maze(cols, rows, grid, (2, 4), (7, 5)),
        sensor_version=sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )
    before_y = env.runner.y

    env.step(0, 1)

    assert RUNNER_SPEED == 4.25
    assert env.runner.y == before_y - RUNNER_SPEED
    assert not sensors.allows_stationary_action(
        sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    )


def test_v16_runner_keeps_legacy_speed_across_reset():
    from src import sensors

    env = GameEnv(
        maze,
        sensor_version=sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    )
    before_y = env.runner.y

    env.step(0, 1)

    assert env.runner.y == before_y - LEGACY_RUNNER_SPEED
    assert env.sensor_versions == {
        "chaser": sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
        "runner": sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    }

    env.reset()

    assert env.sensor_versions == {
        "chaser": sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
        "runner": sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    }


def test_current_runner_settles_on_center_before_terminal_wall():
    from src.maze import Maze

    cols, rows = 9, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (2, 2), (4, 5)))
    _center_x, center_y = cell_center(4, 5)
    env.runner.y = center_y - 1.0
    env.last_actions["runner"] = 2

    assert 2 in env.legal_actions("runner")
    env.step(0, 2)

    assert env.runner.y == center_y


def test_v17_runner_keeps_pre_terminal_wall_behavior_and_speed():
    from src import sensors
    from src.maze import Maze

    cols, rows = 9, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(
        Maze(cols, rows, grid, (2, 2), (4, 5)),
        sensor_version=sensors.INNER_FRONTIER_SENSOR_VERSION,
    )
    _center_x, center_y = cell_center(4, 5)
    env.runner.y = center_y - 1.0
    env.last_actions["runner"] = 2

    assert 2 not in env.legal_actions("runner")
    env.step(0, 2)

    assert env.runner.y == center_y - 1.0
    assert RUNNER_SPEED == 4.25


def test_current_runner_keeps_full_speed_toward_open_cell_center():
    from src.maze import Maze

    cols, rows = 9, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    grid[3][3] = "#"
    grid[3][5] = "#"
    env = GameEnv(Maze(cols, rows, grid, (2, 2), (4, 3)))
    _center_x, center_y = cell_center(4, 3)
    env.runner.y = center_y - 1.0
    env.last_actions["runner"] = 2

    env.step(0, 2)

    assert env.runner.y == center_y - 1.0 + RUNNER_SPEED


def test_v19_and_current_runner_settle_on_junction_center_before_crossing():
    from src import sensors
    from src.maze import Maze

    cols, rows = 9, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    center_x, center_y = cell_center(4, 3)
    for sensor_version in (
            sensors.CURRENT_SENSOR_VERSION,
            sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
            ):
        env = GameEnv(
            Maze(cols, rows, grid, (2, 2), (4, 3)),
            sensor_version=sensor_version,
        )
        env.runner.x = center_x - 1.0
        env.runner.y = center_y
        env.last_actions["runner"] = 4

        env.step(0, 4)

        assert env.runner.x == center_x
        assert env.runner.y == center_y


def test_v18_runner_keeps_pre_junction_alignment_behavior():
    from src import sensors
    from src.maze import Maze

    cols, rows = 9, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(
        Maze(cols, rows, grid, (2, 2), (4, 3)),
        sensor_version=sensors.SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
    )
    center_x, center_y = cell_center(4, 3)
    env.runner.x = center_x - 1.0
    env.runner.y = center_y
    env.last_actions["runner"] = 4

    env.step(0, 4)

    assert env.runner.x == center_x - 1.0 + RUNNER_SPEED
    assert env.runner.y == center_y

def test_v17_and_current_runner_replan_use_inner_frontier(monkeypatch):
    from src import sensors

    calls = []

    def fake_target(runner, _chaser, _maze, **kwargs):
        calls.append(kwargs["avoid_first_step"])
        return runner

    monkeypatch.setattr(sensors, "runner_tactical_target", fake_target)
    current = GameEnv(maze)
    current.runner_tactical_goal = maze.runner_start_cell
    current.previous_center_cells["runner"] = (2, 2)
    current.navigation_goal_cell("runner")

    v17 = GameEnv(
        maze,
        sensor_version=sensors.INNER_FRONTIER_SENSOR_VERSION,
    )
    v17.runner_tactical_goal = maze.runner_start_cell
    v17.previous_center_cells["runner"] = (2, 2)
    v17.navigation_goal_cell("runner")

    legacy = GameEnv(
        maze,
        sensor_version=sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    )
    legacy.runner_tactical_goal = maze.runner_start_cell
    legacy.previous_center_cells["runner"] = (2, 2)
    legacy.navigation_goal_cell("runner")

    assert calls == [(2, 2), (2, 2), None]


def test_action_history_and_current_traversal_record_final_action_and_reset():
    from src import sensors

    env = GameEnv(maze)
    env.step(
        4,
        0,
        chaser_requested_action=1,
        chaser_guarded=True,
    )

    assert env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[11:15] == [0.0, 0.0, 0.0, 1.0]
    assert env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[15:19] == [0.0, 0.0, 0.0, 1.0]
    assert env.sense(
        "chaser", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
    )[11:15] == [0.0, 0.0, 0.0, 1.0]

    env.reset()

    assert env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[11:19] == [0.0] * 8
    assert env.sense(
        "chaser", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
    )[11:15] == [0.0, 0.0, 0.0, 0.0]


def test_current_adds_final_action_state_without_changing_v15_observation():
    from src import sensors

    env = GameEnv(maze)

    def assert_contract() -> None:
        current = env.sense(
            "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
        )
        old_v15 = env.sense(
            "chaser",
            sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
        )
        final_action = env.navigation_snapshot("chaser")["final_action"]

        assert current[:15] == old_v15
        assert current[15:19] == [
            1.0 if final_action == action else 0.0
            for action in (1, 2, 3, 4)
        ]
        # NavigationGuard uses the role's selected version on the next step.
        env.sense("chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION)

    assert_contract()
    env.step(4, 0, chaser_requested_action=4, chaser_guarded=True)
    assert_contract()
    env.step(3, 0, chaser_requested_action=3, chaser_guarded=True)
    assert_contract()
    for _ in range(8):
        env.step(
            4,
            0,
            chaser_requested_action=1,
            chaser_attempted_wall=True,
            chaser_guarded=True,
        )
        assert_contract()

    assert env.navigation_snapshot("chaser")["recovery_triggers"] == 1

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


def test_v10_and_v11_recenter_but_v9_keeps_strict_wall_neighbor_rule():
    from src import sensors
    from src.maze import Maze

    cols, rows = 10, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    grid[3][1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (2, 3), (7, 3)))
    env.chaser.x += 4.0

    assert env.chaser.can_move(-CHASER_SPEED, 0.0, env.maze)
    assert 3 in env.legal_actions("chaser")
    assert 3 in env.legal_actions(
        "chaser",
        sensor_version=sensors.CENTER_AWARE_EXIT_SENSOR_VERSION,
    )
    assert 3 not in env.legal_actions(
        "chaser",
        sensor_version=sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION,
    )
    assert 3 in env.legal_actions(
        "chaser",
        sensor_version=sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    )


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
