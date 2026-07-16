"""Project paths resolved independently of the current working directory."""
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
CONFIG_DIR = PROJECT_ROOT / "config"
RUNS_ROOT = PROJECT_ROOT / "runs"
LEGACY_CHECKPOINTS = PROJECT_ROOT / "checkpoints"
