"""Role-aware route observations backed by bounded target-distance fields."""
from __future__ import annotations

from collections import OrderedDict
import math

from config.game_config import (
    CELL,
    ROUTE_FIELD_CACHE_SIZE,
    RUNNER_TACTICAL_RADIUS,
    SENSOR_MAX_DIST,
)


CURRENT_SENSOR_VERSION = "projected-threat-suppression-policy-v27"
PROJECTED_THREAT_SENSOR_VERSION = "projected-threat-gain-policy-v26"
THREAT_AWARE_SENSOR_VERSION = "threat-aware-boundary-intercept-policy-v25"
BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION = (
    "boundary-trap-intercept-policy-v24"
)
REACTION_WINDOW_INTERCEPT_SENSOR_VERSION = (
    "reaction-window-intercept-policy-v23"
)
GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION = "guarded-intercept-escape-policy-v22"
INTERCEPT_ESCAPE_SENSOR_VERSION = "intercept-escape-policy-v21"
NONBACKTRACKING_SENSOR_VERSION = "nonbacktracking-gain-policy-v20"
JUNCTION_ALIGNMENT_SENSOR_VERSION = "junction-alignment-policy-v19"
SUBPIXEL_ALIGNMENT_SENSOR_VERSION = "subpixel-alignment-policy-v18"
INNER_FRONTIER_SENSOR_VERSION = "inner-frontier-policy-v17"
DUAL_ACTION_STATE_SENSOR_VERSION = "dual-action-state-policy-v16"
TRAVERSAL_HISTORY_SENSOR_VERSION = "traversal-history-policy-v15"
CELL_TRAVERSAL_SENSOR_VERSION = "cell-traversal-policy-v14"
ACTION_HISTORY_SENSOR_VERSION = "action-history-policy-v13"
BALANCED_BIPOLAR_SENSOR_VERSION = "balanced-bipolar-policy-v12"
NONSTATIONARY_POLICY_SENSOR_VERSION = "nonstationary-policy-v11"
CENTER_AWARE_EXIT_SENSOR_VERSION = "center-aware-exit-v10"
CELL_EXIT_LEGALITY_SENSOR_VERSION = "cell-exit-legality-v9"
BIPOLAR_LEGALITY_SENSOR_VERSION = "bipolar-legality-v8"
STABLE_TARGET_SENSOR_VERSION = "runner-stable-target-v7"
ENTRY_ALIGNED_SENSOR_VERSION = "runner-entry-aligned-gain-v6"
ALIGNED_GAIN_SENSOR_VERSION = "runner-aligned-gain-v5"
TACTICAL_GAIN_SENSOR_VERSION = "runner-tactical-gain-v4"
PREVIOUS_SENSOR_VERSION = "runner-escape-wall-v3"
LEGACY_SENSOR_VERSION = "legacy-chase-v1"
_CARDINALS = ((1, 0), (-1, 0), (0, 1), (0, -1))
_OBSERVATION_DIRECTIONS = ((0, -1), (0, 1), (-1, 0), (1, 0))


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


def first_vertical_route_cell(
        start: tuple[int, int],
        target: tuple[int, int],
        maze,
        ) -> tuple[int, int]:
    """Return the first shortest-path cell that changes vertical level."""
    if maze.is_wall(*start) or maze.is_wall(*target):
        return target
    field = _distance_field(maze, target)
    if field[_index(maze, start)] < 0:
        return target
    current = start
    while current != target:
        following = _next_cell_toward(maze, current, field)
        if following == current:
            return target
        if following[1] != start[1]:
            return following
        current = following
    return target


def _waypoint_for_target(
        self_x: float,
        self_y: float,
        target_x: float,
        target_y: float,
        maze,
        *,
        legacy_distance: bool = False,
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
    target_center_offset = math.hypot(
        target_x - goal_center_x,
        target_y - goal_center_y,
    )
    legacy_route_distance = (
        math.hypot(self_x - start_center_x, self_y - start_center_y)
        + cell_distance * CELL
        + target_center_offset
    )
    if start == target:
        waypoint_x, waypoint_y = target_x, target_y
        route_distance = math.hypot(target_x - self_x, target_y - self_y)
    else:
        nx, ny = _next_cell_toward(maze, start, field)
        if nx != sx:
            forward_progress = (
                self_x - start_center_x
            ) * (1.0 if nx > sx else -1.0)
            lateral_distance = abs(self_y - start_center_y)
        else:
            forward_progress = (
                self_y - start_center_y
            ) * (1.0 if ny > sy else -1.0)
            lateral_distance = abs(self_x - start_center_x)
        route_distance = max(
            0.0,
            cell_distance * CELL
            - forward_progress
            + lateral_distance
            + target_center_offset,
        )
        if nx != sx and abs(self_y - start_center_y) > 1e-6:
            waypoint_x, waypoint_y = self_x, start_center_y
        elif ny != sy and abs(self_x - start_center_x) > 1e-6:
            waypoint_x, waypoint_y = start_center_x, self_y
        else:
            waypoint_x = nx * CELL + CELL / 2.0
            waypoint_y = ny * CELL + CELL / 2.0
    return (
        waypoint_x - self_x,
        waypoint_y - self_y,
        legacy_route_distance if legacy_distance else route_distance,
    )


def _global_escape_target(opp_x: float, opp_y: float, maze) -> tuple[int, int]:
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


def runner_tactical_target(
        runner: tuple[int, int],
        chaser: tuple[int, int],
        maze,
        *,
        radius: int = RUNNER_TACTICAL_RADIUS,
        current_target: tuple[int, int] | None = None,
        switch_margin: int = 0,
        avoid_first_step: tuple[int, int] | None = None,
        boundary_safety_margin: int = 0,
        ) -> tuple[int, int]:
    """Pick a deterministic non-leaf short-horizon escape frontier."""
    if radius < 1:
        raise ValueError("runner tactical radius must be at least 1")
    if switch_margin < 0:
        raise ValueError("runner target switch margin cannot be negative")
    if boundary_safety_margin < 0:
        raise ValueError("runner boundary safety margin cannot be negative")
    runner_index = _index(maze, runner)
    neighbors_by_index = _neighbor_table(maze)
    distances = {runner_index: 0}
    queue = [runner_index]
    cursor = 0
    while cursor < len(queue):
        current = queue[cursor]
        cursor += 1
        if distances[current] >= radius:
            continue
        for neighbor in neighbors_by_index[current]:
            if neighbor not in distances:
                distances[neighbor] = distances[current] + 1
                queue.append(neighbor)
    frontier_distance = min(radius, max(distances.values()))
    candidates = [
        index for index, distance in distances.items()
        if distance == frontier_distance
    ]
    non_leaves = [
        index for index in candidates
        if len(neighbors_by_index[index]) > 1
    ]
    if non_leaves:
        candidates = non_leaves
    if avoid_first_step is not None:
        def first_step(index: int) -> tuple[int, int]:
            return _next_cell_toward(
                maze,
                runner,
                _distance_field(maze, _cell(maze, index)),
            )

        alternatives = [
            index for index in candidates
            if first_step(index) != avoid_first_step
        ]
        if not alternatives:
            alternatives = [
                index for index, distance in distances.items()
                if distance > 0
                and len(neighbors_by_index[index]) > 1
                and first_step(index) != avoid_first_step
            ]
            if not alternatives:
                alternatives = [
                    index for index, distance in distances.items()
                    if distance > 0
                    and first_step(index) != avoid_first_step
                ]
            if alternatives:
                inner_frontier = max(distances[index] for index in alternatives)
                alternatives = [
                    index for index in alternatives
                    if distances[index] == inner_frontier
                ]
        if alternatives:
            candidates = alternatives
    chaser_field = _distance_field(maze, chaser)

    def boundary_clearance(index: int) -> int:
        x, y = _cell(maze, index)
        return min(x, y, maze.cols - 1 - x, maze.rows - 1 - y)

    escaping_boundary = (
        boundary_safety_margin > 0
        and boundary_clearance(runner_index) <= 1
    )
    if escaping_boundary:
        maximum_safety = max(chaser_field[index] for index in candidates)
        safe_interior = [
            index for index in candidates
            if chaser_field[index] >= maximum_safety - boundary_safety_margin
        ]
        maximum_clearance = max(
            boundary_clearance(index) for index in safe_interior
        )
        candidates = [
            index for index in safe_interior
            if boundary_clearance(index) == maximum_clearance
        ]

    def key(index: int) -> tuple[int, int, int, int]:
        x, y = _cell(maze, index)
        return (
            chaser_field[index],
            len(neighbors_by_index[index]),
            -y,
            -x,
        )

    candidate_index = max(candidates, key=key)
    candidate = _cell(maze, candidate_index)
    if current_target is None or current_target == runner:
        return candidate
    if maze.is_wall(*current_target):
        return candidate
    current_index = _index(maze, current_target)
    if current_index not in distances:
        return candidate
    if (
        len(neighbors_by_index[current_index]) <= 1
        and len(neighbors_by_index[candidate_index]) > 1
    ):
        return candidate
    current_safety = chaser_field[current_index]
    candidate_safety = chaser_field[candidate_index]
    if current_safety < 0:
        return candidate
    if (
        escaping_boundary
        and boundary_clearance(candidate_index) > boundary_clearance(current_index)
        and candidate_safety >= current_safety - boundary_safety_margin
    ):
        return candidate
    if candidate_safety >= current_safety + switch_margin:
        return candidate
    return current_target


def _tactical_escape_target(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        ) -> tuple[int, int]:
    runner = maze.pixel_to_cell(int(self_x), int(self_y))
    chaser = maze.pixel_to_cell(int(opp_x), int(opp_y))
    cache = getattr(maze, "_tactical_escape_target_cache", None)
    if cache is None:
        cache = OrderedDict()
        setattr(maze, "_tactical_escape_target_cache", cache)
    cache_key = runner, chaser
    if cache_key in cache:
        target = cache.pop(cache_key)
        cache[cache_key] = target
        return target
    target = runner_tactical_target(runner, chaser, maze)
    cache[cache_key] = target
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
        goal_cell: tuple[int, int] | None = None,
        ) -> tuple[float, float, float]:
    """Return a chase waypoint or a true escape waypoint for the runner."""
    if role not in ("chaser", "runner"):
        raise ValueError(f"unknown role: {role!r}")
    legacy_distance = sensor_version not in (
        CURRENT_SENSOR_VERSION,
        PROJECTED_THREAT_SENSOR_VERSION,
        THREAT_AWARE_SENSOR_VERSION,
        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
        INTERCEPT_ESCAPE_SENSOR_VERSION,
        NONBACKTRACKING_SENSOR_VERSION,
        JUNCTION_ALIGNMENT_SENSOR_VERSION,
        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        INNER_FRONTIER_SENSOR_VERSION,
        DUAL_ACTION_STATE_SENSOR_VERSION,
        TRAVERSAL_HISTORY_SENSOR_VERSION,
        CELL_TRAVERSAL_SENSOR_VERSION,
        ACTION_HISTORY_SENSOR_VERSION,
        BALANCED_BIPOLAR_SENSOR_VERSION,
        NONSTATIONARY_POLICY_SENSOR_VERSION,
        CENTER_AWARE_EXIT_SENSOR_VERSION,
        CELL_EXIT_LEGALITY_SENSOR_VERSION,
        BIPOLAR_LEGALITY_SENSOR_VERSION,
        STABLE_TARGET_SENSOR_VERSION,
        ENTRY_ALIGNED_SENSOR_VERSION,
        ALIGNED_GAIN_SENSOR_VERSION,
        TACTICAL_GAIN_SENSOR_VERSION,
    )
    opponent_distance = _waypoint_for_target(
        self_x,
        self_y,
        opp_x,
        opp_y,
        maze,
        legacy_distance=legacy_distance,
    )[2]
    if role == "chaser" or sensor_version == LEGACY_SENSOR_VERSION:
        target_x, target_y = opp_x, opp_y
        if (
            role == "chaser"
            and sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
            )
            and goal_cell is not None
        ):
            target_x = goal_cell[0] * CELL + CELL / 2.0
            target_y = goal_cell[1] * CELL + CELL / 2.0
        dx, dy, _distance = _waypoint_for_target(
            self_x,
            self_y,
            target_x,
            target_y,
            maze,
            legacy_distance=legacy_distance,
        )
        return dx, dy, opponent_distance

    escape_cell = goal_cell or role_goal_cell(
        self_x,
        self_y,
        opp_x,
        opp_y,
        maze,
        role=role,
        sensor_version=sensor_version,
    )
    escape_x = escape_cell[0] * CELL + CELL / 2.0
    escape_y = escape_cell[1] * CELL + CELL / 2.0
    dx, dy, _escape_distance = _waypoint_for_target(
        self_x,
        self_y,
        escape_x,
        escape_y,
        maze,
        legacy_distance=legacy_distance,
    )
    return dx, dy, opponent_distance


def role_goal_cell(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        *,
        role: str,
        sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> tuple[int, int]:
    if role == "chaser" or sensor_version == LEGACY_SENSOR_VERSION:
        return maze.pixel_to_cell(int(opp_x), int(opp_y))
    if role != "runner":
        raise ValueError(f"unknown role: {role!r}")
    if sensor_version == PREVIOUS_SENSOR_VERSION:
        return _global_escape_target(opp_x, opp_y, maze)
    if sensor_version in (
        CURRENT_SENSOR_VERSION,
        PROJECTED_THREAT_SENSOR_VERSION,
        THREAT_AWARE_SENSOR_VERSION,
        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
        INTERCEPT_ESCAPE_SENSOR_VERSION,
        NONBACKTRACKING_SENSOR_VERSION,
        JUNCTION_ALIGNMENT_SENSOR_VERSION,
        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        INNER_FRONTIER_SENSOR_VERSION,
        DUAL_ACTION_STATE_SENSOR_VERSION,
        TRAVERSAL_HISTORY_SENSOR_VERSION,
        CELL_TRAVERSAL_SENSOR_VERSION,
        ACTION_HISTORY_SENSOR_VERSION,
        BALANCED_BIPOLAR_SENSOR_VERSION,
        NONSTATIONARY_POLICY_SENSOR_VERSION,
        CENTER_AWARE_EXIT_SENSOR_VERSION,
        CELL_EXIT_LEGALITY_SENSOR_VERSION,
        BIPOLAR_LEGALITY_SENSOR_VERSION,
        STABLE_TARGET_SENSOR_VERSION,
        ENTRY_ALIGNED_SENSOR_VERSION,
        ALIGNED_GAIN_SENSOR_VERSION,
        TACTICAL_GAIN_SENSOR_VERSION,
    ):
        return _tactical_escape_target(
            self_x, self_y, opp_x, opp_y, maze,
        )
    raise ValueError(f"unsupported sensor version: {sensor_version!r}")


def role_goal_distance_pixels(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        *,
        role: str,
        sensor_version: str = CURRENT_SENSOR_VERSION,
        goal_cell: tuple[int, int] | None = None,
        ) -> float:
    if (
        role == "chaser"
        and not (
            sensor_version in (
                CURRENT_SENSOR_VERSION,
                PROJECTED_THREAT_SENSOR_VERSION,
                THREAT_AWARE_SENSOR_VERSION,
                BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
                REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
                GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
                INTERCEPT_ESCAPE_SENSOR_VERSION,
            )
            and goal_cell is not None
        )
    ) or sensor_version == LEGACY_SENSOR_VERSION:
        return route_distance_pixels(
            self_x, self_y, opp_x, opp_y, maze,
        )
    target = goal_cell or role_goal_cell(
        self_x,
        self_y,
        opp_x,
        opp_y,
        maze,
        role=role,
        sensor_version=sensor_version,
    )
    target_x = target[0] * CELL + CELL / 2.0
    target_y = target[1] * CELL + CELL / 2.0
    return _waypoint_for_target(
        self_x, self_y, target_x, target_y, maze,
    )[2]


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


def direction_target_gains(
        self_x: float,
        self_y: float,
        opp_x: float,
        opp_y: float,
        maze,
        *,
        role: str,
        align_entered_cell: bool = False,
        align_departure: bool = False,
        entered_from_cell: tuple[int, int] | None = None,
        committed_action: int = 0,
        goal_cell: tuple[int, int] | None = None,
        opponent_cell: tuple[int, int] | None = None,
        ) -> list[float]:
    """Return U/D/L/R one-cell chase-closing or separation gains."""
    if role not in ("chaser", "runner"):
        raise ValueError(f"unknown role: {role!r}")
    if committed_action not in range(5):
        raise ValueError("committed action must be between 0 and 4")
    if committed_action:
        opposite = {1: 2, 2: 1, 3: 4, 4: 3}[committed_action]
        gains = [0.0, 0.0, 0.0, 0.0]
        gains[committed_action - 1] = 1.0
        gains[opposite - 1] = -1.0
        return gains
    start = maze.pixel_to_cell(int(self_x), int(self_y))
    if align_departure or align_entered_cell or entered_from_cell is not None:
        center_x = start[0] * CELL + CELL / 2.0
        center_y = start[1] * CELL + CELL / 2.0
        offset_x = self_x - center_x
        offset_y = self_y - center_y
        if abs(offset_x) > 1e-6 or abs(offset_y) > 1e-6:
            gains = [0.0, 0.0, 0.0, 0.0]
            if entered_from_cell is not None:
                entry_dx = start[0] - entered_from_cell[0]
                entry_dy = start[1] - entered_from_cell[1]
                if abs(entry_dx) + abs(entry_dy) == 1:
                    if entry_dx > 0:
                        toward, away = 4, 3
                    elif entry_dx < 0:
                        toward, away = 3, 4
                    elif entry_dy > 0:
                        toward, away = 2, 1
                    else:
                        toward, away = 1, 2
                    gains[toward - 1] = 1.0
                    gains[away - 1] = -1.0
                    return gains
            if align_departure:
                if abs(offset_x) >= abs(offset_y):
                    toward = 4 if offset_x > 0.0 else 3
                    away = 3 if offset_x > 0.0 else 4
                else:
                    toward = 2 if offset_y > 0.0 else 1
                    away = 1 if offset_y > 0.0 else 2
                gains[toward - 1] = 1.0
                gains[away - 1] = -1.0
                return gains
            if align_entered_cell:
                if abs(offset_x) >= abs(offset_y):
                    toward = 3 if offset_x > 0.0 else 4
                    away = 4 if offset_x > 0.0 else 3
                else:
                    toward = 1 if offset_y > 0.0 else 2
                    away = 2 if offset_y > 0.0 else 1
                gains[toward - 1] = 1.0
                gains[away - 1] = -1.0
                return gains
    opponent = (
        goal_cell
        or opponent_cell
        or maze.pixel_to_cell(int(opp_x), int(opp_y))
    )
    field = _distance_field(maze, opponent)
    current = field[_index(maze, start)]
    gains = []
    for dx, dy in _OBSERVATION_DIRECTIONS:
        neighbor = start[0] + dx, start[1] + dy
        if maze.is_wall(*neighbor):
            gains.append(0.0)
            continue
        following = field[_index(maze, neighbor)]
        if current < 0 or following < 0:
            gains.append(0.0)
            continue
        raw = (
            current - following
            if role == "chaser" or goal_cell is not None
            else following - current
        )
        gains.append(max(-1.0, min(float(raw), 1.0)))
    return gains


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
        goal_cell: tuple[int, int] | None = None,
        ) -> list[float]:
    waypoint_dx, waypoint_dy, route_distance = route_waypoint(
        self_x,
        self_y,
        opp_x,
        opp_y,
        maze,
        role=role,
        sensor_version=sensor_version,
        goal_cell=goal_cell,
    )
    return [
        max(-1.0, min(waypoint_dx / CELL, 1.0)),
        max(-1.0, min(waypoint_dy / CELL, 1.0)),
        min(route_distance / route_distance_scale(maze), 1.0),
    ]


def sensor_input_size(sensor_version: str = CURRENT_SENSOR_VERSION) -> int:
    if sensor_version in (
        CURRENT_SENSOR_VERSION,
        PROJECTED_THREAT_SENSOR_VERSION,
        THREAT_AWARE_SENSOR_VERSION,
        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
    ):
        return 20
    if sensor_version in (
        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
        INTERCEPT_ESCAPE_SENSOR_VERSION,
        NONBACKTRACKING_SENSOR_VERSION,
        JUNCTION_ALIGNMENT_SENSOR_VERSION,
        SUBPIXEL_ALIGNMENT_SENSOR_VERSION,
        INNER_FRONTIER_SENSOR_VERSION,
        DUAL_ACTION_STATE_SENSOR_VERSION,
    ):
        return 19
    if sensor_version in (
        TRAVERSAL_HISTORY_SENSOR_VERSION,
        CELL_TRAVERSAL_SENSOR_VERSION,
        ACTION_HISTORY_SENSOR_VERSION,
    ):
        return 15
    if sensor_version in (
        BALANCED_BIPOLAR_SENSOR_VERSION,
        NONSTATIONARY_POLICY_SENSOR_VERSION,
        CENTER_AWARE_EXIT_SENSOR_VERSION,
        CELL_EXIT_LEGALITY_SENSOR_VERSION,
        BIPOLAR_LEGALITY_SENSOR_VERSION,
        STABLE_TARGET_SENSOR_VERSION,
        ENTRY_ALIGNED_SENSOR_VERSION,
        ALIGNED_GAIN_SENSOR_VERSION,
        TACTICAL_GAIN_SENSOR_VERSION,
    ):
        return 11
    if sensor_version in (PREVIOUS_SENSOR_VERSION, LEGACY_SENSOR_VERSION):
        return 7
    raise ValueError(f"unsupported sensor version: {sensor_version!r}")


def allows_stationary_action(
        sensor_version: str = CURRENT_SENSOR_VERSION,
        ) -> bool:
    """Keep non-stationary policy contracts version-local."""
    sensor_input_size(sensor_version)
    return sensor_version not in (
        CURRENT_SENSOR_VERSION,
        PROJECTED_THREAT_SENSOR_VERSION,
        THREAT_AWARE_SENSOR_VERSION,
        BOUNDARY_TRAP_INTERCEPT_SENSOR_VERSION,
        REACTION_WINDOW_INTERCEPT_SENSOR_VERSION,
        GUARDED_INTERCEPT_ESCAPE_SENSOR_VERSION,
        INTERCEPT_ESCAPE_SENSOR_VERSION,
        NONBACKTRACKING_SENSOR_VERSION,
        JUNCTION_ALIGNMENT_SENSOR_VERSION,
        NONSTATIONARY_POLICY_SENSOR_VERSION,
    )


def input_size() -> int:
    # route dx, route dy, normalized distance, then U/D/L/R legality bits
    return sensor_input_size(CURRENT_SENSOR_VERSION)
