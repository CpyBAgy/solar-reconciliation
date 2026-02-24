"""Pytest configuration and shared fixtures."""

import pytest


@pytest.fixture
def sample_config():
    """Sample configuration for tests."""
    return {
        "matching": {
            "default_strategy": "strict",
            "strict": {
                "key_fields": ["transaction_id"],
                "compare_fields": ["amount", "currency", "status", "transaction_date"],
            },
        },
    }
