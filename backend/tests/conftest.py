from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from armcanvas.api.main import create_app
from armcanvas.settings import Settings


@pytest.fixture
def app_client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("ARMCANVAS_DATA_HOME", str(tmp_path / "data"))
    monkeypatch.setenv("ARMCANVAS_CACHE_HOME", str(tmp_path / "cache"))
    monkeypatch.setenv("ARMCANVAS_CONFIG_HOME", str(tmp_path / "config"))
    settings = Settings(
        database_url=f"sqlite+pysqlite:///{tmp_path / 'armcanvas-test.db'}",
        hardware_writes_enabled=True,
        testing=True,
    )
    with TestClient(create_app(settings)) as client:
        yield client
