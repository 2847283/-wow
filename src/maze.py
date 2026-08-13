import random
from collections import deque
from dataclasses import dataclass
from config.game_config import COLS, ROWS, CELL


MAZE_VERSION = "comfortable-routes-v2"


@dataclass(frozen=True)
class DoorSegment:
    orientation: str
    fixed: int
    start: int
    length: int = 2


@dataclass
class Maze:
    cols: int
    rows: int
    grid: list[list[str]]            # grid[y][x]
    chaser_start_cell: tuple[int, int]
    runner_start_cell: tuple[int, int]
    kind: str = "corridor"
    variant: str = "base"
    explicit_doors: tuple[DoorSegment, ...] = ()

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
        doors: list[DoorSegment] = []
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
        doors.append(DoorSegment("horizontal", 9, gap1, COLS - 1 - gap1))
        # 第二道横墙 row 19，开口在左侧（col 2~7）
        gap2 = rng.randint(3, 7)
        for x in range(gap2, COLS-1):
            grid[19][x] = "#"
        doors.append(DoorSegment("horizontal", 19, 1, gap2 - 1))

        # 上带：1~2 道竖墙（col 8~14 范围），每道留顶部缺口
        for col in rng.sample(range(8, 15, 3), k=rng.randint(1, 2)):
            gap_row = rng.randint(1, 3)
            for y in range(1, 9):
                if y not in (gap_row, gap_row + 1):
                    grid[y][col] = "#"
            doors.append(DoorSegment("vertical", col, gap_row))
        # 中带：1~2 道竖墙（col 25~33），每道留底部缺口
        for col in rng.sample(range(25, 34, 3), k=rng.randint(1, 2)):
            gap_row = rng.randint(16, 17)
            for y in range(10, 19):
                if y not in (gap_row, gap_row + 1):
                    grid[y][col] = "#"
            doors.append(DoorSegment("vertical", col, gap_row))
        # 下带：1~2 道竖墙（col 8~18），每道留顶部缺口
        for col in rng.sample(range(8, 19, 3), k=rng.randint(1, 2)):
            gap_row = rng.randint(20, 21)
            for y in range(20, 29):
                if y not in (gap_row, gap_row + 1):
                    grid[y][col] = "#"
            doors.append(DoorSegment("vertical", col, gap_row))

        # 起点
        grid[1][1] = "C"
        grid[ROWS-2][COLS-2] = "R"

        if (
            _is_connected(grid)
            and has_comfortable_route(
                grid, (1, 1), (COLS - 2, ROWS - 2),
            )
        ):
            return Maze(cols=COLS, rows=ROWS, grid=grid,
                        chaser_start_cell=(1, 1),
                        runner_start_cell=(COLS-2, ROWS-2),
                        explicit_doors=tuple(doors))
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


def _comfortable_cells(
        grid: list[list[str]],
        ) -> set[tuple[int, int]]:
    """Return open cells after removing one-cell opposite-wall pinches."""
    rows, cols = len(grid), len(grid[0])

    def wall(x: int, y: int) -> bool:
        return (
            x < 0 or y < 0 or x >= cols or y >= rows
            or grid[y][x] == "#"
        )

    return {
        (x, y)
        for y in range(rows)
        for x in range(cols)
        if not wall(x, y)
        and not (wall(x, y - 1) and wall(x, y + 1))
        and not (wall(x - 1, y) and wall(x + 1, y))
    }


def comfortable_component(
        grid: list[list[str]],
        start: tuple[int, int],
        ) -> set[tuple[int, int]]:
    allowed = _comfortable_cells(grid)
    if start not in allowed:
        return set()
    seen = {start}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = x + dx, y + dy
            if neighbor in allowed and neighbor not in seen:
                seen.add(neighbor)
                queue.append(neighbor)
    return seen


def has_comfortable_route(
        grid: list[list[str]],
        start: tuple[int, int],
        target: tuple[int, int],
        ) -> bool:
    return target in comfortable_component(grid, start)


def _base_grid() -> list[list[str]]:
    grid = [["." for _ in range(COLS)] for _ in range(ROWS)]
    for x in range(COLS):
        grid[0][x] = "#"
        grid[ROWS - 1][x] = "#"
    for y in range(ROWS):
        grid[y][0] = "#"
        grid[y][COLS - 1] = "#"
    return grid


def _maze_from_grid(
        grid: list[list[str]],
        kind: str,
        explicit_doors: tuple[DoorSegment, ...] = (),
        ) -> Maze:
    starts = (1, 1), (COLS - 2, ROWS - 2)
    grid[starts[0][1]][starts[0][0]] = "C"
    grid[starts[1][1]][starts[1][0]] = "R"
    return Maze(
        COLS,
        ROWS,
        grid,
        starts[0],
        starts[1],
        kind=kind,
        explicit_doors=explicit_doors,
    )


def _door_starts(
        rng: random.Random,
        *,
        lower: int,
        upper: int,
        count: int,
        ) -> list[int]:
    """Choose non-overlapping starts for inclusive two-cell door segments."""
    candidates = list(range(lower, upper))
    rng.shuffle(candidates)
    selected: list[int] = []
    for start in candidates:
        if all(abs(start - other) >= 2 for other in selected):
            selected.append(start)
            if len(selected) == count:
                return sorted(selected)
    raise RuntimeError("could not place non-overlapping two-cell doors")


def validate_explicit_doors(maze: Maze) -> bool:
    for door in maze.explicit_doors:
        if door.length < 2 or door.orientation not in ("vertical", "horizontal"):
            return False
        for offset in range(door.length):
            if door.orientation == "vertical":
                cell = door.fixed, door.start + offset
            else:
                cell = door.start + offset, door.fixed
            if maze.is_wall(*cell):
                return False
    return True


def generate_rooms_maze(rng: random.Random) -> Maze:
    """Generate large rooms separated by dividers with multiple doors."""
    for _attempt in range(100):
        grid = _base_grid()
        doors: list[DoorSegment] = []
        for x in (10, 20, 30):
            for y in range(1, ROWS - 1):
                grid[y][x] = "#"
            for start in _door_starts(
                rng, lower=1, upper=ROWS - 2, count=4,
            ):
                doors.append(DoorSegment("vertical", x, start))
        for y in (8, 16, 24):
            for x in range(1, COLS - 1):
                grid[y][x] = "#"
            for start in _door_starts(
                rng, lower=1, upper=COLS - 2, count=5,
            ):
                doors.append(DoorSegment("horizontal", y, start))
        for door in doors:
            for offset in range(door.length):
                if door.orientation == "vertical":
                    grid[door.start + offset][door.fixed] = "."
                else:
                    grid[door.fixed][door.start + offset] = "."
        grid[1][1] = "."
        grid[ROWS - 2][COLS - 2] = "."
        if has_comfortable_route(grid, (1, 1), (COLS - 2, ROWS - 2)):
            return _maze_from_grid(grid, "rooms", tuple(doors))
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
        if has_comfortable_route(grid, (1, 1), (COLS - 2, ROWS - 2)):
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
    remaining = _comfortable_cells(grid)
    components: list[set[tuple[int, int]]] = []
    while remaining:
        start = min(remaining, key=lambda cell: (cell[1], cell[0]))
        component = comfortable_component(grid, start)
        components.append(component)
        remaining.difference_update(component)
    component = max(
        components,
        key=lambda cells: (
            len(cells),
            -min(cell[1] for cell in cells),
            -min(cell[0] for cell in cells),
        ),
    )
    chaser = rng.choice(sorted(component, key=lambda cell: (cell[1], cell[0])))
    distances = _component_distances(component, chaser)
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
        explicit_doors=maze.explicit_doors,
    )


def _component_distances(
        component: set[tuple[int, int]],
        start: tuple[int, int],
        ) -> dict[tuple[int, int], int]:
    distances = {start: 0}
    queue = deque([start])
    while queue:
        x, y = queue.popleft()
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = x + dx, y + dy
            if neighbor in component and neighbor not in distances:
                distances[neighbor] = distances[(x, y)] + 1
                queue.append(neighbor)
    return distances


def mirror_maze(maze: Maze) -> Maze:
    grid = [list(reversed(row)) for row in maze.grid]
    mirror = lambda cell: (maze.cols - 1 - cell[0], cell[1])
    doors = tuple(
        DoorSegment(
            door.orientation,
            (
                maze.cols - 1 - door.fixed
                if door.orientation == "vertical"
                else door.fixed
            ),
            (
                door.start
                if door.orientation == "vertical"
                else maze.cols - door.start - door.length
            ),
            door.length,
        )
        for door in maze.explicit_doors
    )
    return Maze(
        maze.cols,
        maze.rows,
        grid,
        mirror(maze.chaser_start_cell),
        mirror(maze.runner_start_cell),
        kind=maze.kind,
        variant="mirror",
        explicit_doors=doors,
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
        explicit_doors=maze.explicit_doors,
    )
