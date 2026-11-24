"""Single source of truth for paths and study constants. Every script imports from here; nothing hard-codes a path."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA_RAW = ROOT / "data" / "raw"
DATA_INTERIM = ROOT / "data" / "interim"
DATA_PROCESSED = ROOT / "data" / "processed"
MODELS = ROOT / "models"
EXPERIMENTS = ROOT / "experiments"

SEED = 42
# Columns, classes, splits and holdout definitions go here, not in scripts.
