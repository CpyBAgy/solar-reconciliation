"""Custom exceptions for reconciliation module."""


class ReconciliationError(Exception):
    """Base exception for reconciliation errors."""


class AdapterError(ReconciliationError):
    """Error in data adapter."""


class ValidationError(ReconciliationError):
    """Data validation error."""


class ConfigurationError(ReconciliationError):
    """Configuration error."""


class MatchingError(ReconciliationError):
    """Error during matching process."""
