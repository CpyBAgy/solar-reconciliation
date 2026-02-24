"""CSV adapter for reading transaction data."""

import csv
import logging
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

from pydantic import ValidationError as PydanticValidationError

from reconciliation.adapters.base import BaseAdapter
from reconciliation.core.enums import TransactionStatus
from reconciliation.core.exceptions import AdapterError, ValidationError
from reconciliation.core.models import Transaction, ValidationResult

logger = logging.getLogger(__name__)


class CsvAdapter(BaseAdapter):
    """CSV file adapter with configurable field mapping."""

    def validate_source(self, source: Path | str) -> ValidationResult:
        """Validate CSV file accessibility and basic format."""
        path = Path(source)

        if not path.exists():
            return ValidationResult(
                is_valid=False, error_message=f"File not found: {path}", total_rows=0
            )

        if not path.is_file():
            return ValidationResult(
                is_valid=False, error_message=f"Not a file: {path}", total_rows=0
            )

        try:
            with path.open("r", encoding=self.config.encoding) as f:
                reader = csv.DictReader(f, delimiter=self.config.delimiter)
                headers = reader.fieldnames

                if not headers:
                    return ValidationResult(
                        is_valid=False, error_message="CSV file has no headers", total_rows=0
                    )

                required_fields = set(self.config.field_mapping.values())
                available_fields = set(headers)
                missing_fields = required_fields - available_fields

                if missing_fields:
                    return ValidationResult(
                        is_valid=False,
                        error_message=f"Missing required fields: {missing_fields}",
                        total_rows=0,
                    )

                row_count = sum(1 for _ in reader)

                return ValidationResult(
                    is_valid=True, total_rows=row_count, valid_rows=row_count, invalid_rows=0
                )

        except UnicodeDecodeError as e:
            return ValidationResult(
                is_valid=False, error_message=f"Encoding error: {e}", total_rows=0
            )
        except OSError as e:
            return ValidationResult(
                is_valid=False, error_message=f"File access error: {e}", total_rows=0
            )

    def read(self, source: Path | str) -> list[Transaction]:
        """Read and parse CSV file into transactions."""
        path = Path(source)
        source_name = path.name

        validation = self.validate_source(path)
        if not validation.is_valid:
            raise AdapterError(f"Source validation failed: {validation.error_message}")

        transactions = []
        invalid_count = 0
        total_count = 0

        with path.open("r", encoding=self.config.encoding) as f:
            reader = csv.DictReader(f, delimiter=self.config.delimiter)

            for row_num, row in enumerate(reader, start=2):
                total_count += 1
                try:
                    txn = self._parse_row(row, source_name)
                    transactions.append(txn)
                except (ValueError, PydanticValidationError) as e:
                    invalid_count += 1
                    logger.warning(f"Row {row_num} in {source_name} is invalid: {e}. Skipping.")

        if total_count == 0:
            raise AdapterError("No data rows found in CSV file")

        invalid_rate = invalid_count / total_count if total_count > 0 else 0

        if invalid_rate > 0.2:
            raise ValidationError(
                f"Too many invalid rows: {invalid_count}/{total_count} "
                f"({invalid_rate:.1%}). Threshold is 20%."
            )

        if invalid_count > 0:
            logger.info(
                f"Skipped {invalid_count} invalid rows out of {total_count} ({invalid_rate:.1%})"
            )

        return transactions

    def _parse_row(self, row: dict[str, str], source_name: str) -> Transaction:
        """Parse single CSV row into Transaction."""
        mapped_data = {}

        for field, csv_column in self.config.field_mapping.items():
            value = row.get(csv_column, "").strip()

            if field == "transaction_id" and not value:
                raise ValueError("transaction_id is required")

            if field == "merchant_id" and not value:
                raise ValueError("merchant_id is required")

            if field == "amount":
                if not value:
                    raise ValueError("amount is required")
                mapped_data[field] = self._parse_amount(value)

            elif field == "currency":
                if not value:
                    raise ValueError("currency is required")
                mapped_data[field] = value

            elif field == "transaction_date":
                if not value:
                    raise ValueError("transaction_date is required")
                mapped_data[field] = self._parse_date(value)

            elif field == "status":
                if not value:
                    raise ValueError("status is required")
                mapped_data[field] = self._map_status(value)

            else:
                mapped_data[field] = value if value else None

        mapped_data["source"] = source_name

        return Transaction(**mapped_data)

    def _parse_amount(self, value: str) -> Decimal:
        """Parse amount string to Decimal, handling both comma and dot separators."""
        try:
            normalized = value.replace(",", ".").replace(" ", "")
            return Decimal(normalized)
        except (InvalidOperation, ValueError) as e:
            raise ValueError(f"Invalid amount format: {value}") from e

    def _parse_date(self, value: str) -> datetime:
        """Parse date string using configured format."""
        try:
            return datetime.strptime(value, self.config.date_format)
        except ValueError as e:
            raise ValueError(
                f"Invalid date format: {value}. Expected: {self.config.date_format}"
            ) from e

    def _map_status(self, value: str) -> TransactionStatus:
        """Map status value using status_mapping or pass through if already valid."""
        mapped_value = self.config.status_mapping.get(value, value)

        try:
            return TransactionStatus(mapped_value)
        except ValueError:
            logger.warning(f"Unknown status value: {value}. Using as-is.")
            return mapped_value
