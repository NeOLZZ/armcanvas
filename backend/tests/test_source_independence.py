from __future__ import annotations

import os
from pathlib import Path


def test_implementation_has_no_machine_specific_lerobot_path() -> None:
    repository = Path(__file__).parents[2]
    forbidden = str(Path.home() / "lerobot")
    scanned_roots = (repository / "backend/src", repository / "scripts")
    offenders = []

    for root in scanned_roots:
        for path in root.rglob("*"):
            if not path.is_file() or path.suffix in {".pyc"}:
                continue
            if forbidden in path.read_text(encoding="utf-8", errors="ignore"):
                offenders.append(os.fspath(path.relative_to(repository)))

    assert offenders == []
