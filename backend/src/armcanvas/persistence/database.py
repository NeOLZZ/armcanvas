from __future__ import annotations

from importlib.resources import as_file, files

from alembic import command
from alembic.config import Config
from sqlalchemy import Engine, create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from armcanvas.persistence.models import Base
from armcanvas.settings import Settings


class Database:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.url = settings.resolved_database_url()
        kwargs: dict[str, object] = {}
        if self.url.startswith("sqlite"):
            kwargs["connect_args"] = {"check_same_thread": False}
        if self.url.endswith(":memory:"):
            kwargs["poolclass"] = StaticPool
        self.engine = create_engine(self.url, **kwargs)
        if self.url.startswith("sqlite"):
            event.listen(self.engine, "connect", self._configure_sqlite)
        self.sessions = sessionmaker(self.engine, expire_on_commit=False, class_=Session)

    @staticmethod
    def _configure_sqlite(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    def initialize(self) -> None:
        if self.settings.testing or self.url.endswith(":memory:"):
            Base.metadata.create_all(self.engine)
            return
        migration_package = files("armcanvas.persistence.migrations")
        with as_file(migration_package) as migration_path:
            config = Config()
            config.set_main_option("script_location", str(migration_path))
            config.set_main_option("sqlalchemy.url", self.url.replace("%", "%%"))
            command.upgrade(config, "head")

    def dispose(self) -> None:
        self.engine.dispose()

    @property
    def bind(self) -> Engine:
        return self.engine
