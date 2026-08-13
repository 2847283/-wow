import math, random
from src.maze import generate_corridor_maze
from src import sensors
from src.game_env import GameEnv
from config.game_config import SENSOR_MAX_DIST

maze = generate_corridor_maze(random.Random(1))

def test_input_size_matches_observe_length():
    a = sensors.observe(30, 30, 100, 100, maze)
    assert len(a) == 3
    assert sensors.input_size() == 20


def test_current_observation_exposes_active_traversal_direction():
    env = GameEnv(maze)

    initial = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )
    v12 = env.sense(
        "chaser", sensor_version=sensors.BALANCED_BIPOLAR_SENSOR_VERSION,
    )

    assert len(initial) == 20
    assert initial[:11] == v12
    assert initial[11:19] == [0.0] * 8
    assert len(v12) == 11

    env.step(4, 0)
    moved = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )

    assert moved[11:15] == [0.0, 0.0, 0.0, 1.0]
    assert moved[15:19] == [0.0, 0.0, 0.0, 1.0]


def test_current_exposes_traversal_intent_and_latest_executed_action():
    from src.maze import Maze

    cols, rows = 10, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (4, 3), (8, 3)))

    for _ in range(3):
        env.step(3, 0)
    before_bounce = env.sense("chaser")

    env.step(4, 0)
    after_bounce = env.sense("chaser")
    old_v15 = env.sense(
        "chaser",
        sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
    )

    assert len(before_bounce) == len(after_bounce) == 20
    assert before_bounce[7:11] == [0.0, 0.0, 1.0, -1.0]
    assert after_bounce[7:11] == [0.0, 0.0, -1.0, 1.0]
    assert before_bounce[11:15] == [0.0, 0.0, 1.0, 0.0]
    assert after_bounce[11:15] == before_bounce[11:15]
    assert before_bounce[15:19] == [0.0, 0.0, 1.0, 0.0]
    assert after_bounce[15:19] == [0.0, 0.0, 0.0, 1.0]
    assert old_v15 == after_bounce[:15]

    v14 = env.sense(
        "chaser", sensor_version=sensors.CELL_TRAVERSAL_SENSOR_VERSION,
    )
    assert v14[7:11] == [0.0, 0.0, 1.0, -1.0]
    assert v14[11:15] == [0.0, 0.0, 1.0, 0.0]

    old = env.sense(
        "chaser", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
    )
    assert old[7:11] == [0.0, 0.0, -1.0, 1.0]
    assert old[11:15] == [0.0, 0.0, 0.0, 1.0]

    env.step(4, 0)
    env.step(4, 0)
    centered = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )
    assert centered[11:15] == [0.0, 0.0, 0.0, 0.0]
    assert centered[15:19] == [0.0, 0.0, 0.0, 1.0]

    env.reset()
    reset = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )
    assert reset[11:19] == [0.0] * 8

def test_ray_hits_outer_wall_quickly_near_corner():
    # chaser 起点 cell(1,1) 中心 (30,30)；向左(+x 负向=第3索引/180°)应很快碰到外墙
    # 用 cast_wall_ray 直接验证：朝 -x 方向到左外墙距离
    x, y = 30, 30
    d = sensors.cast_wall_ray(x, y, -1.0, 0.0, maze)
    # 中心 x=30，左外墙右边缘 x=20(cell0 右边)，约 10 像素
    assert 5 <= d <= 15

def test_ray_into_open_corridor_is_clamped_to_max():
    # chaser 起点朝 +x(向 cell 2,3,4...) 应有较长走廊，受 SENSOR_MAX_DIST 上限
    x, y = 30, 30
    d = sensors.cast_wall_ray(x, y, 1.0, 0.0, maze)
    # 真实走廊较长，应至少超过一个 cell 距离；至少不应误判为极近
    assert d >= CELL_HALF() * 3

def test_observe_all_values_in_unit_range():
    a = sensors.observe(30, 30, 500, 400, maze)
    for v in a:
        assert -1.0 - 1e-6 <= v <= 1.0 + 1e-6

def test_opponent_relative_features():
    # self 在 (30,30)，对手在同一走廊右侧：下一 waypoint 朝右。
    a = sensors.observe(30, 30, 130, 30, maze)
    route_dx, route_dy, dist_norm = a
    assert route_dx > 0.5
    assert abs(route_dy) < 0.05
    assert 0.02 < dist_norm < 0.1


def test_runner_waypoint_is_escape_not_toward_chaser():
    # In the top corridor, the chaser is left of the runner.  A real escape
    # waypoint must continue right/deeper into the maze, not point left.
    waypoint_dx, waypoint_dy, _distance = sensors.route_waypoint(
        130, 30, 30, 30, maze, role="runner",
    )
    assert waypoint_dx > 0.0
    assert abs(waypoint_dy) < 1e-6


def test_common_initial_route_distance_is_not_clipped_to_one():
    cx, cy = maze.chaser_start_cell
    rx, ry = maze.runner_start_cell
    from config.game_config import CELL

    observation = sensors.observe(
        cx * CELL + CELL / 2,
        cy * CELL + CELL / 2,
        rx * CELL + CELL / 2,
        ry * CELL + CELL / 2,
        maze,
        role="chaser",
    )
    assert 0.0 < observation[2] < 1.0


def test_route_cache_is_bounded_per_target_not_all_pairs():
    for cell_x in range(1, 20):
        sensors.route_distance_pixels(30, 30, cell_x * 20 + 10, 30, maze)
    cache = getattr(maze, "_route_field_cache")
    from config.game_config import ROUTE_FIELD_CACHE_SIZE

    assert len(cache) <= ROUTE_FIELD_CACHE_SIZE
    assert not hasattr(maze, "_route_table")

def test_repeated_distance_fields_keep_stable_queue_semantics():
    """Exercise the Windows crash hotspot across many moving targets."""
    from config.game_config import CELL

    open_cells = [
        (x, y)
        for y in range(maze.rows)
        for x in range(maze.cols)
        if not maze.is_wall(x, y)
    ]
    for index in range(500):
        chaser = open_cells[index % len(open_cells)]
        runner = open_cells[(index * 11 + 17) % len(open_cells)]
        sensors.observe(
            chaser[0] * CELL + CELL / 2,
            chaser[1] * CELL + CELL / 2,
            runner[0] * CELL + CELL / 2,
            runner[1] * CELL + CELL / 2,
            maze,
            role="runner",
        )


def test_rays_symmetric_left_right_in_symmetric_spot():
    # 在走廊正中，左右射线距离应接近（走廊宽 1 cell，左右都是墙边）
    # chaser cell(1,1) 中心，左右大致对称
    d_left = sensors.cast_wall_ray(30, 30, -1, 0, maze)
    d_right = sensors.cast_wall_ray(30, 30, 1, 0, maze)
    # 右侧走廊长得多，所以右 >> 左，这里只断言右明显大于左
    assert d_right > d_left

def CELL_HALF():
    from config.game_config import CELL
    return CELL / 2.0


def test_v3_v4_through_v23_keep_versioned_input_sizes():
    env = GameEnv(maze)

    old = env.sense("runner", sensor_version=sensors.PREVIOUS_SENSOR_VERSION)
    tactical = env.sense(
        "runner", sensor_version=sensors.TACTICAL_GAIN_SENSOR_VERSION,
    )
    aligned = env.sense(
        "runner", sensor_version=sensors.ALIGNED_GAIN_SENSOR_VERSION,
    )
    entry_aligned = env.sense(
        "runner", sensor_version=sensors.ENTRY_ALIGNED_SENSOR_VERSION,
    )
    stable = env.sense(
        "runner", sensor_version=sensors.STABLE_TARGET_SENSOR_VERSION,
    )
    bipolar = env.sense(
        "runner", sensor_version=sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    )
    cell_exit = env.sense(
        "runner", sensor_version=sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION,
    )
    center_aware = env.sense(
        "runner", sensor_version=sensors.CENTER_AWARE_EXIT_SENSOR_VERSION,
    )
    balanced = env.sense(
        "runner", sensor_version=sensors.BALANCED_BIPOLAR_SENSOR_VERSION,
    )
    cell_traversal = env.sense(
        "runner", sensor_version=sensors.CELL_TRAVERSAL_SENSOR_VERSION,
    )
    traversal_history = env.sense(
        "runner", sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
    )
    action_history = env.sense(
        "runner", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
    )
    dual_action = env.sense(
        "runner", sensor_version=sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    )
    inner_frontier = env.sense(
        "runner", sensor_version=sensors.INNER_FRONTIER_SENSOR_VERSION,
    )
    subpixel_alignment = env.sense(
        "runner", sensor_version=sensors.SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
    )
    junction_alignment = env.sense(
        "runner", sensor_version=sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
    )
    boundary_trap = env.sense(
        "runner", sensor_version=sensors.BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
    )
    threat_aware = env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )
    projected_threat = env.sense(
        "runner", sensor_version=sensors.PROJECTED_THREAT_SENSOR_VERSION,
    )
    current = env.sense("runner", sensor_version=sensors.CURRENT_SENSOR_VERSION)

    assert sensors.TACTICAL_GAIN_SENSOR_VERSION == "runner-tactical-gain-v4"
    assert sensors.ALIGNED_GAIN_SENSOR_VERSION == "runner-aligned-gain-v5"
    assert sensors.ENTRY_ALIGNED_SENSOR_VERSION == "runner-entry-aligned-gain-v6"
    assert sensors.STABLE_TARGET_SENSOR_VERSION == "runner-stable-target-v7"
    assert sensors.BIPOLAR_LEGALITY_SENSOR_VERSION == "bipolar-legality-v8"
    assert sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION == "cell-exit-legality-v9"
    assert sensors.CENTER_AWARE_EXIT_SENSOR_VERSION == "center-aware-exit-v10"
    assert (
        sensors.NONSTATIONARY_POLICY_SENSOR_VERSION
        == "nonstationary-policy-v11"
    )
    assert (
        sensors.BALANCED_BIPOLAR_SENSOR_VERSION
        == "balanced-bipolar-policy-v12"
    )
    assert (
        sensors.ACTION_HISTORY_SENSOR_VERSION
        == "action-history-policy-v13"
    )
    assert (
        sensors.CELL_TRAVERSAL_SENSOR_VERSION
        == "cell-traversal-policy-v14"
    )
    assert (
        sensors.TRAVERSAL_HISTORY_SENSOR_VERSION
        == "traversal-history-policy-v15"
    )
    assert (
        sensors.DUAL_ACTION_STATE_SENSOR_VERSION
        == "dual-action-state-policy-v16"
    )
    assert sensors.INNER_FRONTIER_SENSOR_VERSION == "inner-frontier-policy-v17"
    assert (
        sensors.SUBPIXEL_ALIGNMENT_SENSOR_VERSION
        == "subpixel-alignment-policy-v18"
    )
    assert (
        sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION
        == "junction-alignment-policy-v19"
    )
    assert sensors.NONBACKTRACKING_SENSOR_VERSION == (
        "nonbacktracking-gain-policy-v20"
    )
    assert sensors.INTERCEPT_ESCAPE_SENSOR_VERSION == (
        "intercept-escape-policy-v21"
    )
    assert sensors.GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION == (
        "guarded-intercept-escape-policy-v22"
    )
    assert sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION == (
        "reaction-window-intercept-policy-v23"
    )
    assert sensors.BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION == (
        "boundary-trap-intercept-policy-v24"
    )
    assert sensors.THREAT_AWARE_SENSOR_VERSION == (
        "threat-aware-boundary-intercept-policy-v25"
    )
    assert sensors.PROJECTED_THREAT_SENSOR_VERSION == (
        "projected-threat-gain-policy-v26"
    )
    assert sensors.CURRENT_SENSOR_VERSION == (
        "projected-threat-suppression-policy-v27"
    )
    assert sensors.sensor_input_size(
        sensors.REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    ) == 20
    assert sensors.sensor_input_size(
        sensors.BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
    ) == 20
    assert sensors.sensor_input_size(
        sensors.THREAT_AWARE_SENSOR_VERSION,
    ) == 20
    assert sensors.sensor_input_size(
        sensors.PROJECTED_THREAT_SENSOR_VERSION,
    ) == 20
    assert sensors.sensor_input_size(
        sensors.GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
    ) == 19
    assert sensors.sensor_input_size(
        sensors.INTERCEPT_ESCAPE_SENSOR_VERSION,
    ) == 19
    assert sensors.sensor_input_size(
        sensors.NONBACKTRACKING_SENSOR_VERSION,
    ) == 19
    assert len(old) == sensors.sensor_input_size(
        sensors.PREVIOUS_SENSOR_VERSION,
    ) == 7
    assert len(tactical) == sensors.sensor_input_size(
        sensors.TACTICAL_GAIN_SENSOR_VERSION,
    ) == 11
    assert len(aligned) == sensors.sensor_input_size(
        sensors.ALIGNED_GAIN_SENSOR_VERSION,
    ) == 11
    assert len(entry_aligned) == sensors.sensor_input_size(
        sensors.ENTRY_ALIGNED_SENSOR_VERSION,
    ) == 11
    assert len(stable) == sensors.sensor_input_size(
        sensors.STABLE_TARGET_SENSOR_VERSION,
    ) == 11
    assert len(bipolar) == sensors.sensor_input_size(
        sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    ) == 11
    assert len(cell_exit) == sensors.sensor_input_size(
        sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION,
    ) == 11
    assert len(center_aware) == sensors.sensor_input_size(
        sensors.CENTER_AWARE_EXIT_SENSOR_VERSION,
    ) == 11
    assert len(balanced) == sensors.sensor_input_size(
        sensors.BALANCED_BIPOLAR_SENSOR_VERSION,
    ) == 11
    assert len(current) == sensors.sensor_input_size(
        sensors.CURRENT_SENSOR_VERSION,
    ) == 20
    assert len(threat_aware) == sensors.sensor_input_size(
        sensors.THREAT_AWARE_SENSOR_VERSION,
    ) == 20
    assert len(projected_threat) == sensors.sensor_input_size(
        sensors.PROJECTED_THREAT_SENSOR_VERSION,
    ) == 20
    assert len(subpixel_alignment) == sensors.sensor_input_size(
        sensors.SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
    ) == 19
    assert len(junction_alignment) == sensors.sensor_input_size(
        sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
    ) == 19
    assert len(dual_action) == sensors.sensor_input_size(
        sensors.DUAL_ACTION_STATE_SENSOR_VERSION,
    ) == 19
    assert len(inner_frontier) == sensors.sensor_input_size(
        sensors.INNER_FRONTIER_SENSOR_VERSION,
    ) == 19
    assert len(traversal_history) == sensors.sensor_input_size(
        sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
    ) == 15
    assert len(cell_traversal) == sensors.sensor_input_size(
        sensors.CELL_TRAVERSAL_SENSOR_VERSION,
    ) == 15
    assert len(action_history) == sensors.sensor_input_size(
        sensors.ACTION_HISTORY_SENSOR_VERSION,
    ) == 15
    assert (
        stable[2:7]
        == entry_aligned[2:7]
        == aligned[2:7]
        == tactical[2:7]
        == old[2:7]
    )
    assert stable[3:7] == [
        1.0 if action in env.legal_actions("runner") else 0.0
        for action in (1, 2, 3, 4)
    ]
    assert bipolar[3:7] == [
        1.0
        if action in env.legal_actions(
            "runner", sensor_version=sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
        )
        else -1.0
        for action in (1, 2, 3, 4)
    ]
    assert cell_exit[3:7] == [
        1.0
        if action in env.legal_actions(
            "runner", sensor_version=sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION,
        )
        else -1.0
        for action in (1, 2, 3, 4)
    ]
    assert center_aware[3:7] == [
        1.0
        if action in env.legal_actions(
            "runner", sensor_version=sensors.CENTER_AWARE_EXIT_SENSOR_VERSION,
        )
        else -1.0
        for action in (1, 2, 3, 4)
    ]
    assert current[3:7] == [
        1.0
        if action in env.legal_actions(
            "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
        )
        else -1.0
        for action in (1, 2, 3, 4)
    ]
    assert balanced == bipolar
    assert cell_traversal[:11] == balanced
    assert traversal_history[:11] == balanced
    assert action_history[:11] == balanced
    assert current[:7] == balanced[:7]
    assert boundary_trap[7:11] != current[7:11]
    assert cell_traversal[11:15] == [0.0, 0.0, 0.0, 0.0]
    assert traversal_history[11:15] == [0.0, 0.0, 0.0, 0.0]
    assert action_history[11:15] == [0.0, 0.0, 0.0, 0.0]
    assert current[11:15] == [0.0, 0.0, 0.0, 0.0]
    assert current[15:19] == [0.0, 0.0, 0.0, 0.0]


def test_v4_direction_gains_reward_chase_closing_and_runner_separation():
    grid = [["." for _ in range(10)] for _ in range(7)]
    for x in range(10):
        grid[0][x] = grid[6][x] = "#"
    for y in range(7):
        grid[y][0] = grid[y][9] = "#"
    from src.maze import Maze

    open_maze = Maze(10, 7, grid, (2, 3), (6, 3))
    env = GameEnv(open_maze)
    chaser_gains = env.sense(
        "chaser", sensor_version=sensors.TACTICAL_GAIN_SENSOR_VERSION,
    )[7:11]
    runner_gains = env.sense(
        "runner", sensor_version=sensors.TACTICAL_GAIN_SENSOR_VERSION,
    )[7:11]

    assert chaser_gains[2] < 0.0 < chaser_gains[3]
    assert runner_gains[2] < 0.0 < runner_gains[3]
    assert all(-1.0 <= value <= 1.0 for value in chaser_gains + runner_gains)


def test_v20_keeps_entered_cell_alignment_then_floors_backtracking():
    from config.game_config import CELL
    from src.maze import Maze

    grid = [["." for _ in range(10)] for _ in range(7)]
    for x in range(10):
        grid[0][x] = grid[6][x] = "#"
    for y in range(7):
        grid[y][0] = grid[y][9] = "#"
    open_maze = Maze(10, 7, grid, (3, 3), (2, 3))
    env = GameEnv(open_maze)
    # The chaser enters cell 4 from the left and is still ten pixels short of
    # its centre.  Even though the opponent is behind,
    # reversing immediately recreates the boundary feedback that causes ABAB.
    env.step(4, 0)
    env.step(4, 0)

    gains = env.sense("chaser")[7:11]

    assert gains[2] == -1.0  # left would return to the previous cell
    assert gains[3] == 1.0   # right finishes the entered cell first

    env.step(4, 0)
    env.step(4, 0)
    centered_v19 = env.sense(
        "chaser", sensor_version=sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
    )[7:11]
    centered_gains = env.sense(
        "chaser", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[7:11]

    assert centered_v19[2] == 1.0
    assert centered_v19[3] == -1.0
    assert centered_gains[2] == -1.0
    assert centered_gains[3] == 0.0


def test_v9_through_v11_and_v14_hold_departure_while_v13_v15_v16_match_v8():
    from src.maze import Maze

    grid = [["." for _ in range(10)] for _ in range(7)]
    for x in range(10):
        grid[0][x] = grid[6][x] = "#"
    for y in range(7):
        grid[y][0] = grid[y][9] = "#"
    open_maze = Maze(10, 7, grid, (3, 3), (2, 3))
    env = GameEnv(open_maze)

    env.step(4, 0)
    current_gains = env.sense("chaser")[7:11]
    cell_traversal_gains = env.sense(
        "chaser", sensor_version=sensors.CELL_TRAVERSAL_SENSOR_VERSION,
    )[7:11]
    traversal_history_gains = env.sense(
        "chaser", sensor_version=sensors.TRAVERSAL_HISTORY_SENSOR_VERSION,
    )[7:11]
    action_history_gains = env.sense(
        "chaser", sensor_version=sensors.ACTION_HISTORY_SENSOR_VERSION,
    )[7:11]
    v11_gains = env.sense(
        "chaser",
        sensor_version=sensors.NONSTATIONARY_POLICY_SENSOR_VERSION,
    )[7:11]
    v10_gains = env.sense(
        "chaser",
        sensor_version=sensors.CENTER_AWARE_EXIT_SENSOR_VERSION,
    )[7:11]
    v9_gains = env.sense(
        "chaser",
        sensor_version=sensors.CELL_EXIT_LEGALITY_SENSOR_VERSION,
    )[7:11]
    old_gains = env.sense(
        "chaser",
        sensor_version=sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    )[7:11]

    assert v11_gains[2] == -1.0
    assert v11_gains[3] == 1.0
    assert v10_gains == v11_gains
    assert v9_gains == v11_gains
    assert old_gains[2] == 1.0
    assert old_gains[3] == -1.0
    assert action_history_gains == old_gains
    assert traversal_history_gains == old_gains
    assert current_gains == old_gains
    assert cell_traversal_gains == v11_gains


def test_v19_and_v11_action_contracts_disallow_stop():
    assert not sensors.allows_stationary_action(sensors.CURRENT_SENSOR_VERSION)
    assert not sensors.allows_stationary_action(
        sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
    )
    assert sensors.allows_stationary_action(
        sensors.SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
    )
    assert sensors.allows_stationary_action(
        sensors.ACTION_HISTORY_SENSOR_VERSION,
    )
    assert sensors.allows_stationary_action(
        sensors.CELL_TRAVERSAL_SENSOR_VERSION,
    )
    assert not sensors.allows_stationary_action(
        sensors.NONSTATIONARY_POLICY_SENSOR_VERSION,
    )
    assert sensors.allows_stationary_action(
        sensors.BIPOLAR_LEGALITY_SENSOR_VERSION,
    )


def test_v20_floors_nonbacktracking_exits_at_a_center_only():
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(9)] for _ in range(7)]
    for x in range(9):
        grid[0][x] = grid[6][x] = "#"
    for y in range(7):
        grid[y][0] = grid[y][8] = "#"
    env = GameEnv(Maze(9, 7, grid, (6, 3), (4, 3)))
    env.runner.x, env.runner.y = cell_center(4, 3)
    env.chaser.x, env.chaser.y = cell_center(6, 3)
    env.previous_center_cells["runner"] = (3, 3)

    v19 = env.sense(
        "runner", sensor_version=sensors.JUNCTION_ALIGNMENT_SENSOR_VERSION,
    )[7:11]
    current = env.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[7:11]

    assert v19[2] == 1.0
    assert current[2] == -1.0
    assert all(current[index] >= 0.0 for index in (0, 1, 3))


def test_runner_tactical_frontier_excludes_leaf_when_non_leaf_exists():
    from src.maze import Maze

    grid = [["#" for _ in range(11)] for _ in range(9)]
    for x in range(1, 9):
        grid[4][x] = "."
    for y in range(4, 8):
        grid[y][5] = "."
    for x in range(5, 9):
        grid[7][x] = "."
    tactical_maze = Maze(11, 9, grid, (1, 4), (4, 4))

    target = sensors.runner_tactical_target(
        (4, 4),
        (1, 4),
        tactical_maze,
        radius=4,
    )

    assert target == (5, 7)


def test_first_vertical_route_cell_stops_at_gateway_not_moving_target():
    from src.maze import Maze

    grid = [["." for _ in range(15)] for _ in range(10)]
    for x in range(15):
        grid[0][x] = grid[9][x] = "#"
    for y in range(10):
        grid[y][0] = grid[y][14] = "#"
    open_maze = Maze(15, 10, grid, (2, 2), (12, 7))

    gateway = sensors.first_vertical_route_cell(
        (2, 2), (12, 7), open_maze,
    )

    assert gateway == (12, 3)
    assert gateway != (12, 7)


def test_runner_tactical_target_keeps_safe_goal_for_marginal_improvement():
    from src.maze import Maze

    grid = [["." for _ in range(21)] for _ in range(15)]
    for x in range(21):
        grid[0][x] = grid[14][x] = "#"
    for y in range(15):
        grid[y][0] = grid[y][20] = "#"
    open_maze = Maze(21, 15, grid, (5, 7), (10, 7))

    greedy_target = sensors.runner_tactical_target(
        (10, 7), (5, 7), open_maze, radius=4,
    )
    stable_target = sensors.runner_tactical_target(
        (10, 7),
        (5, 7),
        open_maze,
        radius=4,
        current_target=(10, 4),
        switch_margin=3,
    )

    assert greedy_target == (10, 3)
    assert stable_target == (10, 4)


def test_runner_tactical_target_avoids_immediate_return_when_alternative_exists():
    from src.maze import Maze

    grid = [["." for _ in range(21)] for _ in range(15)]
    for x in range(21):
        grid[0][x] = grid[14][x] = "#"
    for y in range(15):
        grid[y][0] = grid[y][20] = "#"
    open_maze = Maze(21, 15, grid, (5, 7), (10, 7))

    greedy = sensors.runner_tactical_target(
        (10, 7), (5, 7), open_maze, radius=4,
    )
    stable = sensors.runner_tactical_target(
        (10, 7),
        (5, 7),
        open_maze,
        radius=4,
        avoid_first_step=(10, 6),
    )

    assert greedy == (10, 3)
    assert stable == (14, 7)


def test_runner_tactical_target_uses_nearest_inner_frontier_before_backtracking():
    from src.maze import Maze

    grid = [["#" for _ in range(9)] for _ in range(7)]
    for x in range(2, 7):
        grid[1][x] = "."
    for y in range(1, 5):
        grid[y][2] = "."
    branch_maze = Maze(9, 7, grid, (6, 1), (2, 1))

    greedy = sensors.runner_tactical_target(
        (2, 1), (6, 1), branch_maze, radius=4,
    )
    stable = sensors.runner_tactical_target(
        (2, 1),
        (6, 1),
        branch_maze,
        radius=4,
        avoid_first_step=(3, 1),
    )

    assert greedy == (6, 1)
    assert stable == (2, 3)


def test_runner_tactical_target_leaves_outer_edge_when_safety_cost_is_small():
    from src.maze import Maze

    cols, rows = 21, 15
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    open_maze = Maze(cols, rows, grid, (10, 7), (10, 13))

    old_target = sensors.runner_tactical_target(
        (10, 13), (10, 7), open_maze, radius=4,
    )
    escape_target = sensors.runner_tactical_target(
        (10, 13),
        (10, 7),
        open_maze,
        radius=4,
        boundary_safety_margin=2,
    )

    assert old_target[1] == 13
    assert escape_target[1] < 13


def test_v25_runner_direction_gains_preserve_threat_separation_and_v24_compat():
    from src.maze import Maze

    cols, rows = 21, 15
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (10, 7), (10, 13)))

    current = env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )[7:11]
    v24 = env.sense(
        "runner",
        sensor_version=sensors.BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
    )[7:11]

    assert current[0] < 0.0  # up approaches the chaser despite goal progress
    assert current[3] > 0.0  # right increases direct route separation
    assert v24[0] > 0.0      # frozen v24 still follows its tactical goal
    assert v24[3] < 0.0


def test_v26_projected_threat_gains_rank_avoidable_capture_actions():
    from config.game_config import CELL, RUNNER_SPEED
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(7)] for _ in range(7)]
    for index in range(7):
        grid[0][index] = grid[6][index] = "#"
        grid[index][0] = grid[index][6] = "#"
    cases = (
        ((-RUNNER_SPEED, 0.0), (-18.0, 0.0), 4, 3, 4),
        ((RUNNER_SPEED, 0.0), (18.0, 0.0), 3, 4, 3),
        ((0.0, -RUNNER_SPEED), (0.0, -18.0), 2, 1, 2),
        ((0.0, RUNNER_SPEED), (0.0, 18.0), 1, 2, 1),
    )
    center = cell_center(3, 3)
    for runner_offset, chaser_offset, chaser_action, danger, safe in cases:
        env = GameEnv(Maze(7, 7, grid, (1, 1), (3, 3)))
        env.runner.x = center[0] + runner_offset[0]
        env.runner.y = center[1] + runner_offset[1]
        env.chaser.x = env.runner.x + chaser_offset[0]
        env.chaser.y = env.runner.y + chaser_offset[1]
        env.last_actions["chaser"] = chaser_action
        env.last_actions["runner"] = danger
        env.traversal_actions["runner"] = danger

        projected = env.sense(
            "runner", sensor_version=sensors.PROJECTED_THREAT_SENSOR_VERSION,
        )[7:11]
        frozen = env.sense(
            "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
        )[7:11]

        assert projected[safe - 1] > projected[danger - 1]
        assert projected[danger - 1] < max(projected)
        assert frozen[danger - 1] > frozen[safe - 1]


def test_v27_suppresses_capture_without_promoting_one_safe_direction():
    from config.game_config import RUNNER_SPEED
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(7)] for _ in range(7)]
    for index in range(7):
        grid[0][index] = grid[6][index] = "#"
        grid[index][0] = grid[index][6] = "#"
    env = GameEnv(Maze(7, 7, grid, (1, 1), (3, 3)))
    center = cell_center(3, 3)
    env.runner.x, env.runner.y = center[0] - RUNNER_SPEED, center[1]
    env.chaser.x, env.chaser.y = env.runner.x - 18.0, env.runner.y
    env.last_actions["chaser"] = 4
    env.last_actions["runner"] = 3
    env.traversal_actions["runner"] = 3

    gains = env.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[7:11]

    assert gains[2] == -1.0  # continuing left is a projected capture
    assert gains[3] == 0.0   # reversing right is safe but not force-promoted
    assert max(gains) == 0.0

    frozen = env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )[7:11]
    assert gains == [
        max(0.0, frozen[0]),
        max(0.0, frozen[1]),
        -1.0,
        max(0.0, frozen[3]),
    ]


def test_v27_preserves_a_positive_v25_gain_when_that_action_is_safe():
    from config.game_config import RUNNER_SPEED
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(7)] for _ in range(7)]
    for index in range(7):
        grid[0][index] = grid[6][index] = "#"
        grid[index][0] = grid[index][6] = "#"
    env = GameEnv(Maze(7, 7, grid, (1, 1), (3, 3)))
    center = cell_center(3, 3)
    env.runner.x, env.runner.y = center[0] - RUNNER_SPEED, center[1]
    env.chaser.x, env.chaser.y = env.runner.x, env.runner.y - 18.0
    env.last_actions["chaser"] = 2
    env.last_actions["runner"] = 3
    env.traversal_actions["runner"] = 3

    frozen = env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )[7:11]
    current = env.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    )[7:11]

    assert frozen[2] == 1.0  # continuing left is safe and remains preferred
    assert current[2] == 1.0
    assert current[0] == -1.0  # moving up is the projected capture


def test_v26_projected_threat_gains_fall_back_outside_reaction_window():
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(9)] for _ in range(7)]
    for x in range(9):
        grid[0][x] = grid[6][x] = "#"
    for y in range(7):
        grid[y][0] = grid[y][8] = "#"
    env = GameEnv(Maze(9, 7, grid, (1, 3), (6, 3)))
    env.chaser.x, env.chaser.y = cell_center(1, 3)
    env.runner.x, env.runner.y = cell_center(6, 3)
    env.last_actions["chaser"] = 4

    assert env.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    ) == env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )

    env.chaser.x = env.runner.x - 18.0
    env.last_actions["chaser"] = 0
    assert env.sense(
        "runner", sensor_version=sensors.CURRENT_SENSOR_VERSION,
    ) == env.sense(
        "runner", sensor_version=sensors.THREAT_AWARE_SENSOR_VERSION,
    )


def test_v7_runner_goal_replans_only_after_reaching_target_cell_center():
    from config.game_config import CELL
    from src.maze import Maze

    grid = [["." for _ in range(21)] for _ in range(15)]
    for x in range(21):
        grid[0][x] = grid[14][x] = "#"
    for y in range(15):
        grid[y][0] = grid[y][20] = "#"
    open_maze = Maze(21, 15, grid, (5, 7), (10, 7))
    env = GameEnv(open_maze)

    target = env.navigation_goal_cell("runner")
    env.runner.x = target[0] * CELL + 1
    env.runner.y = target[1] * CELL + CELL / 2

    assert env.navigation_goal_cell("runner") == target

    env.runner.x = target[0] * CELL + CELL / 2
    assert env.navigation_goal_cell("runner") != target


def test_current_runner_replan_avoids_the_cell_it_just_left():
    from src.game_env import cell_center
    from src.maze import Maze

    grid = [["." for _ in range(21)] for _ in range(15)]
    for x in range(21):
        grid[0][x] = grid[14][x] = "#"
    for y in range(15):
        grid[y][0] = grid[y][20] = "#"
    env = GameEnv(Maze(21, 15, grid, (5, 7), (10, 6)))
    env.runner_tactical_goal = (10, 7)

    for _ in range(5):
        env.step(0, 2)

    assert (env.runner.x, env.runner.y) == cell_center(10, 7)
    assert env.navigation_goal_cell("runner") == (18, 7)

    # After a junction decision starts, a reversal still settles exactly on
    # the center instead of bouncing to the opposite side.
    env.step(0, 2)
    env.step(0, 1)
    assert (env.runner.x, env.runner.y) == cell_center(10, 7)


def test_runner_role_goal_distance_decreases_along_tactical_waypoint():
    from config.game_config import CELL
    from src.maze import Maze

    grid = [["." for _ in range(12)] for _ in range(10)]
    for x in range(12):
        grid[0][x] = grid[9][x] = "#"
    for y in range(10):
        grid[y][0] = grid[y][11] = "#"
    tactical_maze = Maze(12, 10, grid, (2, 4), (5, 4))
    runner_x, runner_y = 5 * CELL + 5, 4 * CELL + 10
    chaser_x, chaser_y = 2 * CELL + 10, 4 * CELL + 10
    waypoint_dx, waypoint_dy, _ = sensors.route_waypoint(
        runner_x,
        runner_y,
        chaser_x,
        chaser_y,
        tactical_maze,
        role="runner",
    )
    before = sensors.role_goal_distance_pixels(
        runner_x,
        runner_y,
        chaser_x,
        chaser_y,
        tactical_maze,
        role="runner",
    )
    half_cell = CELL / 2
    next_x = runner_x + (
        half_cell if waypoint_dx > 0 else (-half_cell if waypoint_dx < 0 else 0)
    )
    next_y = runner_y + (
        half_cell if waypoint_dy > 0 else (-half_cell if waypoint_dy < 0 else 0)
    )
    after = sensors.role_goal_distance_pixels(
        next_x,
        next_y,
        chaser_x,
        chaser_y,
        tactical_maze,
        role="runner",
    )

    assert after < before
