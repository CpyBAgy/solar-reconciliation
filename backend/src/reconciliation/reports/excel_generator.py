"""Excel report generator for reconciliation results."""

import logging
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from reconciliation.core.enums import MatchStatus
from reconciliation.core.models import ReconciliationResult

logger = logging.getLogger(__name__)


class ExcelReportGenerator:
    """Generates Excel reports with reconciliation results."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(self, result: ReconciliationResult) -> Path:
        """
        Generate Excel report from reconciliation result.

        Args:
            result: ReconciliationResult to generate report from

        Returns:
            Path to generated Excel file
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"reconciliation_{result.job_id[:8]}_{timestamp}.xlsx"
        filepath = self.output_dir / filename

        wb = Workbook()
        wb.remove(wb.active)

        self._create_summary_sheet(wb, result)
        self._create_mismatches_sheet(wb, result)
        self._create_missing_sheet(wb, result)
        self._create_anomalies_sheet(wb, result)
        self._create_by_merchant_sheet(wb, result)

        wb.save(filepath)
        logger.info(f"Excel report generated: {filepath}")

        return filepath

    def _create_summary_sheet(self, wb: Workbook, result: ReconciliationResult):
        """Create summary sheet with metrics."""
        ws = wb.create_sheet("Сводка", 0)
        metrics = result.metrics

        # Title
        ws["A1"] = "Отчёт по реконсиляции"
        ws["A1"].font = Font(size=16, bold=True)
        ws.merge_cells("A1:B1")

        # Job info
        row = 3
        ws[f"A{row}"] = "ID задачи:"
        ws[f"B{row}"] = result.job_id
        row += 1
        ws[f"A{row}"] = "Дата создания:"
        ws[f"B{row}"] = result.created_at.strftime("%d.%m.%Y %H:%M:%S")
        row += 1
        ws[f"A{row}"] = "Время обработки:"
        ws[f"B{row}"] = f"{metrics.processing_time_seconds:.2f} сек"

        # Metrics section
        row += 2
        ws[f"A{row}"] = "Общие метрики"
        ws[f"A{row}"].font = Font(size=14, bold=True)
        row += 1

        metrics_data = [
            ("Всего в источнике A:", metrics.total_source),
            ("Всего в источнике B:", metrics.total_target),
            ("Совпадений:", metrics.matched),
            ("Расхождений:", metrics.mismatched),
            ("Отсутствует в A:", metrics.missing_in_source),
            ("Отсутствует в B:", metrics.missing_in_target),
            ("Дубликатов:", metrics.duplicates),
            ("Процент совпадений:", f"{metrics.match_rate:.2f}%"),
        ]

        for label, value in metrics_data:
            ws[f"A{row}"] = label
            ws[f"B{row}"] = value
            row += 1

        # Amount section
        row += 1
        ws[f"A{row}"] = "Суммы"
        ws[f"A{row}"].font = Font(size=14, bold=True)
        row += 1

        ws[f"A{row}"] = "Сумма в источнике A:"
        ws[f"B{row}"] = float(metrics.total_amount_source)
        row += 1
        ws[f"A{row}"] = "Сумма в источнике B:"
        ws[f"B{row}"] = float(metrics.total_amount_target)
        row += 1
        ws[f"A{row}"] = "Разница:"
        ws[f"B{row}"] = float(metrics.amount_difference)

        # Format amounts as currency
        for r in range(row - 2, row + 1):
            ws[f"B{r}"].number_format = "#,##0.00"

        # Mismatches by type
        if metrics.mismatches_by_type:
            row += 2
            ws[f"A{row}"] = "Расхождения по типам"
            ws[f"A{row}"].font = Font(size=14, bold=True)
            row += 1

            for mismatch_type, count in metrics.mismatches_by_type.items():
                ws[f"A{row}"] = str(mismatch_type)
                ws[f"B{row}"] = count
                row += 1

        # Auto-width
        self._auto_width(ws)

    def _create_mismatches_sheet(self, wb: Workbook, result: ReconciliationResult):
        """Create sheet with mismatched transactions."""
        ws = wb.create_sheet("Расхождения")

        # Headers
        headers = [
            "ID транзакции",
            "Мерчант",
            "Сумма (A)",
            "Сумма (B)",
            "Дата (A)",
            "Дата (B)",
            "Статус (A)",
            "Статус (B)",
            "Тип расхождения",
            "Детали",
        ]

        for col, header in enumerate(headers, 1):
            cell = ws.cell(1, col, header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="CCE5FF", end_color="CCE5FF", fill_type="solid")

        # Data
        row = 2
        mismatches = [r for r in result.results if r.status == MatchStatus.MISMATCHED]

        for match_result in mismatches:
            source = match_result.source_transaction
            target = match_result.target_transaction

            mismatch_types = ", ".join(str(m.mismatch_type) for m in match_result.mismatches)
            details = "; ".join(
                f"{m.field}: {m.source_value} → {m.target_value}"
                for m in match_result.mismatches
            )

            ws.cell(row, 1, source.transaction_id)
            ws.cell(row, 2, source.merchant_id)
            ws.cell(row, 3, float(source.amount))
            ws.cell(row, 4, float(target.amount) if target else "")
            ws.cell(row, 5, source.transaction_date.strftime("%d.%m.%Y %H:%M:%S"))
            ws.cell(row, 6, target.transaction_date.strftime("%d.%m.%Y %H:%M:%S") if target else "")
            ws.cell(row, 7, source.status)
            ws.cell(row, 8, target.status if target else "")
            ws.cell(row, 9, mismatch_types)
            ws.cell(row, 10, details)

            # Format amounts
            ws.cell(row, 3).number_format = "#,##0.00"
            if target:
                ws.cell(row, 4).number_format = "#,##0.00"

            row += 1

        self._apply_borders(ws, row - 1, len(headers))
        self._auto_width(ws)

    def _create_missing_sheet(self, wb: Workbook, result: ReconciliationResult):
        """Create sheet with missing transactions."""
        ws = wb.create_sheet("Отсутствующие")

        # Headers
        headers = [
            "ID транзакции",
            "Мерчант",
            "Сумма",
            "Дата",
            "Статус",
            "Отсутствует в",
        ]

        for col, header in enumerate(headers, 1):
            cell = ws.cell(1, col, header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="FFE5CC", end_color="FFE5CC", fill_type="solid")

        # Data
        row = 2
        missing = [
            r
            for r in result.results
            if r.status in (MatchStatus.MISSING_IN_SOURCE, MatchStatus.MISSING_IN_TARGET)
        ]

        for match_result in missing:
            transaction = (
                match_result.source_transaction
                if match_result.status == MatchStatus.MISSING_IN_TARGET
                else match_result.target_transaction
            )

            if transaction is None:
                continue

            missing_in = "B" if match_result.status == MatchStatus.MISSING_IN_TARGET else "A"

            ws.cell(row, 1, transaction.transaction_id)
            ws.cell(row, 2, transaction.merchant_id)
            ws.cell(row, 3, float(transaction.amount))
            ws.cell(row, 4, transaction.transaction_date.strftime("%d.%m.%Y %H:%M:%S"))
            ws.cell(row, 5, transaction.status)
            ws.cell(row, 6, missing_in)

            ws.cell(row, 3).number_format = "#,##0.00"

            row += 1

        self._apply_borders(ws, row - 1, len(headers))
        self._auto_width(ws)

    def _create_anomalies_sheet(self, wb: Workbook, result: ReconciliationResult):
        """Create sheet with detected anomalies."""
        ws = wb.create_sheet("Аномалии")

        # Headers
        headers = ["Тип", "Описание", "Уровень", "Затронуто транзакций", "Детали"]

        for col, header in enumerate(headers, 1):
            cell = ws.cell(1, col, header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="FFCCCC", end_color="FFCCCC", fill_type="solid")

        # Data
        row = 2
        for anomaly in result.anomalies:
            details = ", ".join(f"{k}={v}" for k, v in anomaly.details.items())

            ws.cell(row, 1, anomaly.anomaly_type)
            ws.cell(row, 2, anomaly.description)
            ws.cell(row, 3, anomaly.severity)
            ws.cell(row, 4, anomaly.affected_count)
            ws.cell(row, 5, details)

            # Color coding by severity
            if anomaly.severity == "high":
                fill = PatternFill(start_color="FF6B6B", end_color="FF6B6B", fill_type="solid")
            elif anomaly.severity == "medium":
                fill = PatternFill(start_color="FFD93D", end_color="FFD93D", fill_type="solid")
            else:
                fill = PatternFill(start_color="6BCB77", end_color="6BCB77", fill_type="solid")

            ws.cell(row, 3).fill = fill

            row += 1

        self._apply_borders(ws, row - 1, len(headers))
        self._auto_width(ws)

    def _create_by_merchant_sheet(self, wb: Workbook, result: ReconciliationResult):
        """Create sheet with statistics by merchant."""
        ws = wb.create_sheet("По мерчантам")

        # Headers
        headers = ["Мерчант", "Всего транзакций", "Расхождений", "% расхождений"]

        for col, header in enumerate(headers, 1):
            cell = ws.cell(1, col, header)
            cell.font = Font(bold=True)
            cell.fill = PatternFill(start_color="E5CCFF", end_color="E5CCFF", fill_type="solid")

        # Collect merchant stats
        merchant_stats = {}
        for match_result in result.results:
            merchant_id = match_result.source_transaction.merchant_id
            if merchant_id not in merchant_stats:
                merchant_stats[merchant_id] = {"total": 0, "mismatched": 0}

            merchant_stats[merchant_id]["total"] += 1
            if match_result.status == MatchStatus.MISMATCHED:
                merchant_stats[merchant_id]["mismatched"] += 1

        # Data
        row = 2
        for merchant_id, stats in sorted(merchant_stats.items()):
            mismatch_rate = (
                stats["mismatched"] / stats["total"] * 100 if stats["total"] > 0 else 0
            )

            ws.cell(row, 1, merchant_id)
            ws.cell(row, 2, stats["total"])
            ws.cell(row, 3, stats["mismatched"])
            ws.cell(row, 4, mismatch_rate)

            ws.cell(row, 4).number_format = "0.00%"

            # Conditional formatting for mismatch rate
            if mismatch_rate > 10:
                ws.cell(row, 4).fill = PatternFill(
                    start_color="FFD93D", end_color="FFD93D", fill_type="solid"
                )
            if mismatch_rate > 20:
                ws.cell(row, 4).fill = PatternFill(
                    start_color="FF6B6B", end_color="FF6B6B", fill_type="solid"
                )

            row += 1

        self._apply_borders(ws, row - 1, len(headers))
        self._auto_width(ws)

    def _apply_borders(self, ws, max_row: int, max_col: int):
        """Apply borders to all cells in range."""
        thin_border = Border(
            left=Side(style="thin"),
            right=Side(style="thin"),
            top=Side(style="thin"),
            bottom=Side(style="thin"),
        )

        for row in range(1, max_row + 1):
            for col in range(1, max_col + 1):
                ws.cell(row, col).border = thin_border
                ws.cell(row, col).alignment = Alignment(vertical="top", wrap_text=True)

    def _auto_width(self, ws):
        """Auto-adjust column widths."""
        for column in ws.columns:
            max_length = 0
            column_letter = get_column_letter(column[0].column)

            for cell in column:
                if cell.value:
                    max_length = max(max_length, len(str(cell.value)))

            adjusted_width = min(max_length + 2, 50)
            ws.column_dimensions[column_letter].width = adjusted_width
