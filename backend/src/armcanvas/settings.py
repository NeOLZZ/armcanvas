from __future__ import annotations

import os
from dataclasses import dataclass

from armcanvas.paths import AppPaths

DEFAULT_ALLOWED_ORIGINS = (
    "http://127.0.0.1:5173",
    "http://localhost:5173",
)


@dataclass(frozen=True, slots=True)
class Settings:
    """运行配置。默认值只监听本机，并把状态写入 ArmCanvas 自有目录。"""

    database_url: str | None = None
    host: str = "127.0.0.1"
    port: int = 8000
    allowed_origins: tuple[str, ...] = DEFAULT_ALLOWED_ORIGINS
    hardware_writes_enabled: bool = False
    testing: bool = False

    @classmethod
    def from_environment(cls) -> Settings:
        origins = os.environ.get("ARMCANVAS_ALLOWED_ORIGINS")
        return cls(
            database_url=os.environ.get("ARMCANVAS_DATABASE_URL"),
            host=os.environ.get("ARMCANVAS_HOST", "127.0.0.1"),
            port=int(os.environ.get("ARMCANVAS_PORT", "8000")),
            allowed_origins=(
                tuple(item.strip() for item in origins.split(",") if item.strip())
                if origins
                else DEFAULT_ALLOWED_ORIGINS
            ),
            hardware_writes_enabled=os.environ.get("ARMCANVAS_HARDWARE_WRITES_ENABLED", "false").lower()
            in {"1", "true", "yes"},
        )

    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        paths = AppPaths.from_environment()
        paths.ensure()
        return f"sqlite+pysqlite:///{paths.data / 'armcanvas.db'}"
