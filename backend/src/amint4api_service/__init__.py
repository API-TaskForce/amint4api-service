"""A-MINT4API Service: a catalogue of API Datasheets, generated or uploaded."""

from pathlib import Path

__version__ = "0.2.0"


def migrations_folder() -> str:
    return str(Path(__file__).parent / "migrations")
