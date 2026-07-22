from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect, text

from armcanvas.persistence import Database
from armcanvas.settings import Settings


def test_alembic_creates_phase6_schema(tmp_path: Path) -> None:
    database = Database(
        Settings(
            database_url=f"sqlite+pysqlite:///{tmp_path / 'migration.db'}",
            testing=False,
        )
    )
    database.initialize()

    assert {
        "jobs",
        "job_events",
        "resource_locks",
        "hardware_profiles",
        "camera_configs",
        "capture_recipes",
        "training_recipes",
        "alembic_version",
    } <= set(inspect(database.bind).get_table_names())
    with database.bind.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "20260722_0007"
    profile_columns = {item["name"] for item in inspect(database.bind).get_columns("hardware_profiles")}
    assert {"kit_variant", "leader_serial_number", "follower_serial_number"} <= profile_columns
    camera_columns = {item["name"] for item in inspect(database.bind).get_columns("camera_configs")}
    assert {"backend", "device_id", "use_depth"} <= camera_columns
    database.dispose()
