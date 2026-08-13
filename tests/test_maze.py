import random
from src.maze import (
    Maze,
    _reachable_distances,
    comfortable_component,
    generate_corridor_maze,
    generate_rooms_maze,
    generate_varied_maze,
    has_comfortable_route,
    make_maze_set,
    validate_explicit_doors,
    with_random_starts,
)

def test_maze_dimensions():
    rng = random.Random(1)
    m = generate_corridor_maze(rng)
    assert m.cols == 40 and m.rows == 30

def test_boundary_is_wall():
    rng = random.Random(1)
    m = generate_corridor_maze(rng)
    assert m.is_wall(0, 0) is True
    assert m.is_wall(39, 29) is True
    assert m.is_wall(0, 15) is True
    assert m.is_wall(39, 15) is True

def test_starts_at_fixed_corners():
    rng = random.Random(1)
    m = generate_corridor_maze(rng)
    assert m.chaser_start_cell == (1, 1)
    assert m.runner_start_cell == (38, 28)

def test_starts_not_wall():
    rng = random.Random(1)
    m = generate_corridor_maze(rng)
    cx, cy = m.chaser_start_cell
    rx, ry = m.runner_start_cell
    assert m.is_wall(cx, cy) is False
    assert m.is_wall(rx, ry) is False

def test_pixel_to_cell():
    rng = random.Random(1)
    m = generate_corridor_maze(rng)
    assert m.pixel_to_cell(5, 5) == (0, 0)
    assert m.pixel_to_cell(25, 45) == (1, 2)

def test_maze_is_connected():
    """C 到 R 必须连通（生成器内部已校验，这里再独立验证）。"""
    from collections import deque
    rng = random.Random(7)
    for _ in range(20):  # 多个种子都要连通
        m = generate_corridor_maze(rng)
        start, end = m.chaser_start_cell, m.runner_start_cell
        seen = {start}; q = deque([start])
        ok = False
        while q:
            x, y = q.popleft()
            if (x, y) == end:
                ok = True; break
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
                nx, ny = x+dx, y+dy
                if 0 <= nx < m.cols and 0 <= ny < m.rows and (nx,ny) not in seen and not m.is_wall(nx,ny):
                    seen.add((nx,ny)); q.append((nx,ny))
        assert ok, "生成的迷宫不连通"

def test_same_seed_same_maze():
    m1 = generate_corridor_maze(random.Random(123))
    m2 = generate_corridor_maze(random.Random(123))
    assert m1.grid == m2.grid

def test_make_maze_set_count():
    mazes = make_maze_set(3, seed=999)
    assert len(mazes) == 3
    # 三个迷宫布局应有差异（不完全相同）
    grids = [m.grid for m in mazes]
    assert not (grids[0] == grids[1] == grids[2])


def test_comfortable_component_removes_opposite_wall_pinch():
    grid = [list("#######") for _ in range(7)]
    for y in (2, 3, 4):
        for x in (1, 2, 4, 5):
            grid[y][x] = "."
    grid[3][3] = "."
    start, target = (1, 3), (5, 3)

    assert target in _reachable_distances(grid, start)
    assert target not in comfortable_component(grid, start)


def test_corridor_and_room_explicit_doors_are_two_cells_and_non_overlapping():
    for seed in range(20):
        corridor = generate_corridor_maze(random.Random(seed))
        rooms = generate_rooms_maze(random.Random(seed))
        assert validate_explicit_doors(corridor)
        assert validate_explicit_doors(rooms)
        assert all(door.length >= 2 for door in corridor.explicit_doors)
        assert all(door.length >= 2 for door in rooms.explicit_doors)

        comb_columns = sorted({
            door.fixed
            for door in corridor.explicit_doors
            if door.orientation == "vertical"
        })
        assert all(
            right - left >= 3
            for left, right in zip(comb_columns, comb_columns[1:])
        )

        grouped = {}
        for door in rooms.explicit_doors:
            grouped.setdefault((door.orientation, door.fixed), []).append(door)
        for doors in grouped.values():
            intervals = sorted((door.start, door.start + door.length) for door in doors)
            assert all(
                left_end <= right_start
                for (_left_start, left_end), (right_start, _right_end)
                in zip(intervals, intervals[1:])
            )


def test_all_kinds_scan_200_seeds_with_comfortable_random_starts():
    for kind in ("corridor", "rooms", "sparse"):
        for seed in range(200):
            rng = random.Random(seed)
            maze = generate_varied_maze(rng, kind)
            assert has_comfortable_route(
                maze.grid,
                maze.chaser_start_cell,
                maze.runner_start_cell,
            )

            randomized = with_random_starts(maze, rng, minimum_distance=12)
            component = comfortable_component(
                randomized.grid,
                randomized.chaser_start_cell,
            )
            assert randomized.runner_start_cell in component
            assert not randomized.is_wall(*randomized.chaser_start_cell)
            assert not randomized.is_wall(*randomized.runner_start_cell)
            assert validate_explicit_doors(randomized)
