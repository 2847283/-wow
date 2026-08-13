"""Direct tests for behavior metrics and one-shot final evaluation reports."""
import json
import random
from types import SimpleNamespace

import pytest

from src.controller import ActionDecision
from src.maze import generate_corridor_maze


def test_run_match_reports_wall_stagnation_and_visited_cells():
    from src.performance_eval import run_match

    maze = generate_corridor_maze(random.Random(4))
    result = run_match(lambda _env: 3, lambda _env: 0, maze)

    assert result.chaser_wall_rate > 0.9
    assert result.chaser_stagnation_rate > 0.9
    assert result.chaser_visited_cells == 1
    assert result.runner_visited_cells == 1


def test_pair_summary_contains_required_behavior_metrics():
    from src.performance_eval import _evaluate_pair

    mazes = [generate_corridor_maze(random.Random(5))]
    summary = _evaluate_pair(mazes, lambda _env: 4, lambda _env: 0)
    payload = summary.to_dict()

    assert set(payload) >= {
        "games",
        "capture_rate",
        "survival_rate",
        "mean_frames",
        "mean_closest_distance",
        "mean_final_distance",
        "chaser_wall_rate",
        "runner_wall_rate",
        "chaser_stagnation_rate",
        "runner_stagnation_rate",
        "chaser_visited_cells",
        "runner_visited_cells",
        "chaser_route_progress",
        "runner_route_progress",
        "chaser_wall_event_rate",
        "runner_wall_event_rate",
        "chaser_abab_event_rate",
        "runner_abab_event_rate",
        "chaser_recovery_dependency_rate",
        "runner_recovery_dependency_rate",
        "chaser_blocked_30_rate",
        "runner_blocked_30_rate",
        "chaser_max_recovery_frames",
        "runner_max_recovery_frames",
        "chaser_max_actual_blocked_streak",
        "runner_max_actual_blocked_streak",
    }


def test_final_report_is_write_once(tmp_path):
    from src.performance_eval import persist_final_report

    path = tmp_path / "final.json"
    first = {"suite": "final", "maps": 48, "result": "first"}
    persist_final_report(path, first)

    with pytest.raises(FileExistsError, match="already exists"):
        persist_final_report(path, {"result": "second"})

    assert json.loads(path.read_text(encoding="utf-8")) == first


def test_final_report_records_the_selected_pair_variant(monkeypatch, tmp_path):
    import src.performance_eval as performance

    selection = {
        "schema_version": 2,
        "suite_version": performance.SUITE_VERSION,
        "selection_seed": performance.SELECTION_SEED,
        "maze_count": 24,
        "generation": 4,
        "candidate_protocol_version": 5,
        "selection_gate_policy": performance.SELECTION_GATE_POLICY,
        "candidate_variant": "navigation-anchor-chaser",
        "chaser_source": "chaser_navigation_anchor",
        "runner_source": "runner_champion",
        "chaser_sha256": "anchor-hash",
        "runner_sha256": "runner-hash",
        "run_id": tmp_path.name,
        "hard_gates": {"passed": True},
    }
    selection_path = tmp_path / "metadata" / "selection.json"
    selection_path.parent.mkdir(parents=True)
    selection_path.write_text(json.dumps(selection), encoding="utf-8")
    selected = SimpleNamespace(generation=4, label="selected")
    monkeypatch.setattr(performance, "bundle_from_run", lambda _root: selected)
    monkeypatch.setattr(
        performance,
        "_legacy_bundle",
        lambda use_best: SimpleNamespace(label=f"legacy-{use_best}"),
    )
    monkeypatch.setattr(performance, "make_final_suite", lambda *_a, **_k: ["m"])
    monkeypatch.setattr(performance, "maze_fingerprint", lambda maze: maze)
    monkeypatch.setattr(
        performance,
        "evaluate_bundle",
        lambda _mazes, bundle, **_kwargs: {"label": bundle.label},
    )
    monkeypatch.setattr(performance, "_serialized", lambda summaries: summaries)
    current_behavior = performance.behavior_config_sha256(
        state_version=9,
        manifest_version=1,
    )
    monkeypatch.setattr(
        performance,
        "load_run_manifest",
        lambda *_args, **_kwargs: {
            "state_version": 9,
            "manifest_version": 1,
            "behavior_config_sha256": current_behavior,
        },
    )

    report = performance.run_final_evaluation(
        tmp_path,
        maze_count=48,
        seed=performance.FINAL_TEST_SEED,
    )

    assert report["selected_pair"] == {
        "candidate_protocol_version": 5,
        "selection_gate_policy": performance.SELECTION_GATE_POLICY,
        "candidate_variant": "navigation-anchor-chaser",
        "chaser_source": "chaser_navigation_anchor",
        "runner_source": "runner_champion",
        "chaser_sha256": "anchor-hash",
        "runner_sha256": "runner-hash",
    }


def test_final_rejects_selection_from_an_older_candidate_protocol():
    from src.evaluation_suites import SELECTION_SEED, SUITE_VERSION
    from src.performance_eval import validate_final_selection

    with pytest.raises(RuntimeError, match="candidate protocol v5"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": SUITE_VERSION,
            "selection_seed": SELECTION_SEED,
            "maze_count": 24,
            "candidate_protocol_version": 2,
            "hard_gates": {"passed": True},
        })


def test_final_rejects_protocol5_selection_without_explicit_pair_sources():
    from src.evaluation_suites import SELECTION_SEED, SUITE_VERSION
    from src.performance_eval import validate_final_selection

    with pytest.raises(RuntimeError, match="candidate variant and sources"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": SUITE_VERSION,
            "selection_seed": SELECTION_SEED,
            "maze_count": 24,
            "candidate_protocol_version": 5,
            "hard_gates": {"passed": True},
        })


def test_final_rejects_selection_without_current_gate_policy():
    from src.evaluation_suites import SELECTION_SEED, SUITE_VERSION
    from src.performance_eval import validate_final_selection

    with pytest.raises(RuntimeError, match="selection gate policy"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": SUITE_VERSION,
            "selection_seed": SELECTION_SEED,
            "maze_count": 24,
            "candidate_protocol_version": 5,
            "candidate_variant": "champion-pair",
            "chaser_source": "chaser_champion",
            "runner_source": "runner_champion",
            "hard_gates": {"passed": True},
        })


@pytest.mark.parametrize(
    "pair",
    [
        ("unknown-variant", "chaser_champion", "runner_champion"),
        ("self-runner", "chaser_champion", "runner_champion"),
    ],
)
def test_final_rejects_unknown_or_mismatched_pair_sources(pair):
    from src.evaluation_suites import SELECTION_SEED, SUITE_VERSION
    from src.performance_eval import validate_final_selection

    variant, chaser_source, runner_source = pair
    with pytest.raises(RuntimeError, match="candidate variant and sources"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": SUITE_VERSION,
            "selection_seed": SELECTION_SEED,
            "maze_count": 24,
            "candidate_protocol_version": 5,
            "candidate_variant": variant,
            "chaser_source": chaser_source,
            "runner_source": runner_source,
            "hard_gates": {"passed": True},
        })


def test_final_rejects_selection_for_a_different_run():
    from src.evaluation_suites import SELECTION_SEED, SUITE_VERSION
    from src.performance_eval import validate_final_selection

    with pytest.raises(RuntimeError, match="same run"):
        validate_final_selection(
            {
                "schema_version": 2,
                "suite_version": SUITE_VERSION,
                "selection_seed": SELECTION_SEED,
                "maze_count": 24,
                "candidate_protocol_version": 5,
                "candidate_variant": "champion-pair",
                "chaser_source": "chaser_champion",
                "runner_source": "runner_champion",
                "selection_gate_policy": (
                    "balanced-challenge-self-25-50-abab-10-v3"
                ),
                "run_id": "different-run",
                "hard_gates": {"passed": True},
            },
            expected_run_id="target-run",
        )


def test_final_rejects_run_with_noncurrent_behavior_identity(
        monkeypatch, tmp_path,
        ):
    import src.performance_eval as performance

    selection = {
        "schema_version": 2,
        "suite_version": performance.SUITE_VERSION,
        "selection_seed": performance.SELECTION_SEED,
        "maze_count": 24,
        "generation": 0,
        "candidate_protocol_version": 5,
        "selection_gate_policy": performance.SELECTION_GATE_POLICY,
        "candidate_variant": "champion-pair",
        "chaser_source": "chaser_champion",
        "runner_source": "runner_champion",
        "run_id": tmp_path.name,
        "hard_gates": {"passed": True},
    }
    selection_path = tmp_path / "metadata" / "selection.json"
    selection_path.parent.mkdir(parents=True)
    selection_path.write_text(json.dumps(selection), encoding="utf-8")
    monkeypatch.setattr(
        performance,
        "load_run_manifest",
        lambda *_args, **_kwargs: {
            "state_version": 9,
            "manifest_version": 1,
            "behavior_config_sha256": "old-behavior",
        },
        raising=False,
    )

    with pytest.raises(RuntimeError, match="current behavior identity"):
        performance.run_final_evaluation(
            tmp_path,
            seed=performance.FINAL_TEST_SEED,
        )


def test_final_rejects_non_frozen_seed_before_creating_report(tmp_path):
    from src.performance_eval import run_final_evaluation

    with pytest.raises(ValueError, match="frozen seed 2026080273"):
        run_final_evaluation(tmp_path, seed=2026071903)
    assert not (tmp_path / "evaluations").exists()


def test_run_match_guards_network_decisions_but_not_integer_scripts():
    from src.performance_eval import run_match

    maze = generate_corridor_maze(random.Random(8))
    neural = ActionDecision(
        action=4,
        requested_action=1,
        attempted_wall=True,
    )
    guarded = run_match(lambda _env: neural, lambda _env: 0, maze)
    scripted = run_match(lambda _env: 4, lambda _env: 0, maze)

    assert guarded.chaser_recovery_triggers > 0
    assert scripted.chaser_recovery_triggers == 0


def test_run_match_sets_role_versions_before_first_policy_call():
    from src.performance_eval import run_match
    from src.sensors import (
        CURRENT_SENSOR_VERSION,
        DUAL_ACTION_STATE_SENSOR_VERSION,
    )

    seen = []

    def chaser(env):
        seen.append(dict(env.sensor_versions))
        return 4

    run_match(
        chaser,
        lambda _env: 0,
        generate_corridor_maze(random.Random(9)),
        chaser_sensor_version=CURRENT_SENSOR_VERSION,
        runner_sensor_version=DUAL_ACTION_STATE_SENSOR_VERSION,
    )

    assert seen
    assert seen[0] == {
        "chaser": CURRENT_SENSOR_VERSION,
        "runner": DUAL_ACTION_STATE_SENSOR_VERSION,
    }


def test_controller_policy_versions_nonstationary_semantics():
    from src.performance_eval import _controller_policy
    from src.sensors import (
        CENTER_AWARE_EXIT_SENSOR_VERSION,
        CURRENT_SENSOR_VERSION,
        NONSTATIONARY_POLICY_SENSOR_VERSION,
    )

    class RecordingController:
        def __init__(self):
            self.flags = []

        def decide(self, _obs, _legal, *, allow_stationary):
            self.flags.append(allow_stationary)
            return ActionDecision(4, 4, False)

    class FakeEnv:
        def sense(self, _role, *, sensor_version):
            return [sensor_version]

        def legal_actions(self, _role, *, sensor_version=None):
            return {0, 4}

    controller = RecordingController()
    env = FakeEnv()
    _controller_policy(
        controller, "runner", sensor_version=CURRENT_SENSOR_VERSION,
    )(env)
    _controller_policy(
        controller,
        "runner",
        sensor_version=NONSTATIONARY_POLICY_SENSOR_VERSION,
    )(env)
    _controller_policy(
        controller, "runner", sensor_version=CENTER_AWARE_EXIT_SENSOR_VERSION,
    )(env)

    assert controller.flags == [False, False, True]


def test_final_requires_frozen_passed_schema_v2_selection():
    from src.performance_eval import validate_final_selection

    with pytest.raises(RuntimeError, match="schema v2"):
        validate_final_selection({"schema_version": 1})
    with pytest.raises(RuntimeError, match="hard gates"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": 2,
            "hard_gates": {"passed": False},
        })

    with pytest.raises(RuntimeError, match="suite v30"):
        validate_final_selection({
            "schema_version": 2,
            "suite_version": 2,
            "selection_seed": 2026071902,
            "maze_count": 24,
            "hard_gates": {"passed": True},
        })

    validate_final_selection({
        "schema_version": 2,
        "suite_version": 30,
        "selection_seed": 2026080272,
        "maze_count": 24,
        "candidate_protocol_version": 5,
        "selection_gate_policy": (
            "balanced-challenge-self-25-50-abab-10-v3"
        ),
        "candidate_variant": "champion-pair",
        "chaser_source": "chaser_champion",
        "runner_source": "runner_champion",
        "hard_gates": {"passed": True},
    })


def test_development_evaluation_loads_one_requested_generation(monkeypatch):
    import src.performance_eval as performance

    captured = {}
    monkeypatch.setattr(
        performance,
        "load_generation",
        lambda _root, generation: (
            {"chaser_champion": "c", "runner_champion": "r"},
            {"sensor_version": "runner-tactical-gain-v4"},
        ),
    )
    monkeypatch.setattr(
        performance,
        "make_development_suite",
        lambda count, seed: [f"maze-{count}-{seed}"],
    )

    def fake_evaluate(mazes, bundle, *, seed):
        captured.update({"mazes": mazes, "bundle": bundle, "seed": seed})
        return {"ok": "summary"}

    monkeypatch.setattr(performance, "evaluate_bundle", fake_evaluate)

    result = performance.evaluate_run_generation(
        "run-root",
        generation=7,
        maze_count=12,
        seed=2026071901,
    )

    assert result == {"ok": "summary"}
    assert captured["bundle"].generation == 7
    assert captured["bundle"].sensor_version == "runner-tactical-gain-v4"


def test_development_evaluation_can_force_a_versioned_sensor(monkeypatch):
    import src.performance_eval as performance

    captured = {}
    monkeypatch.setattr(
        performance,
        "load_generation",
        lambda _root, _generation: (
            {"chaser_champion": "c", "runner_champion": "r"},
            {"sensor_version": "action-history-policy-v13"},
        ),
    )
    monkeypatch.setattr(
        performance,
        "make_development_suite",
        lambda count, seed: [f"maze-{count}-{seed}"],
    )

    def fake_evaluate(_mazes, bundle, *, seed):
        captured.update({"bundle": bundle, "seed": seed})
        return {"ok": "summary"}

    monkeypatch.setattr(performance, "evaluate_bundle", fake_evaluate)

    result = performance.evaluate_run_generation(
        "run-root",
        generation=2,
        maze_count=24,
        seed=2026080101,
        sensor_version="cell-traversal-policy-v14",
    )

    assert result == {"ok": "summary"}
    assert captured["bundle"].sensor_version == "cell-traversal-policy-v14"
