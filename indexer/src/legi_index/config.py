"""Configuration par variables d'environnement."""

import os
from pathlib import Path


def database_url() -> str:
    return os.environ.get("DATABASE_URL", "postgresql://legi:legi@localhost:5432/legi")


def test_database_url() -> str:
    return os.environ.get("TEST_DATABASE_URL", "postgresql://legi:legi@localhost:5432/legi_test")


def legi_data_dir() -> Path:
    return Path(os.environ.get("LEGI_DATA_DIR", "data/legi"))
