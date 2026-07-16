import random
from collections import deque
from dataclasses import dataclass
from config.game_config import COLS, ROWS, CELL

@dataclass
class Maze:
    cols: int
    rows: int
    grid: list[list[str]]            # grid[y][x]
    chaser_start_cell: tuple[int, int]
    runner_start_cell: tuple[int, int]
    kind: str = "corridor"
    variant: str = "base"

    def is_wall(self, cx: int, cy: int) -> bool:
        if cx < 0 or cy < 0 or cx >= self.cols or cy >= self.rows:
            return True
        return self.grid[cy][cx] == "#"

    def pixel_to_cell(self, px: int, py: int) -> tuple[int, int]:
        return px // CELL, py // CELL

    def __getstate__(self):
        """Do not persist runtime route/render caches inside checkpoints."""
        return {
            key: value
            for key, value in self.__dict__.items()
            if not key.startswith("_")
        }


def _is_connected(grid) -> bool:
    """BFS 从 (1,1) 到 (COLS-2, ROWS-2)。"""
    start, end = (1, 1), (COLS-2, ROWS-2)
    seen = {start}; q = deque([start])
    while q:
        x, y = q.popleft()
        if (x, y) == end:
            return True
        for dx, dy in ((1,0),(-1,0),(0,1),(0,-1)):
            nx, ny = x+dx, y+dy
            if 0 <= nx < COLS and 0 <= ny < ROWS and (nx,ny) not in seen and grid[ny][nx] != "#":
                seen.add((nx, ny)); q.append((nx, ny))
    return False


def generate_corridor_maze(rng: random.Random) -> Maze:
    """生成一个走廊型迷宫：2 道横墙（开口左右交错）+ 每带若干梳齿竖墙（留缺口）。
    保证 C(1,1) 到 R(COLS-2,ROWS-2) 连通，最多重试 100 次。"""
    for _attempt in range(100):
        grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
        # 外墙
        for x in range(COLS):
            grid[0][x] = "#"; grid[ROWS-1][x] = "#"
        for y in range(ROWS):
            grid[y][0] = "#"; grid[y][COLS-1] = "#"

        band_rows = [1, 10, 20, 29]  # 上带 1-9, 中带 10-19, 下带 20-28
        # 第一道横墙 row 9，开口在右侧（col 30~37）
        gap1 = rng.randint(30, 37)
        for x in range(1, gap1):
            grid[9][x] = "#"
        # 第二道横墙 row 19，开口在左侧（col 2~7）
        gap2 = rng.randint(2, 7)
        for x in range(gap2, COLS-1):
            grid[19][x] = "#"

        # 上带：1~2 道竖墙（col 8~14 范围），每道留顶部缺口
        for col in rng.sample(range(8, 15), k=rng.randint(1, 2)):
            gap_row = rng.randint(1, 3)
            for y in range(1, 9):
                if y != gap_row:
                    grid[y][col] = "#"
        # 中带：1~2 道竖墙（col 25~33），每道留底部缺口
        for col in rng.sample(range(25, 34), k=rng.randint(1, 2)):
            gap_row = rng.randint(16, 18)
            for y in range(10, 19):
                if y != gap_row:
                    grid[y][col] = "#"
        # 下带：1~2 道竖墙（col 8~18），每道留顶部缺口
        for col in rng.sample(range(8, 19), k=rng.randint(1, 2)):
            gap_row = rng.randint(20, 22)
            for y in range(20, 29):
                if y != gap_row:
                    grid[y][col] = "#"

        # 起点
        grid[1][1] = "C"
        grid[ROWS-2][COLS-2] = "R"

        if _is_connected(grid):
            return Maze(cols=COLS, rows=ROWS, grid=grid,
                        chaser_start_cell=(1, 1),
                        runner_start_cell=(COLS-2, ROWS-2))
    raise RuntimeError("100 次重试均无法生成连通迷宫，请检查参数")


def make_maze_set(n: int, seed=None) -> list[Maze]:
    """生成 n 个迷宫。seed 给定时结果可复现。"""
    rng = random.Random(seed)
    return [generate_corridor_maze(rng) for _ in range(n)]


def _reachable_distances(
        grid: list[list[str]],
        start: tuple[int, int],
        ) -> dict[tuple[int, int], int]:
    rows, cols = len(grid), len(grid[0])
    distances = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = x + dx, y + dy
            nx, ny = neighbor
            if (
                0 <= nx < cols
                and 0 <= ny < rows
                and grid[ny][nx] != "#"
                and neighbor not in distances
            ):
                distances[neighbor] = distances[(x, y)] + 1
                queue.append(neighbor)
    return distances


def _base_grid() -> list[list[str]]:
    grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
    for x in range(COLS):
        grid[0][x] = "#"
        grid[ROWS - 1][x] = "#"
    for y in range(ROWS):
        grid[y][0] = "#"
        grid[y][COLS - 1] = "#"
    return grid


def _maze_from_grid(grid: list[list[str]], kind: str) -> Maze:
    starts = (1, 1), (COLS - 2, ROWS - 2)
    grid[starts[0][1]][starts[0][0]] = "C"
    grid[starts[1][1]][starts[1][0]] = "R"
    return Maze(COLS, ROWS, grid, starts[0], starts[1], kind=kind)


def generate_rooms_maze(rng: random.Random) -> Maze:
    """Generate large rooms separated by dividers with multiple doors."""
    for _attempt in range(100):
        grid = _base_grid()
        for x in (10, 20, 30):
            gaps = set(rng.sample(range(2, ROWS - 2), 4))
            for y in range(1, ROWS - 1):
                if y not in gaps:
                    grid[y][x] = "#"
        for y in (8, 16, 24):
            gaps = set(rng.sample(range(2, COLS - 2), 5))
            for x in range(1, COLS - 1):
                if x not in gaps:
                    grid[y][x] = "#"
        grid[1][1] = "."
        grid[ROWS - 2][COLS - 2] = "."
        if (COLS - 2, ROWS - 2) in _reachable_distances(grid, (1, 1)):
            return _maze_from_grid(grid, "rooms")
    raise RuntimeError("could not generate a connected rooms maze")


def generate_sparse_maze(rng: random.Random) -> Maze:
    """Generate an open field with seeded sparse obstacle clusters."""
    for _attempt in range(100):
        grid = _base_grid()
        for _ in range(85):
            x = rng.randrange(2, COLS - 2)
            y = rng.randrange(2, ROWS - 2)
            grid[y][x] = "#"
            if rng.random() < 0.35 and x + 1 < COLS - 1:
                grid[y][x + 1] = "#"
        grid[1][1] = "."
        grid[ROWS - 2][COLS - 2] = "."
        if (COLS - 2, ROWS - 2) in _reachable_distances(grid, (1, 1)):
            return _maze_from_grid(grid, "sparse")
    raise RuntimeError("could not generate a connected sparse maze")


def generate_varied_maze(rng: random.Random, kind: str) -> Maze:
    if kind == "corridor":
        maze = generate_corridor_maze(rng)
        maze.kind = kind
        return maze
    if kind == "rooms":
        return generate_rooms_maze(rng)
    if kind == "sparse":
        return generate_sparse_maze(rng)
    raise ValueError(f"unknown maze kind: {kind!r}")


def with_random_starts(
        maze: Maze,
        rng: random.Random,
        *,
        minimum_distance: int = 24,
        ) -> Maze:
    grid = [row[:] for row in maze.grid]
    for y, row in enumerate(grid):
        for x, value in enumerate(row):
            if value in ("C", "R"):
                grid[y][x] = "."
    open_cells = [
        (x, y)
        for y in range(1, maze.rows - 1)
        for x in range(1, maze.cols - 1)
        if grid[y][x] != "#"
    ]
    chaser = rng.choice(open_cells)
    distances = _reachable_distances(grid, chaser)
    candidates = [
        cell for cell, distance in distances.items()
        if distance >= minimum_distance
    ]
    if not candidates:
        maximum = max(distances.values())
        candidates = [
            cell for cell, distance in distances.items()
            if distance == maximum
        ]
    runner = rng.choice(candidates)
    grid[chaser[1]][chaser[0]] = "C"
    grid[runner[1]][runner[0]] = "R"
    return Maze(
        maze.cols,
        maze.rows,
        grid,
        chaser,
        runner,
        kind=maze.kind,
        variant="base",
    )


def mirror_maze(maze: Maze) -> Maze:
    grid = [list(reversed(row)) for row in maze.grid]
    mirror = lambda cell: (maze.cols - 1 - cell[0], cell[1])
    return Maze(
        maze.cols,
        maze.rows,
        grid,
        mirror(maze.chaser_start_cell),
        mirror(maze.runner_start_cell),
        kind=maze.kind,
        variant="mirror",
    )


def swap_starts(maze: Maze, *, variant: str = "swapped") -> Maze:
    grid = [row[:] for row in maze.grid]
    chaser = maze.runner_start_cell
    runner = maze.chaser_start_cell
    for y, row in enumerate(grid):
        for x, value in enumerate(row):
            if value in ("C", "R"):
                grid[y][x] = "."
    grid[chaser[1]][chaser[0]] = "C"
    grid[runner[1]][runner[0]] = "R"
    return Maze(
        maze.cols,
        maze.rows,
        grid,
        chaser,
        runner,
        kind=maze.kind,
        variant=variant,
    )
