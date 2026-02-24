"""Base matcher interface."""

from abc import ABC, abstractmethod

from reconciliation.core.models import MatchResult, Transaction


class BaseMatcher(ABC):
    """Abstract matcher for transaction reconciliation."""

    @abstractmethod
    def match(
        self, source_transactions: list[Transaction], target_transactions: list[Transaction]
    ) -> list[MatchResult]:
        """Match source transactions against target transactions."""
