"""入口：python main.py [--seed N] [train [代数]|play [chaser|runner]|watch]"""
import argparse
import random

from config.game_config import GLOBAL_RNG


def main():
    parser = argparse.ArgumentParser(
        description="追逃 AI 小游戏：NEAT 双种群 self-play 训练 + 人机对战"
    )
    parser.add_argument("--seed", type=int, default=None, help="随机种子，省略则真随机")
    parser.add_argument("command", nargs="?", default="train",
        choices=[
            "train", "train-safe", "play", "watch", "evaluate",
            "evaluate-best",
            "select-best",
        ])
    parser.add_argument("arg", nargs="?", default=None,
                        help=("train/train-safe: 代数(默认100)  "
                              "play: chaser|runner(默认chaser)  "
                              "evaluate/select-best: held-out 迷宫数(默认12)"))
    args = parser.parse_args()

    GLOBAL_RNG.seed(args.seed)
    # neat-python 的初始化、交叉与变异使用 Python 全局 random。
    random.seed(args.seed)
    seed_desc = args.seed if args.seed is not None else "random"
    print(f"[main] command={args.command}  seed={seed_desc}")

    if args.command == "train":
        from src.training_loop import run as train_run
        gens = int(args.arg) if args.arg else 100
        train_run(generations=gens, seed=args.seed)
    elif args.command == "train-safe":
        from src.resilient_training import run as resilient_train_run
        gens = int(args.arg) if args.arg else 100
        resilient_train_run(generations=gens, seed=args.seed)
    elif args.command == "play":
        from src.play_loop import play
        play(human_role=args.arg or "chaser")
    elif args.command == "watch":
        from src.watch_loop import watch
        watch()
    elif args.command in ("evaluate", "evaluate-best"):
        from src.performance_eval import run as evaluate_run
        maze_count = int(args.arg) if args.arg else 12
        evaluate_run(maze_count=maze_count,
                     seed=args.seed if args.seed is not None else 20260714,
                     use_best=args.command == "evaluate-best")
    elif args.command == "select-best":
        from src.checkpoint_selection import select_best
        maze_count = int(args.arg) if args.arg else 12
        select_best(maze_count=maze_count,
                    seed=args.seed if args.seed is not None else 20260714)


if __name__ == "__main__":
    main()
