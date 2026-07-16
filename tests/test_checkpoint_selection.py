"""Direct tests for compatible same-generation checkpoint selection."""
from types import SimpleNamespace


def _summary(
        *, capture=0.0, survival=0.0, wall=0.0,
        stagnation=0.0, visits=10.0, progress=100.0):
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
        to_dict=lambda: {
            "capture_rate": capture,
            "survival_rate": survival,
        },
    )


def test_select_best_keeps_roles_from_one_generation(monkeypatch, tmp_path):
    import src.checkpoint_selection as selection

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

    def fake_evaluate(_mazes, bundle, **_kwargs):
        generation = int(bundle.chaser.rsplit("-", 1)[1])
        if generation == 0:
            chaser = _summary(capture=1.0, wall=0.0)
            runner = _summary(survival=0.2, wall=0.4, stagnation=0.5)
        else:
            chaser = _summary(capture=0.7, wall=0.05)
            runner = _summary(survival=0.8, wall=0.05, stagnation=0.1)
        return {
            "chaser_vs_stationary": chaser,
            "chaser_vs_random": chaser,
            "route_greedy_vs_runner": runner,
            "ai_self_play": runner,
        }

    monkeypatch.setattr(selection, "evaluate_bundle", fake_evaluate)

    metadata = selection.select_best(tmp_path, maze_count=4)

    assert metadata["generation"] == 1
    assert metadata["chaser_sha256"] == "c1"
    assert metadata["runner_sha256"] == "r1"
    assert (tmp_path / "metadata" / "selection.json").is_file()
