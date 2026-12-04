"""Core models and safety primitives for NEXUS."""
from __future__ import annotations
from dataclasses import dataclass, asdict
from pathlib import Path
import json
import os
import tempfile
from typing import Any


@dataclass(frozen=True)
class Capability:
    key: str
    state: str  # supported | unsupported | unknown
    evidence: str


@dataclass(frozen=True)
class InstallStep:
    title: str
    command: tuple[str, ...]
    effect: str
    reversible: bool


@dataclass
class InstallPlan:
    product: str
    steps: list[InstallStep]
    warnings: list[str]

    def to_dict(self) -> dict[str, Any]:
        return {
            "product": self.product,
            "steps": [asdict(step) for step in self.steps],
            "warnings": list(self.warnings),
        }


def atomic_write_private(path: str | Path, content: str, overwrite: bool = False) -> Path:
    """Atomically write a sensitive file with mode 0600; never overwrite by default."""
    target = Path(path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)
    if target.exists() and not overwrite:
        raise FileExistsError(f"Refusing to overwrite existing file: {target}")
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.name}.", dir=str(target.parent))
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        if target.exists() and not overwrite:
            raise FileExistsError(f"Refusing to overwrite existing file: {target}")
        os.replace(temp_name, target)
        try:
            target.chmod(0o600)
        except OSError:
            pass
        return target
    except Exception:
        try:
            os.unlink(temp_name)
        except OSError:
            pass
        raise


def write_json_private(path: str | Path, value: Any, overwrite: bool = False) -> Path:
    return atomic_write_private(
        path, json.dumps(value, indent=2, ensure_ascii=False) + "\n", overwrite=overwrite
    )


def require_exact_confirmation(expected: str, prompt: str = "Type confirmation: ") -> bool:
    """Human gate for future mutating operations; never called implicitly."""
    try:
        answer = input(prompt).strip()
    except (EOFError, KeyboardInterrupt):
        return False
    return answer == expected
