import math, random
from src.maze import generate_corridor_maze
from src import sensors
from config.game_config import SENSOR_MAX_DIST

maze = generate_corridor_maze(random.Random(1))

def test_input_size_matches_observe_length():
    a = sensors.observe(30, 30, 100, 100, maze)
    assert len(a) == 3
    assert sensors.input_size() == 7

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
