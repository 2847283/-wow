import random
WINDOW_W, WINDOW_H = 800, 600
CELL = 20
COLS, ROWS = WINDOW_W // CELL, WINDOW_H // CELL  # 40 x 30
FPS = 60
MAX_FRAMES_PER_EPISODE = 900
SQUARE_SIZE = 14
CHASER_SPEED = 5.0
RUNNER_SPEED = 4.0
# Backward-compatible name used by older callers/tests; gameplay is role-specific.
SQUARE_SPEED = CHASER_SPEED
CHASE_RADIUS = 10
SENSOR_RAYS = 8                 # 8 方向墙射线
SENSOR_MAX_DIST = 160.0         # 单条射线最大探测距离（像素）≈ 8 个 cell
SENSOR_RAY_CACHE_SIZE = 4096    # 每个迷宫的射线位置缓存上限，避免长训单调增长
OPPONENT_MAX_DIST = 1000.0      # 对手相对位置归一化分母（≈ 屏幕对角线）
EVAL_OPPONENTS_PER_INDIVIDUAL = 5
CHASER_PROGRESS_REWARD = 300.0  # 未捕获时的路径距离进展塑形上限
CHASER_CAPTURE_REWARD = 1500.0  # 最晚捕获仍得 600，高于未捕获的最大塑形分
POP_SIZE = 50
NUM_MAZES = 3
# NEAT 配置文件路径（相对项目根，由 main.py 的运行目录解析）
NEAT_CONFIG_PATH = "config/neat_config.txt"
GLOBAL_RNG = random.Random()  # 由 main.py 用 --seed 初始化，默认随机
