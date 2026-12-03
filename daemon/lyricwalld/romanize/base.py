"""Base romanizer interface."""
from __future__ import annotations

from abc import ABC, abstractmethod

class BaseRomanizer(ABC):
    @abstractmethod
    def romanize(self, text: str) -> str:
        """Romanize non-Latin text to casual Latin script."""
        pass

