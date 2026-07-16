"""入口：python main.py [--seed N] [train [代数]|play [chaser|runner]|watch]"""
import argparse
import os
from pathlib import Path
import random
import sys

from config.game_config import GLOBAL_RNG
from src.project_paths import RUNS_ROOT


def _suppress_windows_crash_dialogs() -> None:
    """Prevent native Python faults from opening a modal OS error dialog."""
    if os.name != "nt":
        return
    import ctypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode.argtypes = (ctypes.c_uint,)
    kernel32.SetErrorMode.restype = ctypes.c_uint
    kernel32.SetErrorMode(kernel32.GetErrorMode() | 0x0001 | 0x0002 | 0x8000)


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
        "--state-path", default=None,
        help="custom state mirror; all artifacts stay under its parent",
    )
    parser.add_argument("command", nargs="?", default="train",
        choices=[
            "train", "train-safe", "play", "watch", "evaluate",
            "evaluate-best",
            "evaluate-final",
            "select-best",
        ])
    parser.add_argument("arg", nargs="?", default=None,
                        help=("train/train-safe: 代数(默认100)  "
                              "play: chaser|runner(默认chaser)  "
                              "evaluate/select-best: held-out 迷宫数(默认12)"))
    args = parser.parse_args()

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
        maze_count = int(args.arg) if args.arg else 24
        select_best(
            _run_root(args, required=True),
            maze_count=maze_count,
            seed=args.seed if args.seed is not None else 2026071602,
        )
    elif args.command == "evaluate-final":
        from src.performance_eval import run_final_evaluation
        maze_count = int(args.arg) if args.arg else 48
        run_final_evaluation(
            _run_root(args, required=True),
            maze_count=maze_count,
            seed=args.seed if args.seed is not None else 2026071603,
        )


if __name__ == "__main__":
    main()
