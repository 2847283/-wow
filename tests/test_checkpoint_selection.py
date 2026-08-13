"""Direct tests for compatible same-generation checkpoint selection."""
import json
import subprocess
from types import SimpleNamespace


def _summary(
        *, capture=0.0, survival=0.0, wall=0.0,
        stagnation=0.0, visits=10.0, progress=100.0,
        wall_event=0.0, abab_event=0.0, recovery=0.0,
        blocked_30=0.0, max_recovery=0):
    return SimpleNamespace(
        chaser_capture_rate=capture,
        runner_survival_rate=survival,
        chaser_wall_rate=wall,
        runner_wall_rate=wall,
        chaser_stagnation_rate=stagnation,
        runner_stagnation_rate=stagnation,
        chaser_visited_cells=visits,
        runner_visited_cells=visits,
        chaser_route_progress=progress,
        runner_route_progress=progress,
        chaser_wall_event_rate=wall_event,
        runner_wall_event_rate=wall_event,
        chaser_abab_event_rate=abab_event,
        runner_abab_event_rate=abab_event,
        chaser_recovery_dependency_rate=recovery,
        runner_recovery_dependency_rate=recovery,
        chaser_blocked_30_rate=blocked_30,
        runner_blocked_30_rate=blocked_30,
        chaser_max_recovery_frames=max_recovery,
        runner_max_recovery_frames=max_recovery,
        to_dict=lambda: {
            "capture_rate": capture,
            "survival_rate": survival,
        },
    )


def _versioned_diagnostics_path(root, selection, maze_count=24):
    return (
        root
        / "metadata"
        / f"selection-work-v{selection.SUITE_VERSION}"
        / f"candidate-protocol-{selection.SELECTION_CANDIDATE_PROTOCOL_VERSION}"
        / f"seed-{selection.SELECTION_SEED}-maps-{maze_count}"
        / "selection-diagnostics.json"
    )


def test_relaxed_self_play_survival_band_is_25_to_50_percent():
    import src.checkpoint_selection as selection

    def gate_for(self_play_survival):
        return selection.selection_gate_results(
            {
                "chaser_vs_random": _summary(capture=1.0),
                "route_greedy_vs_runner": _summary(survival=0.25),
                "ai_self_play": _summary(survival=self_play_survival),
            },
            baseline_random_capture=1.0,
        )

    assert gate_for(0.25)["checks"]["self_play_runner_survival"] is True
    assert gate_for(0.50)["checks"]["self_play_runner_survival"] is True
    assert gate_for(5 / 24)["checks"]["self_play_runner_survival"] is False
    assert gate_for(13 / 24)["checks"]["self_play_runner_survival"] is False
    assert gate_for(0.25)["thresholds"]["self_play_runner_survival"] == [
        0.25,
        0.50,
    ]


def test_relaxed_abab_event_rate_allows_two_of_twenty_four_episodes():
    import src.checkpoint_selection as selection

    def gate_for(abab_rate):
        return selection.selection_gate_results(
            {
                "chaser_vs_random": _summary(capture=1.0),
                "route_greedy_vs_runner": _summary(
                    survival=0.25,
                    abab_event=abab_rate,
                ),
                "ai_self_play": _summary(
                    survival=0.25,
                    abab_event=abab_rate,
                ),
            },
            baseline_random_capture=1.0,
        )

    assert gate_for(2 / 24)["checks"]["abab_events"] is True
    assert gate_for(3 / 24)["checks"]["abab_events"] is False
    assert gate_for(2 / 24)["thresholds"]["abab_event_rate_max"] == 0.10


def test_select_best_keeps_roles_from_one_generation(monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

    monkeypatch.setattr(selection, "_validate_selectable_run", lambda _root: {})
    monkeypatch.setattr(selection, "committed_generations", lambda _root: (0, 1))
    monkeypatch.setattr(
        selection,
        "load_generation",
        lambda _root, generation: (
            {
                "chaser_champion": f"chaser-{generation}",
                "runner_champion": f"runner-{generation}",
            },
            {
                "files": {
                    "chaser_champion": {"sha256": f"c{generation}"},
                    "runner_champion": {"sha256": f"r{generation}"},
                },
            },
        ),
    )
    monkeypatch.setattr(selection, "make_selection_suite", lambda *_args, **_kwargs: ["selection"])
    monkeypatch.setattr(selection, "maze_fingerprint", lambda value: value)

    def fake_evaluate(_mazes, bundle, **_kwargs):
        generation = int(bundle.chaser.rsplit("-", 1)[1])
        if generation == 0:
            chaser = _summary(capture=1.0, wall=0.0)
            runner = _summary(survival=0.2, wall=0.4, stagnation=0.5)
            self_play = _summary(survival=0.5)
        else:
            chaser = _summary(capture=0.7, wall=0.05)
            runner = _summary(survival=0.3, wall=0.05, stagnation=0.1)
            self_play = _summary(survival=0.5)
        return {
            "chaser_vs_stationary": chaser,
            "chaser_vs_random": chaser,
            "route_greedy_vs_runner": runner,
            "ai_self_play": self_play,
        }

    monkeypatch.setattr(selection, "evaluate_bundle", fake_evaluate)

    metadata = selection.select_best(
        tmp_path,
        maze_count=24,
        baseline_random_capture=0.7,
    )

    assert metadata["generation"] == 1
    assert metadata["chaser_sha256"] == "c1"
    assert metadata["runner_sha256"] == "r1"
    assert metadata["schema_version"] == 2
    assert metadata["selection_gate_policy"] == (
        "balanced-challenge-self-25-50-abab-10-v3"
    )
    assert metadata["hard_gates"]["passed"] is True
    assert (tmp_path / "metadata" / "selection.json").is_file()


def test_failed_hard_gates_do_not_write_selection(monkeypatch, tmp_path):
    import pytest
    import src.checkpoint_selection as selection

    monkeypatch.setattr(selection, "_validate_selectable_run", lambda _root: {})
    monkeypatch.setattr(selection, "committed_generations", lambda _root: (0,))
    monkeypatch.setattr(
        selection,
        "load_generation",
        lambda _root, _generation: (
            {"chaser_champion": "c", "runner_champion": "r"},
            {
                "sensor_version": "runner-tactical-gain-v4",
                "files": {
                    "chaser_champion": {"sha256": "c0"},
                    "runner_champion": {"sha256": "r0"},
                },
            },
        ),
    )
    monkeypatch.setattr(selection, "make_selection_suite", lambda *_a, **_k: ["m"])
    monkeypatch.setattr(selection, "maze_fingerprint", lambda value: value)
    failed_runner = _summary(survival=0.1)
    monkeypatch.setattr(
        selection,
        "evaluate_bundle",
        lambda *_a, **_k: {
            "chaser_vs_stationary": _summary(capture=0.8),
            "chaser_vs_random": _summary(capture=0.8),
            "route_greedy_vs_runner": failed_runner,
            "ai_self_play": _summary(survival=0.5),
        },
    )

    legacy_diagnostics = tmp_path / "metadata" / "selection-diagnostics.json"
    legacy_diagnostics.parent.mkdir(parents=True)
    legacy_diagnostics.write_bytes(b"preserved-v28-diagnostics")

    with pytest.raises(selection.SelectionGateError, match="hard gates"):
        selection.select_best(
            tmp_path,
            maze_count=24,
            baseline_random_capture=0.8,
        )

    assert not (tmp_path / "metadata" / "selection.json").exists()
    assert legacy_diagnostics.read_bytes() == b"preserved-v28-diagnostics"
    diagnostics = _versioned_diagnostics_path(tmp_path, selection)
    assert diagnostics.is_file()
    assert json.loads(diagnostics.read_text(encoding="utf-8"))[
        "selection_gate_policy"
    ] == "balanced-challenge-self-25-50-abab-10-v3"


def test_select_best_can_choose_a_declared_same_generation_anchor_variant(
        monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

    monkeypatch.setattr(selection, "_validate_selectable_run", lambda _root: {})
    monkeypatch.setattr(selection, "committed_generations", lambda _root: (4,))
    monkeypatch.setattr(
        selection,
        "load_generation",
        lambda _root, _generation: (
            {
                "chaser_champion": "champion-chaser-4",
                "runner_champion": "champion-runner-4",
                "chaser_navigation_anchor": "anchor-chaser-4",
                "runner_navigation_anchor": "anchor-runner-4",
            },
            {
                "sensor_version": "nonbacktracking-gain-policy-v20",
                "files": {
                    "chaser_champion": {"sha256": "c4"},
                    "runner_champion": {"sha256": "r4"},
                    "chaser_navigation_anchor": {"sha256": "ac4"},
                    "runner_navigation_anchor": {"sha256": "ar4"},
                },
            },
        ),
    )
    monkeypatch.setattr(
        selection,
        "make_selection_suite",
        lambda *_args, **_kwargs: ["selection"],
    )
    monkeypatch.setattr(selection, "maze_fingerprint", lambda value: value)

    def fake_evaluate(_mazes, bundle, **_kwargs):
        anchor = bundle.chaser == "anchor-chaser-4"
        return {
            "chaser_vs_stationary": _summary(capture=1.0),
            "chaser_vs_random": _summary(capture=1.0),
            "route_greedy_vs_runner": _summary(survival=0.5),
            "ai_self_play": _summary(survival=0.5 if anchor else 0.1),
        }

    monkeypatch.setattr(selection, "evaluate_bundle", fake_evaluate)

    metadata = selection.select_best(
        tmp_path,
        maze_count=24,
        baseline_random_capture=0.7,
    )

    assert metadata["generation"] == 4
    assert metadata["candidate_variant"] == "navigation-anchor-chaser"
    assert metadata["chaser_source"] == "chaser_navigation_anchor"
    assert metadata["runner_source"] == "runner_champion"
    assert metadata["chaser_sha256"] == "ac4"
    assert metadata["runner_sha256"] == "r4"
    diagnostics = json.loads(
        _versioned_diagnostics_path(tmp_path, selection).read_text(
            encoding="utf-8",
        )
    )
    assert [candidate["candidate_variant"] for candidate in diagnostics[
        "candidates"
    ]] == ["champion-pair", "navigation-anchor-chaser"]


def test_protocol_v5_predeclares_same_generation_self_runner_variants():
    from src.checkpoint_io import (
        available_selection_variants,
        resolve_generation_pair,
    )
    import src.checkpoint_selection as selection

    values = {
        "chaser_champion": "champion-chaser",
        "runner_champion": "champion-runner",
        "chaser_navigation_anchor": "anchor-chaser",
        "runner_self_champion": "self-runner",
        "runner_route_champion": "route-runner",
        "runner_balanced_route_champion": "balanced-route-runner",
    }
    manifest = {
        "files": {
            name: {"sha256": f"sha-{name}"}
            for name in values
        },
    }

    assert selection.SELECTION_CANDIDATE_PROTOCOL_VERSION == 5
    assert available_selection_variants(values, manifest) == (
        "champion-pair",
        "navigation-anchor-chaser",
        "self-runner",
        "navigation-anchor-chaser-self-runner",
        "route-runner",
        "navigation-anchor-chaser-route-runner",
        "balanced-route-runner",
        "navigation-anchor-chaser-balanced-route-runner",
    )
    self_runner = resolve_generation_pair(
        values,
        manifest,
        "navigation-anchor-chaser-self-runner",
    )
    assert self_runner[:4] == (
        "anchor-chaser",
        "self-runner",
        "chaser_navigation_anchor",
        "runner_self_champion",
    )
    assert self_runner[4:] == (
        "sha-chaser_navigation_anchor",
        "sha-runner_self_champion",
    )
    resolved = resolve_generation_pair(
        values,
        manifest,
        "navigation-anchor-chaser-route-runner",
    )
    assert resolved[:4] == (
        "anchor-chaser",
        "route-runner",
        "chaser_navigation_anchor",
        "runner_route_champion",
    )
    assert resolved[4:] == (
        "sha-chaser_navigation_anchor",
        "sha-runner_route_champion",
    )
    balanced = resolve_generation_pair(
        values,
        manifest,
        "navigation-anchor-chaser-balanced-route-runner",
    )
    assert balanced[:4] == (
        "anchor-chaser",
        "balanced-route-runner",
        "chaser_navigation_anchor",
        "runner_balanced_route_champion",
    )
    assert balanced[4:] == (
        "sha-chaser_navigation_anchor",
        "sha-runner_balanced_route_champion",
    )


def test_old_generation_without_route_specialist_exposes_only_old_variants():
    from src.checkpoint_io import available_selection_variants

    values = {
        "chaser_champion": "chaser",
        "runner_champion": "runner",
        "chaser_navigation_anchor": "anchor",
    }
    manifest = {
        "files": {name: {"sha256": f"sha-{name}"} for name in values},
    }

    assert available_selection_variants(values, manifest) == (
        "champion-pair",
        "navigation-anchor-chaser",
    )


def test_protocol_v5_deduplicates_equal_self_runner_pairs_within_generation():
    from src.checkpoint_selection import _deduplicated_selection_variants

    values = {
        "chaser_champion": "chaser",
        "chaser_navigation_anchor": "anchor",
        "runner_champion": "runner",
        "runner_self_champion": "runner-self-copy",
        "runner_route_champion": "runner-copy",
        "runner_balanced_route_champion": "balanced",
    }
    manifest = {
        "files": {
            "chaser_champion": {"sha256": "chaser-sha"},
            "chaser_navigation_anchor": {"sha256": "anchor-sha"},
            "runner_champion": {"sha256": "same-runner-sha"},
            "runner_self_champion": {"sha256": "same-runner-sha"},
            "runner_route_champion": {"sha256": "same-runner-sha"},
            "runner_balanced_route_champion": {"sha256": "balanced-sha"},
        },
    }

    variants, equivalent = _deduplicated_selection_variants(values, manifest)

    assert variants == (
        "champion-pair",
        "navigation-anchor-chaser",
        "balanced-route-runner",
        "navigation-anchor-chaser-balanced-route-runner",
    )
    assert equivalent == {
        "champion-pair": ["self-runner", "route-runner"],
        "navigation-anchor-chaser": [
            "navigation-anchor-chaser-self-runner",
            "navigation-anchor-chaser-route-runner",
        ],
        "balanced-route-runner": [],
        "navigation-anchor-chaser-balanced-route-runner": [],
    }


def test_old_generation_without_self_or_balanced_exposes_four_variants():
    from src.checkpoint_io import available_selection_variants

    values = {
        "chaser_champion": "chaser",
        "runner_champion": "runner",
        "chaser_navigation_anchor": "anchor",
        "runner_route_champion": "route",
    }
    manifest = {
        "files": {name: {"sha256": f"sha-{name}"} for name in values},
    }

    assert available_selection_variants(values, manifest) == (
        "champion-pair",
        "navigation-anchor-chaser",
        "route-runner",
        "navigation-anchor-chaser-route-runner",
    )


def test_schema_v2_selection_requires_twenty_four_maps(tmp_path):
    import pytest
    import src.checkpoint_selection as selection

    with pytest.raises(ValueError, match="at least 24"):
        selection.select_best(
            tmp_path,
            maze_count=23,
            baseline_random_capture=0.5,
        )


def test_selection_rejects_non_frozen_seed_before_writing(tmp_path):
    import pytest
    import src.checkpoint_selection as selection

    with pytest.raises(ValueError, match="frozen seed 2026080272"):
        selection.select_best(
            tmp_path,
            seed=2026080212,
            baseline_random_capture=0.5,
        )
    assert not (tmp_path / "metadata").exists()


def test_selectable_run_requires_current_behavior_identity(monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

    seen = {}

    def fake_load(root, **expectations):
        seen["root"] = root
        seen.update(expectations)
        return {"generation": 1}

    monkeypatch.setattr(selection, "load_run_manifest", fake_load)

    assert selection._validate_selectable_run(tmp_path) == {"generation": 1}
    assert seen["expected_state_version"] == selection.STATE_VERSION
    assert seen["expected_sensor_version"] == selection.CURRENT_SENSOR_VERSION
    assert seen["expected_maze_version"] == selection.MAZE_VERSION
    assert len(seen["expected_behavior_config_sha256"]) == 64


def test_selection_diagnostics_are_immutable_but_identical_retry_is_noop(
        tmp_path):
    import pytest
    import src.checkpoint_selection as selection

    path = tmp_path / "selection-diagnostics.json"
    selection._write_immutable_json({"value": (1, 2)}, path, label="diagnostics")
    original = path.read_bytes()
    selection._write_immutable_json({"value": (1, 2)}, path, label="diagnostics")
    assert path.read_bytes() == original

    with pytest.raises(FileExistsError, match="different content"):
        selection._write_immutable_json(
            {"value": (2, 1)},
            path,
            label="diagnostics",
        )
    assert path.read_bytes() == original


def test_selection_worker_retries_until_an_atomic_result_exists(tmp_path):
    import src.checkpoint_selection as selection

    result_path = tmp_path / "gen0.json"
    launches = []

    def launch(command):
        launches.append(command)
        if len(launches) == 2:
            result_path.write_text(
                json.dumps({"kind": "generation", "generation": 0}),
                encoding="utf-8",
            )
            return subprocess.CompletedProcess(command, 0)
        return subprocess.CompletedProcess(command, 1)

    result = selection._run_worker_until_result(
        result_path,
        ["selection-worker", "gen0"],
        lambda value: value.get("generation") == 0,
        launch=launch,
        max_retries=3,
    )

    assert result["kind"] == "generation"
    assert len(launches) == 2


def test_selection_worker_reuses_a_valid_committed_result(tmp_path):
    import src.checkpoint_selection as selection

    result_path = tmp_path / "baseline.json"
    result_path.write_text(
        json.dumps({"kind": "baseline", "seed": 2026071902}),
        encoding="utf-8",
    )

    result = selection._run_worker_until_result(
        result_path,
        ["selection-worker", "baseline"],
        lambda value: value.get("kind") == "baseline",
        launch=lambda _command: (_ for _ in ()).throw(
            AssertionError("valid committed work must not be relaunched")
        ),
    )

    assert result["seed"] == 2026071902


def test_selection_worker_commits_the_exact_candidate_variant(
        monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

    run_root = tmp_path / "run"
    result_path = tmp_path / "anchor-result.json"
    monkeypatch.setattr(
        selection,
        "make_selection_suite",
        lambda *_args, **_kwargs: ["maze"],
    )
    monkeypatch.setattr(selection, "maze_fingerprint", lambda maze: maze)
    monkeypatch.setattr(
        selection,
        "load_generation",
        lambda _root, _generation: (
            {
                "chaser_champion": "champion-chaser",
                "runner_champion": "champion-runner",
                "chaser_navigation_anchor": "anchor-chaser",
            },
            {
                "sensor_version": "nonbacktracking-gain-policy-v20",
                "files": {
                    "chaser_champion": {"sha256": "champion-hash"},
                    "runner_champion": {"sha256": "runner-hash"},
                    "chaser_navigation_anchor": {"sha256": "anchor-hash"},
                },
            },
        ),
    )
    seen = {}

    def fake_evaluate(_mazes, bundle, **_kwargs):
        seen["pair"] = bundle.chaser, bundle.runner
        return {
            "chaser_vs_stationary": _summary(capture=1.0),
            "chaser_vs_random": _summary(capture=1.0),
            "route_greedy_vs_runner": _summary(survival=0.5),
            "ai_self_play": _summary(survival=0.5),
        }

    monkeypatch.setattr(selection, "evaluate_bundle", fake_evaluate)

    selection._run_selection_worker(
        run_root=run_root,
        result_path=result_path,
        seed=2026080212,
        maze_count=24,
        generation=4,
        candidate_variant="navigation-anchor-chaser",
        baseline_run_root=None,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert seen["pair"] == ("anchor-chaser", "champion-runner")
    assert payload["available"] is True
    assert payload["candidate_protocol_version"] == 5
    assert payload["candidate_variant"] == "navigation-anchor-chaser"
    assert payload["chaser_source"] == "chaser_navigation_anchor"
    assert payload["runner_source"] == "runner_champion"
    assert payload["chaser_sha256"] == "anchor-hash"
    assert payload["runner_sha256"] == "runner-hash"

    command = selection._selection_worker_command(
        run_root=run_root,
        result_path=result_path,
        seed=2026080212,
        maze_count=24,
        generation=4,
        candidate_variant="navigation-anchor-chaser",
    )
    assert command[command.index("--candidate-variant") + 1] == (
        "navigation-anchor-chaser"
    )


def test_selection_worker_commits_self_runner_source_checksums(
        monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

    run_root = tmp_path / "run"
    result_path = tmp_path / "self-runner-result.json"
    monkeypatch.setattr(
        selection,
        "make_selection_suite",
        lambda *_args, **_kwargs: ["maze"],
    )
    monkeypatch.setattr(selection, "maze_fingerprint", lambda maze: maze)
    monkeypatch.setattr(
        selection,
        "load_generation",
        lambda _root, _generation: (
            {
                "chaser_champion": "champion-chaser",
                "runner_champion": "champion-runner",
                "chaser_navigation_anchor": "anchor-chaser",
                "runner_self_champion": "self-runner",
            },
            {
                "sensor_version": "projected-threat-suppression-policy-v27",
                "files": {
                    "chaser_champion": {"sha256": "champion-hash"},
                    "runner_champion": {"sha256": "runner-hash"},
                    "chaser_navigation_anchor": {"sha256": "anchor-hash"},
                    "runner_self_champion": {"sha256": "self-hash"},
                },
            },
        ),
    )
    seen = {}

    def fake_evaluate(_mazes, bundle, **_kwargs):
        seen["pair"] = bundle.chaser, bundle.runner
        return {
            "chaser_vs_stationary": _summary(capture=1.0),
            "chaser_vs_random": _summary(capture=1.0),
            "route_greedy_vs_runner": _summary(survival=0.5),
            "ai_self_play": _summary(survival=0.5),
        }

    monkeypatch.setattr(selection, "evaluate_bundle", fake_evaluate)

    selection._run_selection_worker(
        run_root=run_root,
        result_path=result_path,
        seed=2026080241,
        maze_count=24,
        generation=4,
        candidate_variant="navigation-anchor-chaser-self-runner",
        baseline_run_root=None,
    )

    payload = json.loads(result_path.read_text(encoding="utf-8"))
    assert seen["pair"] == ("anchor-chaser", "self-runner")
    assert payload["candidate_protocol_version"] == 5
    assert payload["candidate_variant"] == (
        "navigation-anchor-chaser-self-runner"
    )
    assert payload["chaser_source"] == "chaser_navigation_anchor"
    assert payload["runner_source"] == "runner_self_champion"
    assert payload["chaser_sha256"] == "anchor-hash"
    assert payload["runner_sha256"] == "self-hash"
