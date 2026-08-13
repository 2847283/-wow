"""Behavior tests for the shared stateful navigation guard."""
from src.game_env import GameEnv
from src.maze import Maze


def _open_maze() -> Maze:
    cols, rows = 10, 7
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = "#"
        grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = "#"
        grid[y][cols - 1] = "#"
    grid[1][1] = "C"
    grid[1][7] = "R"
    return Maze(cols, rows, grid, (1, 1), (7, 1))


def _horizontal_open_env() -> GameEnv:
    env = GameEnv(_open_maze())
    env.chaser.x, env.chaser.y = 70.0, 70.0
    env.runner.x, env.runner.y = 150.0, 70.0
    return env


def test_eight_illegal_requests_trigger_waypoint_recovery():
    env = GameEnv(_open_maze())

    for _ in range(7):
        env.step(
            4,
            0,
            chaser_requested_action=1,
            chaser_attempted_wall=True,
            chaser_guarded=True,
        )

    assert env.navigation_snapshot("chaser")["recovery_triggers"] == 0

    env.step(
        4,
        0,
        chaser_requested_action=1,
        chaser_attempted_wall=True,
        chaser_guarded=True,
    )
    snapshot = env.navigation_snapshot("chaser")

    assert snapshot["recovery_triggers"] == 1
    assert snapshot["recovery_reason"] == "illegal-request-streak"
    assert snapshot["max_illegal_request_streak"] == 8
    assert snapshot["wall_streak_events"] == 1
    assert snapshot["raw_action"] == 1
    assert snapshot["controller_action"] == 4
    assert snapshot["final_action"] == 4


def test_eight_actual_blocks_trigger_recovery_without_illegal_request():
    env = GameEnv(_open_maze())

    for _ in range(8):
        env.step(
            1,
            0,
            chaser_requested_action=1,
            chaser_attempted_wall=False,
            chaser_guarded=True,
        )

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["blocked_streak"] == 8
    assert snapshot["max_blocked_streak"] == 8
    assert snapshot["recovery_triggers"] == 1
    assert snapshot["recovery_reason"] == "actual-blocked-streak"


def test_thirty_frames_without_cell_or_half_cell_progress_trigger_recovery():
    env = GameEnv(_open_maze())

    for _ in range(30):
        env.step(0, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["no_progress_frames"] == 30
    assert snapshot["max_no_progress_frames"] == 30
    assert snapshot["recovery_triggers"] == 1
    assert snapshot["recovery_reason"] == "no-route-progress"


def test_four_cell_transitions_forming_abab_trigger_recovery():
    env = GameEnv(_open_maze())

    # Starting in A is not itself a transition.  These actions produce only
    # three entered cells B-A-B, which must not satisfy the four-transition
    # ABAB rule yet.
    for action in (4, 4, 3, 4):
        env.step(action, 0, chaser_guarded=True)

    assert env.navigation_snapshot("chaser")["abab_events"] == 0

    # The fourth transition enters A and completes B-A-B-A.
    env.step(3, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["abab_events"] == 1
    assert snapshot["oscillation_frames"] == 4
    assert snapshot["recovery_triggers"] == 1
    assert snapshot["recovery_reason"] == "abab-oscillation"


def test_same_cell_position_abab_is_observed_without_recovery():
    env = GameEnv(_open_maze())

    for action in (4, 3, 4, 3):
        env.step(action, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["subcell_oscillation_events"] == 1
    assert snapshot["subcell_oscillation_frames"] == 4
    assert snapshot["abab_events"] == 0
    assert snapshot["recovery_triggers"] == 0
    assert snapshot["raw_action"] == 3
    assert snapshot["final_action"] == 3


def test_same_cell_detector_ignores_monotonic_motion():
    env = GameEnv(_open_maze())

    for action in (4, 4, 4, 4):
        env.step(action, 0, chaser_guarded=True)

    assert env.navigation_snapshot("chaser")[
        "subcell_oscillation_events"
    ] == 0


def test_raw_action_opposite_waypoint_is_counted_without_override():
    env = GameEnv(_open_maze())
    env.chaser.x, env.chaser.y = 70.0, 70.0
    env.runner.x, env.runner.y = 150.0, 70.0

    env.step(
        3,
        0,
        chaser_requested_action=3,
        chaser_guarded=True,
    )

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["waypoint_action"] == 4
    assert snapshot["raw_waypoint_reverse_frames"] == 1
    assert snapshot["raw_action"] == 3
    assert snapshot["controller_action"] == 3
    assert snapshot["final_action"] == 3
    assert snapshot["recovery_triggers"] == 0


def test_perpendicular_and_aligned_waypoint_actions_are_not_reversals():
    for action in (1, 4):
        env = GameEnv(_open_maze())
        env.chaser.x, env.chaser.y = 70.0, 70.0
        env.runner.x, env.runner.y = 150.0, 70.0

        env.step(
            action,
            0,
            chaser_requested_action=action,
            chaser_guarded=True,
        )

        snapshot = env.navigation_snapshot("chaser")
        assert snapshot["waypoint_action"] == 4
        assert snapshot["raw_waypoint_reverse_frames"] == 0
        assert snapshot["raw_action"] == snapshot["final_action"] == action


def test_repeated_waypoint_reversals_remain_telemetry_only():
    env = _horizontal_open_env()

    for _ in range(8):
        env.step(
            0,
            0,
            chaser_requested_action=3,
            chaser_guarded=True,
        )

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["raw_waypoint_reverse_frames"] == 8
    assert snapshot["recovery_triggers"] == 0
    assert snapshot["recovery_reason"] is None
    assert snapshot["raw_action"] == 3
    assert snapshot["controller_action"] == 0
    assert snapshot["final_action"] == 0


def test_sparse_waypoint_reversals_do_not_trigger_recovery():
    env = _horizontal_open_env()

    for requested in (3, 1, 3, 1, 3, 1, 3):
        env.step(
            0,
            0,
            chaser_requested_action=requested,
            chaser_guarded=True,
        )

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["raw_waypoint_reverse_frames"] == 4
    assert snapshot["recovery_triggers"] == 0
    assert snapshot["recovery_reason"] is None


def test_recovery_exits_on_new_cell_and_enters_thirty_frame_cooldown():
    env = GameEnv(_open_maze())
    for _ in range(8):
        env.step(
            4,
            0,
            chaser_requested_action=1,
            chaser_attempted_wall=True,
            chaser_guarded=True,
        )

    for _ in range(20):
        if not env.navigation_snapshot("chaser")["recovery_active"]:
            break
        env.step(4, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["recovery_active"] is False
    assert 1 <= snapshot["max_recovery_frames"] <= 20
    assert snapshot["cooldown_frames"] == 30

    for _ in range(30):
        env.step(0, 0, chaser_guarded=True)
    assert env.navigation_snapshot("chaser")["recovery_triggers"] == 1


def test_recovery_forces_exit_after_twenty_frames(monkeypatch):
    from src.navigation_guard import NavigationGuard

    monkeypatch.setattr(
        NavigationGuard,
        "_waypoint_action",
        staticmethod(lambda _env, _role: 0),
    )
    env = GameEnv(_open_maze())
    for _ in range(8):
        env.step(1, 0, chaser_guarded=True)

    for _ in range(20):
        env.step(1, 0, chaser_guarded=True)

    snapshot = env.navigation_snapshot("chaser")
    assert snapshot["recovery_active"] is False
    assert snapshot["max_recovery_frames"] == 20
    assert snapshot["recovery_frames"] == 20
    assert snapshot["cooldown_frames"] == 30


def test_guard_progress_uses_the_roles_active_sensor_goal():
    from src.sensors import PREVIOUS_SENSOR_VERSION

    cols, rows = 21, 15
    grid = [["." for _ in range(cols)] for _ in range(rows)]
    for x in range(cols):
        grid[0][x] = grid[rows - 1][x] = "#"
    for y in range(rows):
        grid[y][0] = grid[y][cols - 1] = "#"
    env = GameEnv(Maze(cols, rows, grid, (5, 7), (10, 7)))
    env.sense("runner", sensor_version=PREVIOUS_SENSOR_VERSION)
    expected = env.navigation_goal_distance_pixels(
        "runner", sensor_version=PREVIOUS_SENSOR_VERSION,
    )

    env.step(0, 0, runner_guarded=True)

    assert env.navigation_guards["runner"].progress_reference == expected


def test_goal_change_resets_the_no_progress_window(monkeypatch):
    env = GameEnv(_open_maze())
    goal = [(7, 1)]
    distance = [240.0]
    monkeypatch.setattr(
        env,
        "navigation_goal_cell",
        lambda _role, **_kwargs: goal[0],
    )
    monkeypatch.setattr(
        env,
        "navigation_goal_distance_pixels",
        lambda _role, **_kwargs: distance[0],
    )

    for _ in range(29):
        env.step(0, 0, chaser_guarded=True)

    assert env.navigation_snapshot("chaser")["no_progress_frames"] == 29

    goal[0] = (6, 1)
    distance[0] = 200.0
    env.step(0, 0, chaser_guarded=True)

    guard = env.navigation_guards["chaser"]
    assert guard.progress_goal == (6, 1)
    assert guard.progress_reference == 200.0
    assert guard.no_progress_frames == 0
    assert guard.recovery_triggers == 0
