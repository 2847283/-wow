"""Role-aware route observations backed by bounded target-distance fields."""
from __future__ import annotations

from collections import OrderedDict
import math

from config.game_config import CELL, ROUTE_FIELD_CACHE_SIZE, SENSOR_MAX_DIST


CURRENT_SENSOR_VERSION = "runner-escape-wall-v3"
LEGACY_SENSOR_VERSION = "legacy-chase-v1"
_CARDINALS = ((1, 0), (-1, 0), (0, 1), (0, -1))


def _index(maze, cell: tuple[int, int]) -> int:
    return cell[1] * maze.cols + cell[0]


def _cell(maze, index: int) -> tuple[int, int]:
    return index % maze.cols, index // maze.cols


def _neighbor_table(maze) -> list[tuple[int, ...]]:
    """Build O(cells) adjacency once; distance fields remain target-lazy."""
    table = getattr(maze, "_neighbor_table", None)
    if table is not None:
        return table
    table = []
    for index in range(maze.cols * maze.rows):
        x, y = _cell(maze, index)
        neighbors = []
        if not maze.is_wall(x, y):
            for dx, dy in _CARDINALS:
                nx, ny = x + dx, y + dy
                if not maze.is_wall(nx, ny):
                    neighbors.append(ny * maze.cols + nx)
        table.append(tuple(neighbors))
    setattr(maze, "_neighbor_table", table)
    return table


def _distance_field(maze, target: tuple[int, int]) -> list[int]:
    """Return one BFS field and retain only a small LRU of target cells."""
    cache = getattr(maze, "_route_field_cache", None)
    if cache is None:
        cache = OrderedDict()
        setattr(maze, "_route_field_cache", cache)
    if target in cache:
        field = cache.pop(target)
        cache[target] = field
        return field

    # Keep this pure Python.  The C ``array('h')`` path repeatedly triggered
    # native access violations on the target Windows runtime.
    distances = [-1] * (maze.cols * maze.rows)
    target_index = _index(maze, target)
    if not maze.is_wall(*target):
        distances[target_index] = 0
        # A plain list with a cursor avoids the high-frequency deque/popleft
        # path that has produced both native faults and an impossible runtime
        # type mutation on the target Windows Python build.
        queue = [target_index]
        cursor = 0
        neighbors_by_index = _neighbor_table(maze)
        while cursor < len(queue):
            current = queue[cursor]
            cursor += 1
            next_distance = distances[current] + 1
            for neighbor_index in neighbors_by_index[current]:
                if distances[neighbor_index] >= 0:
                    continue
                distances[neighbor_index] = next_distance
                queue.append(neighbor_index)
    cache[target] = distances
    while len(cache) > ROUTE_FIELD_CACHE_SIZE:
        cache.popitem(last=False)
    return distances


def _next_cell_toward(
        maze,
        start: tuple[int, int],
        field: list[int],
        ) -> tuple[int, int]:
    distance = field[_index(maze, start)]
    if distance <= 0:
        return start
    best_index = None
    best_key = None
    for neighbor_index in _neighbor_table(maze)[_index(maze, start)]:
        if field[neighbor_index] != distance - 1:
            continue
        neighbor_cell = _cell(maze, neighbor_index)
        candidate_key = neighbor_cell[1], neighbor_cell[0]
        if best_key is None or candidate_key < best_key:
            best_index = neighbor_index
            best_key = candidate_key
    if best_index is None:
        return start
    return _cell(maze, best_index)


def _waypoint_for_target(
        self_x: float,
        self_y: float,
        target_x: float,
        target_y: float,
        maze,
        ) -> tuple[float, float, float]:
    start = maze.pixel_to_cell(int(self_x), int(self_y))
    target = maze.pixel_to_cell(int(target_x), int(target_y))
    if maze.is_wall(*start) or maze.is_wall(*target):
        return (
            target_x - self_x,
            target_y - self_y,
            math.hypot(target_x - self_x, target_y - self_y),
        )
    field = _distance_field(maze, target)
    cell_distance = field[_index(maze, start)]
    if cell_distance < 0:
        return (
            target_x - self_x,
            target_y - self_y,
            math.hypot(target_x - self_x, target_y - self_y),
        )

    sx, sy = start
    gx, gy = target
    start_center_x = sx * CELL + CELL / 2.0
    start_center_y = sy * CELL + CELL / 2.0
    goal_center_x = gx * CELL + CELL / 2.0
    goal_center_y = gy * CELL + CELL / 2.0
    route_distance = (
        math.hypot(self_x - start_center_x, self_y - start_center_y)
        + cell_distance * CELL
        + math.hypot(target_x - goal_center_x, target_y - goal_center_y)
    )
    if start == target:
        waypoint_x, waypoint_y = target_x, target_y
    else:
        nx, ny = _next_cell_toward(maze, start, field)
        if nx != sx and abs(self_y - start_center_y) > 1e-6:
            waypoint_x, waypoint_y = self_x, start_center_y
        elif ny != sy and abs(self_x - start_center_x) > 1e-6:
            waypoint_x, waypoint_y = start_center_x, self_y
        else:
            waypoint_x = nx * CELL + CELL / 2.0
            waypoint_y = ny * CELL + CELL / 2.0
    return waypoint_x - self_x, waypoint_y - self_y, route_distance


def _escape_target(opp_x: float, opp_y: float, maze) -> tuple[int, int]:
    opponent = maze.pixel_to_cell(int(opp_x), int(opp_y))
    cache = getattr(maze, "_escape_target_cache", None)
    if cache is None:
        cache = OrderedDict()
        setattr(maze, "_escape_target_cache", cache)
    if opponent in cache:
        target = cache.pop(opponent)
        cache[opponent] = target
        return target
    field = _distance_field(maze, opponent)
    target_index = -1
    target_key = None
    for index in range(len(field)):
        distance = field[index]
        if distance < 0:
            continue
        cell = _cell(maze, index)
        candidate_key = distance, cell[1], cell[0]
        if target_key is None or candidate_key > target_key:
            target_index = index
            target_key = candidate_key
    if target_index < 0:
        raise ValueError("opponent is not on a reachable maze cell")
    target = _cell(maze, target_index)
    cache[opponent] = target
    while len(cache) > ROUTE_FIELD_CACHE_SIZE:
        cache.popitem(last=False)
    return target


def route_waypoint(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        *,
        role: str = "chaser",
        sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> tuple[float, float, float]:
    """Return a chase waypoint or a true escape waypoint for the runner."""
    if role not in ("chaser", "runner"):
        raise ValueError(f"unknown role: {role!r}")
    opponent_distance = route_distance_pixels(
        self_x, self_y, opp_x, opp_y, maze,
    )
    if role == "chaser" or sensor_version == LEGACY_SENSOR_VERSION:
        dx, dy, _distance = _waypoint_for_target(
            self_x, self_y, opp_x, opp_y, maze,
        )
        return dx, dy, opponent_distance

    escape_cell = _escape_target(opp_x, opp_y, maze)
    escape_x = escape_cell[0] * CELL + CELL / 2.0
    escape_y = escape_cell[1] * CELL + CELL / 2.0
    dx, dy, _escape_distance = _waypoint_for_target(
        self_x, self_y, escape_x, escape_y, maze,
    )
    return dx, dy, opponent_distance


def route_distance_pixels(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        ) -> float:
    """Approximate shortest navigable distance between two actor centers."""
    return _waypoint_for_target(
        self_x, self_y, opp_x, opp_y, maze,
    )[2]


def route_distance_scale(maze) -> float:
    """A map-relative scale that avoids clipping ordinary long routes."""
    return max(float(CELL), 2.0 * (maze.cols + maze.rows) * CELL)


def cast_wall_ray(x: float, y: float, dx: float, dy: float, maze) -> float:
    """Cast a grid DDA ray and return pixels to the first wall."""
    magnitude = math.hypot(dx, dy)
    if magnitude == 0.0:
        return SENSOR_MAX_DIST
    dx /= magnitude
    dy /= magnitude
    cx, cy = int(x // CELL), int(y // CELL)
    if maze.is_wall(cx, cy):
        return 0.0

    if dx > 0.0:
        step_x, next_x = 1, (cx + 1) * CELL
        t_max_x, t_delta_x = (next_x - x) / dx, CELL / dx
    elif dx < 0.0:
        step_x, next_x = -1, cx * CELL
        t_max_x, t_delta_x = (next_x - x) / dx, -CELL / dx
    else:
        step_x, t_max_x, t_delta_x = 0, math.inf, math.inf
    if dy > 0.0:
        step_y, next_y = 1, (cy + 1) * CELL
        t_max_y, t_delta_y = (next_y - y) / dy, CELL / dy
    elif dy < 0.0:
        step_y, next_y = -1, cy * CELL
        t_max_y, t_delta_y = (next_y - y) / dy, -CELL / dy
    else:
        step_y, t_max_y, t_delta_y = 0, math.inf, math.inf

    while True:
        distance = min(t_max_x, t_max_y)
        if distance > SENSOR_MAX_DIST:
            return SENSOR_MAX_DIST
        if t_max_x < t_max_y:
            cx += step_x
            t_max_x += t_delta_x
        elif t_max_y < t_max_x:
            cy += step_y
            t_max_y += t_delta_y
        else:
            cx += step_x
            cy += step_y
            t_max_x += t_delta_x
            t_max_y += t_delta_y
        if maze.is_wall(cx, cy):
            return distance


def observe(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        *,
        role: str = "chaser",
        sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> list[float]:
    waypoint_dx, waypoint_dy, route_distance = route_waypoint(
        self_x,
        self_y,
        opp_x,
        opp_y,
        maze,
        role=role,
        sensor_version=sensor_version,
    )
    return [
        max(-1.0, min(waypoint_dx / CELL, 1.0)),
        max(-1.0, min(waypoint_dy / CELL, 1.0)),
        min(route_distance / route_distance_scale(maze), 1.0),
    ]


def input_size() -> int:
    # route dx, route dy, normalized distance, then U/D/L/R legality bits
    return 7
