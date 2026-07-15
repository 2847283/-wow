"""传感器：通向对手的可行路径提示。

路径提示给出最短可通行路线的下一格方向与剩余距离。方向范围 [-1, 1]，
距离范围 [0, 1]；长度固定并与 NEAT 输入数对齐。墙射线函数保留给
诊断与渲染，但 waypoint 已编码墙拓扑，不再把冗余射线喂给网络。
"""
from array import array
from collections import deque
import math
from config.game_config import (
    CELL,
    SENSOR_RAYS, SENSOR_MAX_DIST, SENSOR_RAY_CACHE_SIZE, OPPONENT_MAX_DIST,
)

# 8 方向单位向量（弧度），从 +x(0) 开始逆时针每 45°
RAY_DIRS = [(math.cos(2 * math.pi * i / SENSOR_RAYS),
             math.sin(2 * math.pi * i / SENSOR_RAYS))
            for i in range(SENSOR_RAYS)]


def _build_route_table(maze):
    """Precompute compact all-pairs next hops for one static maze."""
    cells = [
        (x, y)
        for y in range(maze.rows)
        for x in range(maze.cols)
        if not maze.is_wall(x, y)
    ]
    cell_index = [-1] * (maze.cols * maze.rows)
    for index, (x, y) in enumerate(cells):
        cell_index[y * maze.cols + x] = index

    neighbors = []
    for x, y in cells:
        adjacent = []
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nx, ny = x + dx, y + dy
            if not maze.is_wall(nx, ny):
                adjacent.append(cell_index[ny * maze.cols + nx])
        neighbors.append(adjacent)

    count = len(cells)
    next_hops = array("h", [-1]) * (count * count)
    distances = array("h", [-1]) * (count * count)
    for goal in range(count):
        base = goal * count
        queue = deque([goal])
        distances[base + goal] = 0
        next_hops[base + goal] = goal
        while queue:
            current = queue.popleft()
            distance = distances[base + current] + 1
            for neighbor in neighbors[current]:
                offset = base + neighbor
                if distances[offset] != -1:
                    continue
                distances[offset] = distance
                # BFS grows away from goal, so current is the next hop back.
                next_hops[offset] = current
                queue.append(neighbor)

    table = cells, cell_index, next_hops, distances, count
    setattr(maze, "_route_table", table)
    return table


def _route_data(
        self_x: float, self_y: float,
        opp_x: float, opp_y: float, maze,
        ) -> tuple[float, float, float]:
    table = getattr(maze, "_route_table", None) or _build_route_table(maze)
    cells, cell_index, next_hops, distances, count = table
    sx, sy = maze.pixel_to_cell(int(self_x), int(self_y))
    gx, gy = maze.pixel_to_cell(int(opp_x), int(opp_y))
    start = cell_index[sy * maze.cols + sx]
    goal = cell_index[gy * maze.cols + gx]
    if start < 0 or goal < 0:
        return opp_x - self_x, opp_y - self_y, math.hypot(
            opp_x - self_x, opp_y - self_y,
        )

    offset = goal * count + start
    next_hop = next_hops[offset]
    cell_distance = distances[offset]
    if next_hop < 0:
        return opp_x - self_x, opp_y - self_y, math.hypot(
            opp_x - self_x, opp_y - self_y,
        )
    start_center_x = sx * CELL + CELL / 2.0
    start_center_y = sy * CELL + CELL / 2.0
    goal_center_x = gx * CELL + CELL / 2.0
    goal_center_y = gy * CELL + CELL / 2.0
    route_distance = (
        math.hypot(self_x - start_center_x, self_y - start_center_y)
        + cell_distance * CELL
        + math.hypot(opp_x - goal_center_x, opp_y - goal_center_y)
    )

    if start == goal:
        target_x, target_y = opp_x, opp_y
    else:
        nx, ny = cells[next_hop]
        # At a turn, center on the current corridor axis before entering the
        # next cell. Both role speeds divide CELL, so the center is reachable.
        if nx != sx and abs(self_y - start_center_y) > 1e-6:
            target_x, target_y = self_x, start_center_y
        elif ny != sy and abs(self_x - start_center_x) > 1e-6:
            target_x, target_y = start_center_x, self_y
        else:
            target_x = nx * CELL + CELL / 2.0
            target_y = ny * CELL + CELL / 2.0
    return target_x - self_x, target_y - self_y, route_distance


def route_distance_pixels(
        self_x: float, self_y: float,
        opp_x: float, opp_y: float, maze,
        ) -> float:
    """Return approximate shortest navigable distance between two actors."""
    return _route_data(self_x, self_y, opp_x, opp_y, maze)[2]


def cast_wall_ray(x: float, y: float, dx: float, dy: float, maze) -> float:
    """从 (x,y) 沿单位方向 (dx,dy) 发射射线，返回到第一面墙的像素距离。

    使用网格 DDA 只访问射线穿过的 cell；与逐像素采样相比，单条射线的循环
    次数从最多 SENSOR_MAX_DIST 次降到约 SENSOR_MAX_DIST / CELL 次。
    """
    magnitude = math.hypot(dx, dy)
    if magnitude == 0.0:
        return SENSOR_MAX_DIST
    dx /= magnitude
    dy /= magnitude

    cx, cy = int(x // CELL), int(y // CELL)
    if maze.is_wall(cx, cy):
        return 0.0

    if dx > 0.0:
        step_x = 1
        next_x = (cx + 1) * CELL
        t_max_x = (next_x - x) / dx
        t_delta_x = CELL / dx
    elif dx < 0.0:
        step_x = -1
        next_x = cx * CELL
        t_max_x = (next_x - x) / dx
        t_delta_x = -CELL / dx
    else:
        step_x = 0
        t_max_x = math.inf
        t_delta_x = math.inf

    if dy > 0.0:
        step_y = 1
        next_y = (cy + 1) * CELL
        t_max_y = (next_y - y) / dy
        t_delta_y = CELL / dy
    elif dy < 0.0:
        step_y = -1
        next_y = cy * CELL
        t_max_y = (next_y - y) / dy
        t_delta_y = -CELL / dy
    else:
        step_y = 0
        t_max_y = math.inf
        t_delta_y = math.inf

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


def _wall_ray_observation(x: float, y: float, maze) -> tuple[float, ...]:
    """返回当前位置的 8 路墙观测，并在 maze 实例上复用结果。"""
    cache = getattr(maze, "_sensor_ray_cache", None)
    if cache is None:
        cache = {}
        setattr(maze, "_sensor_ray_cache", cache)

    key = (x, y)
    rays = cache.get(key)
    if rays is None:
        if len(cache) >= SENSOR_RAY_CACHE_SIZE:
            cache.clear()
        rays = tuple(
            min(cast_wall_ray(x, y, dx, dy, maze) / SENSOR_MAX_DIST, 1.0)
            for dx, dy in RAY_DIRS
        )
        cache[key] = rays
    return rays


def observe(self_x: float, self_y: float,
            opp_x: float, opp_y: float, maze) -> list[float]:
    """返回 3 维可行 waypoint 观测。"""
    # —— 下一可行 waypoint 与最短可通行距离 ——
    waypoint_dx, waypoint_dy, route_distance = _route_data(
        self_x, self_y, opp_x, opp_y, maze,
    )
    return [
        max(-1.0, min(waypoint_dx / CELL, 1.0)),
        max(-1.0, min(waypoint_dy / CELL, 1.0)),
        min(route_distance / OPPONENT_MAX_DIST, 1.0),
    ]


def input_size() -> int:
    """NEAT 网络输入维度，需与 observe() 输出长度一致。"""
    return 3
