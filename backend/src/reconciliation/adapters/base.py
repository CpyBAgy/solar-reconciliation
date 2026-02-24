"""Base adapter interface."""

from abc import ABC, abstractmethod
from pathlib import Path

from reconciliation.core.config import SourceConfig
from reconciliation.core.models import Transaction, ValidationResult


class BaseAdapter(ABC):
    """Abstract adapter for reading transactions from data sources."""

    def __init__(self, config: SourceConfig):
        self.config = config

    @abstractmethod
    def read(self, source: Path | str) -> list[Transaction]:
        """Read and parse transactions from source."""

    @abstractmethod
    def validate_source(self, source: Path | str) -> ValidationResult:
        """Validate that source is accessible and format is correct."""
