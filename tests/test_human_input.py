"""Behavior tests for last-pressed human movement buffering."""


def test_last_pressed_direction_wins_and_blocked_choice_falls_back():
    from src.human_input import HumanInputBuffer

    inputs = HumanInputBuffer(turn_buffer_frames=6)
    assert inputs.decide({4}, [4], {0, 4}) == 4
    assert inputs.decide({1, 4}, [1], {0, 4}) == 4
    assert inputs.decide({1, 4}, [], {0, 1, 4}) == 1


def test_quick_tap_is_retained_for_exactly_six_frames():
    from src.human_input import HumanInputBuffer

    inputs = HumanInputBuffer(turn_buffer_frames=6)
    actions = [inputs.decide(set(), [3], {0, 3})]
    actions.extend(inputs.decide(set(), [], {0, 3}) for _ in range(6))

    assert actions[:6] == [3] * 6
    assert actions[6] == 0
