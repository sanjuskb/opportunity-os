"""
Thin FastAPI ML Compatibility Bridge.
Lazily resolves `ml.src.integration.NexteRaSMLService` when running in monorepo full-stack runtime,
while degrading gracefully when apps/api runs standalone without torch/ml installed.
"""

from __future__ import annotations

import importlib.util
from typing import Any


class MLSubsystemUnavailableError(RuntimeError):
    """Raised when heavy ML dependencies are absent in a lightweight API-only container."""


def _has_torch_runtime() -> bool:
    """Return True when the torch runtime dependency is resolvable without importing it eagerly."""
    return importlib.util.find_spec("torch") is not None


def is_ml_subsystem_available() -> bool:
    if not _has_torch_runtime():
        return False
    try:
        import ml.src.integration.fastapi_adapter  # noqa: F401

        return True
    except ImportError:
        return False


def get_ml_service(**kwargs: Any) -> Any:
    """Dependency injection factory returning env-configured NexteRaSMLService cleanly when ml package is present."""
    if not kwargs and not _has_torch_runtime():
        raise MLSubsystemUnavailableError(
            "NexteRaS ML runtime (`torch`) is not installed in the API-only environment."
        )
    try:
        from ml.src.integration.fastapi_adapter import NexteRaSMLService

        return NexteRaSMLService.from_env() if not kwargs else NexteRaSMLService(**kwargs)
    except ImportError as exc:
        raise MLSubsystemUnavailableError(
            "NexteRaS ML package (`ml.src` / `torch`) is not installed in the API-only environment."
        ) from exc
