"""Base provider interface for lyrics retrieval."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

class BaseProvider(ABC):
    name: str = "base"

    @abstractmethod
    def fetch(self, artist: str, track: str, duration: float, title: str) -> dict[str, Any] | None:
        """Fetch lyrics and return normalized dict with lines, synced status, etc."""
        pass

