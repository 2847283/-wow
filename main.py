"""入口：python main.py [--seed N] [train [代数]|play [chaser|runner]|watch]"""
import argparse
import os
from pathlib import Path
import random
import sys

from config.game_config import GLOBAL_RNG
from src.project_paths import RUNS_ROOT
from src.windows_error_mode import suppress_windows_crash_dialogs


def _suppress_windows_crash_dialogs() -> None:
    """Prevent native Python faults from opening a modal OS error dialog."""
    suppress_windows_crash_dialogs()


def _run_root(args, *, required: bool):
    if args.state_path:
        root = Path(args.state_path).resolve().parent
    elif args.run_id:
        root = RUNS_ROOT / args.run_id
    else:
        from src.run_layout import resolve_run_paths

        try:
            root = resolve_run_paths(fresh=False).root
        except FileNotFoundError:
            if not required:
                return None
            raise
    if required and not (root / "manifest.json").is_file():
        raise FileNotFoundError(f"run manifest does not exist: {root}")
    return root


def _guard_unstable_windows_python() -> None:
    if (
        os.name == "nt"
        and sys.version_info[:2] == (3, 12)
        and sys.version_info.micro < 7
    ):
        raise SystemExit(
            "Python 3.12.1-3.12.6 is disabled for this workload on Windows "
            "because it repeatedly produced native memory faults. Use the "
            "project venv with Python 3.12.7 or newer."
        )


def main():
    _suppress_windows_crash_dialogs()
    parser = argparse.ArgumentParser(
        description="追逃 AI 小游戏：NEAT 双种群 self-play 训练 + 人机对战"
    )
    parser.add_argument("--seed", type=int, default=None, help="随机种子，省略则真随机")
    parser.add_argument(
        "--fresh", action="store_true",
        help="create a new isolated run; never overwrite an existing run",
    )
    parser.add_argument("--run-id", default=None, help="isolated runs/<run-id>")
    parser.add_argument(
        "--generation", type=int, default=None,
        help="committed generation used by evaluate-run",
    )
    parser.add_argument(
        "--force-current-sensor", action="store_true",
        help="development evaluate-run only: apply current sensor semantics",
    )
    parser.add_argument(
        "--state-path", default=None,
        help="custom state mirror; all artifacts stay under its parent",
    )
    parser.add_argument(
        "--demo-index", type=int, choices=range(1, 13), default=1,
        help="play only: one-based fixed demo map index (1..12)",
    )
    parser.add_argument("command", nargs="?", default="train",
        choices=[
            "train", "train-safe", "play", "watch", "evaluate",
            "evaluate-best",
            "evaluate-final",
            "evaluate-run",
            "select-best",
        ])
    parser.add_argument("arg", nargs="?", default=None,
                        help=("train/train-safe: 代数(默认100)  "
                              "play: chaser|runner(默认chaser)  "
                              "evaluate/select-best: held-out 迷宫数(默认12)"))
    args = parser.parse_args()

    if args.force_current_sensor and args.command != "evaluate-run":
        parser.error("--force-current-sensor is only valid with evaluate-run")

    _guard_unstable_windows_python()

    GLOBAL_RNG.seed(args.seed)
    # neat-python 的初始化、交叉与变异使用 Python 全局 random。
    random.seed(args.seed)
    seed_desc = args.seed if args.seed is not None else "random"
    print(f"[main] command={args.command}  seed={seed_desc}")

    if args.command == "train":
        raise SystemExit(
            "unsafe shared-directory training is disabled; use train-safe --fresh"
        )
    elif args.command == "train-safe":
        from src.resilient_training import run as resilient_train_run
        gens = int(args.arg) if args.arg else 100
        resilient_train_run(
            generations=gens,
            seed=args.seed,
            fresh=args.fresh,
            run_id=args.run_id,
            state_path=args.state_path,
        )
    elif args.command == "play":
        from src.play_loop import play
        play(
            human_role=args.arg or "chaser",
            run_root=_run_root(args, required=False),
            demo_index=args.demo_index,
        )
    elif args.command == "watch":
        from src.watch_loop import watch
        watch(run_root=_run_root(args, required=False))
    elif args.command in ("evaluate", "evaluate-best"):
        from src.performance_eval import run as evaluate_run
        maze_count = int(args.arg) if args.arg else 12
        evaluate_run(maze_count=maze_count,
                     seed=args.seed if args.seed is not None else 20260714,
                     use_best=args.command == "evaluate-best")
    elif args.command == "select-best":
        from src.checkpoint_selection import select_best
        from src.evaluation_suites import SELECTION_SEED
        maze_count = int(args.arg) if args.arg else 24
        select_best(
            _run_root(args, required=True),
            maze_count=maze_count,
            seed=args.seed if args.seed is not None else SELECTION_SEED,
        )
    elif args.command == "evaluate-final":
        from src.performance_eval import run_final_evaluation
        from src.evaluation_suites import FINAL_TEST_SEED
        maze_count = int(args.arg) if args.arg else 48
        run_final_evaluation(
            _run_root(args, required=True),
            maze_count=maze_count,
            seed=args.seed if args.seed is not None else FINAL_TEST_SEED,
        )
    elif args.command == "evaluate-run":
        if args.generation is None:
            raise SystemExit("evaluate-run requires --generation N")
        from src.evaluation_suites import DEVELOPMENT_SEED
        from src.disposable_evaluation import (
            EvaluationWorkerError,
            evaluate_run_generation_isolated,
        )
        from src.sensors import CURRENT_SENSOR_VERSION

        maze_count = int(args.arg) if args.arg else 24
        try:
            summaries = evaluate_run_generation_isolated(
                _run_root(args, required=True),
                generation=args.generation,
                maze_count=maze_count,
                seed=args.seed if args.seed is not None else DEVELOPMENT_SEED,
                sensor_version=(
                    CURRENT_SENSOR_VERSION
                    if args.force_current_sensor
                    else None
                ),
            )
        except EvaluationWorkerError as error:
            raise SystemExit(str(error)) from None
        for name, summary in summaries.items():
            print(
                f"[evaluate-run] {name} capture={summary.chaser_capture_rate:.1%} "
                f"survive={summary.runner_survival_rate:.1%} "
                f"frames={summary.mean_frames:.1f} "
                f"C-wall-event={summary.chaser_wall_event_rate:.1%} "
                f"R-wall-event={summary.runner_wall_event_rate:.1%} "
                f"C-ABAB={summary.chaser_abab_event_rate:.1%} "
                f"R-ABAB={summary.runner_abab_event_rate:.1%} "
                f"C-blocked30={summary.chaser_blocked_30_rate:.1%} "
                f"R-blocked30={summary.runner_blocked_30_rate:.1%} "
                f"C-recovery={summary.chaser_recovery_dependency_rate:.1%} "
                f"R-recovery={summary.runner_recovery_dependency_rate:.1%} "
                f"C-max-recovery={summary.chaser_max_recovery_frames} "
                f"R-max-recovery={summary.runner_max_recovery_frames}"
            )


if __name__ == "__main__":
    main()
