from __future__ import annotations

import json
import threading
from datetime import UTC, datetime
from pathlib import Path


class JobLogStore:
    """把完整事件写入 JSONL；数据库只保留可查询的结构化索引。"""

    def __init__(self, root: Path) -> None:
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def path_for(self, job_id: str) -> Path:
        return self.root / f"{job_id}.jsonl"

    def append(self, job_id: str, payload: dict[str, object]) -> None:
        record = {"logged_at": datetime.now(UTC).isoformat(), **payload}
        line = json.dumps(record, ensure_ascii=False, sort_keys=True)
        with self._lock, self.path_for(job_id).open("a", encoding="utf-8") as handle:
            handle.write(line + "\n")
