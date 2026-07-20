from __future__ import annotations

from pathlib import Path

from sqlalchemy import inspect, text

from armcanvas.persistence import Database
from armcanvas.settings import Settings


def test_alembic_creates_phase1_schema(tmp_path: Path) -> None:
    database = Database(
        Settings(
            database_url=f"sqlite+pysqlite:///{tmp_path / 'migration.db'}",
            testing=False,
        )
    )
    database.initialize()

    assert {"jobs", "job_events", "resource_locks", "hardware_profiles", "alembic_version"} <= set(
        inspect(database.bind).get_table_names()
    )
    with database.bind.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "20260721_0002"
    database.dispose()
