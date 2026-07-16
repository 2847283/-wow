"""Select one compatible same-generation chaser/runner pair."""
from __future__ import annotations

from pathlib import Path

from src.checkpoint_io import (
    atomic_json_dump,
    committed_generations,
    load_generation,
)
from src.evaluation_suites import SELECTION_SEED, make_selection_suite
from src.performance_eval import GenomeBundle, evaluate_bundle
from src.sensors import CURRENT_SENSOR_VERSION


def _selection_scores(summaries: dict) -> tuple[float, float, tuple]:
    stationary = summaries["chaser_vs_stationary"]
    random_runner = summaries["chaser_vs_random"]
    greedy = summaries["route_greedy_vs_runner"]
    self_play = summaries["ai_self_play"]

    chaser_score = (
        0.5 * (
            stationary.chaser_capture_rate
            + random_runner.chaser_capture_rate
        )
        + 0.1 * min(
            1.0,
            (
                stationary.chaser_route_progress
                + random_runner.chaser_route_progress
            ) / 2000.0,
        )
        - 0.2 * (
            stationary.chaser_wall_rate
            + random_runner.chaser_wall_rate
        ) / 2.0
        - 0.1 * (
            stationary.chaser_stagnation_rate
            + random_runner.chaser_stagnation_rate
        ) / 2.0
    )
    runner_score = (
        greedy.runner_survival_rate
        + 0.2 * min(1.0, greedy.runner_visited_cells / 50.0)
        + 0.1 * min(1.0, greedy.runner_route_progress / 1000.0)
        - 0.25 * greedy.runner_wall_rate
        - 0.2 * greedy.runner_stagnation_rate
    )
    behavior_penalty = (
        self_play.chaser_wall_rate
        + self_play.runner_wall_rate
        + self_play.chaser_stagnation_rate
        + self_play.runner_stagnation_rate
    )
    key = (
        min(chaser_score, runner_score),
        chaser_score + runner_score,
        -behavior_penalty,
    )
    return chaser_score, runner_score, key


def select_best(
        run_root: str | Path,
        maze_count: int = 24,
        seed: int = SELECTION_SEED,
        generation_count: int | None = None,
        ) -> dict:
    """Evaluate complete generation pairs on selection data only."""
    if maze_count < 1:
        raise ValueError("maze_count must be at least 1")
    root = Path(run_root).resolve()
    generations = list(committed_generations(root))
    if generation_count is not None:
        generations = generations[:generation_count]
    if not generations:
        raise ValueError("no committed generation is available for selection")
    mazes = make_selection_suite(maze_count, seed=seed)
    winner = None

    for generation in generations:
        values, manifest = load_generation(root, generation)
        bundle = GenomeBundle(
            chaser=values["chaser_champion"],
            runner=values["runner_champion"],
            label=f"gen{generation}",
            sensor_version=manifest.get(
                "sensor_version", CURRENT_SENSOR_VERSION,
            ),
            legal_mask=True,
            generation=generation,
        )
        summaries = evaluate_bundle(mazes, bundle, seed=seed)
        chaser_score, runner_score, key = _selection_scores(summaries)
        candidate = {
            "key": (*key, generation),
            "generation": generation,
            "chaser_score": chaser_score,
            "runner_score": runner_score,
            "chaser_sha256": manifest["files"]["chaser_champion"]["sha256"],
            "runner_sha256": manifest["files"]["runner_champion"]["sha256"],
            "metrics": {
                name: summary.to_dict()
                for name, summary in summaries.items()
            },
        }
        if winner is None or candidate["key"] > winner["key"]:
            winner = candidate
        if generation % 10 == 0 or generation == generations[-1]:
            print(
                f"[select-best] evaluated gen{generation}; "
                f"joint-floor={key[0]:.3f}"
            )

    metadata = {
        "schema_version": 1,
        "run_id": root.name,
        "selection_seed": seed,
        "maze_count": len(mazes),
        "evaluated_generations": generations,
        "generation": winner["generation"],
        "chaser_sha256": winner["chaser_sha256"],
        "runner_sha256": winner["runner_sha256"],
        "chaser_score": winner["chaser_score"],
        "runner_score": winner["runner_score"],
        "joint_floor": winner["key"][0],
        "metrics": winner["metrics"],
    }
    output = root / "metadata" / "selection.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    atomic_json_dump(metadata, output)
    print(
        f"[select-best] selected compatible pair gen{metadata['generation']} "
        f"chaser={metadata['chaser_score']:.3f} "
        f"runner={metadata['runner_score']:.3f}"
    )
    return metadata
