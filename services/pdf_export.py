import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QRect, Qt
from PySide6.QtGui import (
    QFont,
    QFontMetrics,
    QPageLayout,
    QPageSize,
    QPainter,
    QPdfWriter,
)

from services.cash_count import CASH_COUNT_CATEGORIES


def export_report_pdf(destination, report):
    destination_path = Path(destination)
    file_descriptor, temporary_path = tempfile.mkstemp(
        prefix=f".{destination_path.stem}-",
        suffix=".pdf",
        dir=str(destination_path.parent),
    )
    os.close(file_descriptor)

    try:
        scale = _write_pdf(temporary_path, report)
        with open(temporary_path, "rb") as pdf_file:
            if pdf_file.read(5) != b"%PDF-":
                raise OSError("PDF generation did not produce a valid PDF file.")
        os.replace(temporary_path, destination_path)
        return scale
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def generate_report_pdf(report):
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Could not open the in-memory PDF buffer.")

    try:
        scale = _write_pdf(buffer, report)
        pdf_data = bytes(buffer.data())
    finally:
        buffer.close()

    if pdf_data[:5] != b"%PDF-":
        raise OSError("PDF generation did not produce a valid PDF file.")
    return pdf_data, scale


def _wrapped_height(metrics, text, width):
    bounds = metrics.boundingRect(
        0,
        0,
        max(1, width - 8),
        1000000,
        int(Qt.TextFlag.TextWrapAnywhere),
        text,
    )
    return max(16, bounds.height() + 4)


def _write_pdf(destination, report):
    writer = QPdfWriter(destination)
    writer.setResolution(96)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.Letter))
    writer.setPageOrientation(QPageLayout.Orientation.Landscape)
    writer.setPageMargins(
        QMarginsF(9, 9, 15.35, 9),
        QPageLayout.Unit.Millimeter,
    )

    painter = QPainter()
    if not painter.begin(writer):
        raise OSError("Could not initialize the PDF writer.")

    try:
        painter.setPen(Qt.GlobalColor.black)
        page = writer.pageLayout().paintRectPixels(writer.resolution())
        content_width = page.width()

        title_font = QFont("Arial", 15, QFont.Weight.Bold)
        section_font = QFont("Arial", 10, QFont.Weight.Bold)
        table_header_font = QFont("Arial", 8, QFont.Weight.Bold)
        body_font = QFont("Arial", 8)
        total_font = QFont("Arial", 10, QFont.Weight.Bold)
        body_metrics = QFontMetrics(body_font)
        table_header_metrics = QFontMetrics(table_header_font)

        column_gap = 18
        left_column_width = int((content_width - column_gap) * 0.56)
        right_column_width = content_width - left_column_width - column_gap
        amount_text_width = max(
            (
                body_metrics.horizontalAdvance(str(entry.get("amount") or ""))
                + 4
                for entry in report["donations"] + report["expenses"]
            ),
            default=72,
        )
        amount_width = max(
            72,
            int(left_column_width * 0.19),
            amount_text_width,
        )
        detail_width = left_column_width - amount_width

        def table_rows(entries, detail_key):
            if not entries:
                entries = [{"amount": "", detail_key: "No entries"}]
            rows = []
            for entry in entries:
                detail = (
                    entry.get(detail_key)
                    or entry.get("description", "")
                    or "—"
                )
                rows.append(
                    (
                        detail,
                        entry.get("amount", ""),
                        _wrapped_height(body_metrics, detail, detail_width),
                    )
                )
            return rows

        donations = table_rows(report["donations"], "donor_name")
        expenses = table_rows(report["expenses"], "description")
        cash_breakdowns = report["cash_count_breakdowns"]

        table_title_height = 18
        table_header_height = 17
        cash_title_height = 18
        cash_header_height = 16
        cash_row_height = 16
        column_gap_y = 10
        section_gap = 9
        donation_height = (
            table_title_height
            + table_header_height
            + sum(row[2] for row in donations)
        )
        expense_height = (
            table_title_height
            + table_header_height
            + sum(row[2] for row in expenses)
        )
        left_column_height = donation_height + column_gap_y + expense_height
        cash_table_heights = [
            cash_title_height
            + cash_header_height
            + cash_row_height * (len(breakdown["rows"]) + 1)
            for breakdown in cash_breakdowns
        ]
        cash_denomination_width = (
            max(
                table_header_metrics.horizontalAdvance("Denomination"),
                max(
                    (
                        body_metrics.horizontalAdvance(
                            f"${row['denomination']}"
                        )
                        for breakdown in cash_breakdowns
                        for row in breakdown["rows"]
                    ),
                    default=0,
                ),
            )
            + 6
        )
        cash_quantity_width = (
            max(
                table_header_metrics.horizontalAdvance("Quantity"),
                max(
                    (
                        body_metrics.horizontalAdvance(str(row["quantity"]))
                        for breakdown in cash_breakdowns
                        for row in breakdown["rows"]
                    ),
                    default=0,
                ),
            )
            + 3
        )
        cash_total_width = (
            max(
                table_header_metrics.horizontalAdvance("Row Total"),
                max(
                    (
                        body_metrics.horizontalAdvance(amount)
                        for breakdown in cash_breakdowns
                        for amount in (
                            [row["total"] for row in breakdown["rows"]]
                            + [breakdown["total"]]
                        )
                    ),
                    default=0,
                ),
            )
            + 3
        )
        cash_extra_width = max(
            0,
            right_column_width
            - cash_denomination_width
            - cash_quantity_width
            - cash_total_width,
        )
        cash_denomination_width += int(cash_extra_width * 0.35)
        cash_quantity_width += int(cash_extra_width * 0.25)
        cash_total_width = (
            right_column_width
            - cash_denomination_width
            - cash_quantity_width
        )
        right_column_height = sum(cash_table_heights) + column_gap_y * (
            len(cash_table_heights) - 1
        )

        header_height = 27
        totals_height = 44
        required_height = (
            header_height
            + section_gap
            + max(left_column_height, right_column_height)
            + section_gap
            + totals_height
        )
        scale = min(1.0, page.height() / required_height)

        painter.save()
        painter.translate(page.left(), page.top())
        painter.scale(scale, scale)

        painter.setFont(title_font)
        painter.drawText(
            QRect(0, 0, content_width // 2, header_height),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Balance Report",
        )
        painter.setFont(section_font)
        painter.drawText(
            QRect(content_width // 2, 0, content_width // 2, header_height),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"Report date: {report['report_date']}",
        )

        columns_top = header_height + section_gap

        def draw_transaction_table(y, title, detail_heading, rows):
            table_x = 0
            painter.setFont(section_font)
            painter.drawText(
                QRect(table_x, y, left_column_width, table_title_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                title,
            )
            header_y = y + table_title_height
            painter.setFont(table_header_font)
            painter.drawText(
                QRect(table_x + 4, header_y, detail_width - 8, table_header_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                detail_heading,
            )
            painter.drawText(
                QRect(
                    table_x + detail_width,
                    header_y,
                    amount_width - 4,
                    table_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Amount",
            )
            painter.drawLine(
                table_x,
                header_y + table_header_height,
                table_x + left_column_width,
                header_y + table_header_height,
            )

            row_y = header_y + table_header_height
            for detail, amount, row_height in rows:
                painter.setFont(body_font)
                painter.drawText(
                    QRect(
                        table_x + 4,
                        row_y + 1,
                        detail_width - 8,
                        row_height - 2,
                    ),
                    Qt.AlignmentFlag.AlignLeft
                    | Qt.AlignmentFlag.AlignVCenter
                    | Qt.TextFlag.TextWrapAnywhere,
                    detail,
                )
                painter.drawText(
                    QRect(
                        table_x + detail_width,
                        row_y + 1,
                        amount_width - 4,
                        row_height - 2,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    amount,
                )
                row_y += row_height
                painter.drawLine(
                    table_x, row_y, table_x + left_column_width, row_y
                )

            painter.drawLine(table_x, y, table_x, row_y)
            painter.drawLine(
                table_x + left_column_width,
                y,
                table_x + left_column_width,
                row_y,
            )
            painter.drawLine(
                table_x + detail_width,
                header_y,
                table_x + detail_width,
                row_y,
            )
            return row_y

        donation_end = draw_transaction_table(
            columns_top,
            "Donations",
            "Donor Name",
            donations,
        )
        draw_transaction_table(
            donation_end + column_gap_y,
            "Expenses",
            "Item",
            expenses,
        )

        cash_x = left_column_width + column_gap
        cash_y = columns_top
        for index, category_definition in enumerate(CASH_COUNT_CATEGORIES):
            breakdown = cash_breakdowns[index]
            table_y = cash_y
            painter.setFont(section_font)
            painter.drawText(
                QRect(cash_x, table_y, right_column_width, cash_title_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                category_definition[1],
            )

            header_y = table_y + cash_title_height
            denomination_width = cash_denomination_width
            quantity_width = cash_quantity_width
            row_total_width = cash_total_width
            painter.setFont(table_header_font)
            painter.drawText(
                QRect(
                    cash_x + 3,
                    header_y,
                    denomination_width - 3,
                    cash_header_height,
                ),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Denomination",
            )
            painter.drawText(
                QRect(
                    cash_x + denomination_width,
                    header_y,
                    quantity_width - 3,
                    cash_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Quantity",
            )
            painter.drawText(
                QRect(
                    cash_x + denomination_width + quantity_width,
                    header_y,
                    row_total_width - 3,
                    cash_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Row Total",
            )

            row_y = header_y + cash_header_height
            painter.drawLine(cash_x, row_y, cash_x + right_column_width, row_y)
            painter.setFont(body_font)
            for cash_row in breakdown["rows"]:
                painter.drawText(
                    QRect(
                        cash_x + 3,
                        row_y,
                        denomination_width - 3,
                        cash_row_height,
                    ),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    f"${cash_row['denomination']}",
                )
                painter.drawText(
                    QRect(
                        cash_x + denomination_width,
                        row_y,
                        quantity_width - 3,
                        cash_row_height,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(cash_row["quantity"]),
                )
                painter.drawText(
                    QRect(
                        cash_x + denomination_width + quantity_width,
                        row_y,
                        row_total_width - 3,
                        cash_row_height,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    cash_row["total"],
                )
                row_y += cash_row_height
                painter.drawLine(
                    cash_x, row_y, cash_x + right_column_width, row_y
                )

            painter.setFont(table_header_font)
            painter.drawText(
                QRect(
                    cash_x + 3,
                    row_y,
                    denomination_width + quantity_width - 6,
                    cash_row_height,
                ),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Total",
            )
            painter.drawText(
                QRect(
                    cash_x + denomination_width + quantity_width,
                    row_y,
                    row_total_width - 3,
                    cash_row_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                breakdown["total"],
            )
            row_y += cash_row_height
            painter.drawLine(
                cash_x, row_y, cash_x + right_column_width, row_y
            )
            painter.drawLine(cash_x, table_y, cash_x, row_y)
            painter.drawLine(
                cash_x + right_column_width,
                table_y,
                cash_x + right_column_width,
                row_y,
            )
            painter.drawLine(
                cash_x + denomination_width,
                header_y,
                cash_x + denomination_width,
                row_y,
            )
            painter.drawLine(
                cash_x + denomination_width + quantity_width,
                header_y,
                cash_x + denomination_width + quantity_width,
                row_y,
            )
            cash_y = row_y + column_gap_y

        totals_y = (
            columns_top
            + max(left_column_height, right_column_height)
            + section_gap
        )
        totals = (
            ("Total Income", report["total_income"]),
            ("Total Expenses", report["total_expenses"]),
            ("Net Activity", report["net_activity"]),
        )
        total_boundaries = (
            0,
            content_width // 3,
            2 * content_width // 3,
            content_width,
        )
        painter.setFont(total_font)
        painter.drawRect(QRect(0, totals_y, content_width, totals_height))
        for index, (label, amount) in enumerate(totals):
            x = total_boundaries[index]
            cell_width = total_boundaries[index + 1] - x
            if index:
                painter.drawLine(
                    x, totals_y, x, totals_y + totals_height
                )
            painter.drawText(
                QRect(x + 8, totals_y + 3, cell_width - 16, 16),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            painter.drawText(
                QRect(x + 8, totals_y + 19, cell_width - 16, 21),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                amount,
            )

        painter.restore()
    finally:
        painter.end()

    return scale
