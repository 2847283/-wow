from dataclasses import dataclass
from config.game_config import SQUARE_SIZE

@dataclass
class Square:
    x: float
    y: float
    color: tuple[int, int, int]

    @property
    def half(self) -> float:
        return SQUARE_SIZE / 2

    def _collides(self, x: float, y: float, maze) -> bool:
        """检查方块（以 x,y 为中心）在四个角是否压到墙。"""
        half = self.half
        left, top = maze.pixel_to_cell(int(x - half), int(y - half))
        right, bottom = maze.pixel_to_cell(int(x + half), int(y + half))
        return (
            maze.is_wall(left, top)
            or maze.is_wall(right, top)
            or maze.is_wall(left, bottom)
            or maze.is_wall(right, bottom)
        )

    def move(self, dx: float, dy: float, maze) -> None:
        # 轴分离：先尝试 x
        if not self._collides(self.x + dx, self.y, maze):
            self.x += dx
        # 再尝试 y（贴墙滑行就靠这步独立判断）
        if not self._collides(self.x, self.y + dy, maze):
            self.y += dy

    def can_move(self, dx: float, dy: float, maze) -> bool:
        """Return whether this cardinal displacement changes position."""
        can_x = dx != 0.0 and not self._collides(self.x + dx, self.y, maze)
        can_y = dy != 0.0 and not self._collides(self.x, self.y + dy, maze)
        return can_x or can_y or (dx == 0.0 and dy == 0.0)
