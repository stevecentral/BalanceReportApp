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

        donation_width = int((content_width - 12) * 0.56)
        expense_width = content_width - donation_width - 12
        donation_amount_width = max(60, int(donation_width * 0.19))
        expense_amount_width = max(60, int(expense_width * 0.23))
        donation_detail_width = donation_width - donation_amount_width
        expense_detail_width = expense_width - expense_amount_width

        def table_rows(entries, detail_key, detail_width):
            if not entries:
                entries = [{"amount": "", detail_key: "No entries"}]
            return [
                (
                    entry.get(detail_key)
                    or entry.get("description", "")
                    or "—",
                    entry.get("amount", ""),
                    _wrapped_height(body_metrics, (
                        entry.get(detail_key)
                        or entry.get("description", "")
                        or "—"
                    ), detail_width),
                )
                for entry in entries
            ]

        donations = table_rows(
            report["donations"],
            "donor_name",
            donation_detail_width,
        )
        expenses = table_rows(
            report["expenses"],
            "description",
            expense_detail_width,
        )

        table_title_height = 18
        table_header_height = 17
        transaction_heights = (
            table_title_height
            + table_header_height
            + sum(row[2] for row in donations),
            table_title_height
            + table_header_height
            + sum(row[2] for row in expenses),
        )
        transaction_height = max(transaction_heights)

        cash_title_height = 18
        cash_header_height = 16
        cash_row_height = 16
        cash_table_height = max(
            cash_title_height
            + cash_header_height
            + cash_row_height
            * (len(category_definition[2]) + 1)
            for category_definition in CASH_COUNT_CATEGORIES
        )

        top = 0
        header_height = 27
        transaction_group_title_height = 20
        cash_group_title_height = 20
        totals_height = 44
        section_gap = 9
        required_height = (
            header_height
            + section_gap
            + transaction_group_title_height
            + transaction_height
            + section_gap
            + cash_group_title_height
            + cash_table_height
            + section_gap
            + totals_height
        )
        available_height = page.height()
        scale = min(1.0, available_height / required_height)

        painter.save()
        painter.translate(page.left(), page.top())
        painter.scale(scale, scale)

        painter.setFont(title_font)
        painter.drawText(
            QRect(0, top, content_width // 2, header_height),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Balance Report",
        )
        painter.setFont(section_font)
        painter.drawText(
            QRect(content_width // 2, top, content_width // 2, header_height),
            Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
            f"Report date: {report['report_date']}",
        )

        y = header_height + section_gap
        painter.setFont(section_font)
        painter.drawText(
            QRect(0, y, content_width, transaction_group_title_height),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Donations and Expenses",
        )
        y += transaction_group_title_height

        def draw_transaction_table(
            x,
            width,
            title,
            detail_heading,
            detail_width,
            amount_width,
            rows,
        ):
            table_y = y
            painter.setFont(section_font)
            painter.drawText(
                QRect(x, table_y, width, table_title_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                title,
            )
            header_y = table_y + table_title_height
            painter.setFont(table_header_font)
            painter.drawText(
                QRect(x + 4, header_y, detail_width - 8, table_header_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                detail_heading,
            )
            painter.drawText(
                QRect(
                    x + detail_width,
                    header_y,
                    amount_width - 4,
                    table_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Amount",
            )
            painter.drawLine(
                x,
                header_y + table_header_height,
                x + width,
                header_y + table_header_height,
            )

            row_y = header_y + table_header_height
            for detail, amount, row_height in rows:
                painter.setFont(body_font)
                painter.drawText(
                    QRect(x + 4, row_y + 1, detail_width - 8, row_height - 2),
                    Qt.AlignmentFlag.AlignLeft
                    | Qt.AlignmentFlag.AlignVCenter
                    | Qt.TextFlag.TextWrapAnywhere,
                    detail,
                )
                painter.drawText(
                    QRect(
                        x + detail_width,
                        row_y + 1,
                        amount_width - 4,
                        row_height - 2,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    amount,
                )
                row_y += row_height
                painter.drawLine(x, row_y, x + width, row_y)

            painter.drawLine(x, table_y, x, row_y)
            painter.drawLine(x + width, table_y, x + width, row_y)
            painter.drawLine(
                x + detail_width,
                header_y,
                x + detail_width,
                row_y,
            )

        draw_transaction_table(
            0,
            donation_width,
            "Donations",
            "Donor Name",
            donation_detail_width,
            donation_amount_width,
            donations,
        )
        draw_transaction_table(
            donation_width + 12,
            expense_width,
            "Expenses",
            "Item",
            expense_detail_width,
            expense_amount_width,
            expenses,
        )

        y += transaction_height + section_gap
        painter.setFont(section_font)
        painter.drawText(
            QRect(0, y, content_width, cash_group_title_height),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Cash Count",
        )
        y += cash_group_title_height

        table_gap = 10
        cash_table_width = (content_width - 2 * table_gap) // 3
        for index, category_definition in enumerate(CASH_COUNT_CATEGORIES):
            label = category_definition[1]
            x = index * (cash_table_width + table_gap)
            width = (
                content_width - x
                if index == 2
                else cash_table_width
            )
            category_rows = report["cash_count_breakdowns"][index]["rows"]
            total = report["cash_count_breakdowns"][index]["total"]
            painter.setFont(section_font)
            painter.drawText(
                QRect(x, y, width, cash_title_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )

            header_y = y + cash_title_height
            denomination_width = int(width * 0.24)
            quantity_width = int(width * 0.22)
            row_total_width = width - denomination_width - quantity_width
            painter.setFont(table_header_font)
            painter.drawText(
                QRect(x + 3, header_y, denomination_width - 3, cash_header_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Denomination",
            )
            painter.drawText(
                QRect(
                    x + denomination_width,
                    header_y,
                    quantity_width - 3,
                    cash_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Quantity",
            )
            painter.drawText(
                QRect(
                    x + denomination_width + quantity_width,
                    header_y,
                    row_total_width - 3,
                    cash_header_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Row Total",
            )
            row_y = header_y + cash_header_height
            painter.drawLine(x, row_y, x + width, row_y)
            painter.setFont(body_font)
            for cash_row in category_rows:
                row_height = cash_row_height
                painter.drawText(
                    QRect(
                        x + 3,
                        row_y,
                        denomination_width - 3,
                        row_height,
                    ),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    f"${cash_row['denomination']}",
                )
                painter.drawText(
                    QRect(
                        x + denomination_width,
                        row_y,
                        quantity_width - 3,
                        row_height,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(cash_row["quantity"]),
                )
                painter.drawText(
                    QRect(
                        x + denomination_width + quantity_width,
                        row_y,
                        row_total_width - 3,
                        row_height,
                    ),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    cash_row["total"],
                )
                row_y += row_height
                painter.drawLine(x, row_y, x + width, row_y)

            painter.setFont(table_header_font)
            painter.drawText(
                QRect(
                    x + 3,
                    row_y,
                    denomination_width + quantity_width - 6,
                    cash_row_height,
                ),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Total",
            )
            painter.drawText(
                QRect(
                    x + denomination_width + quantity_width,
                    row_y,
                    row_total_width - 3,
                    cash_row_height,
                ),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                total,
            )
            row_y += cash_row_height
            painter.drawLine(x, row_y, x + width, row_y)
            painter.drawLine(x, y, x, row_y)
            painter.drawLine(x + width, y, x + width, row_y)
            painter.drawLine(
                x + denomination_width,
                header_y,
                x + denomination_width,
                row_y,
            )
            painter.drawLine(
                x + denomination_width + quantity_width,
                header_y,
                x + denomination_width + quantity_width,
                row_y,
            )

        y += cash_table_height + section_gap
        total_width = content_width // 3
        totals = (
            ("Total Income", report["total_income"]),
            ("Total Expenses", report["total_expenses"]),
            ("Net Activity", report["net_activity"]),
        )
        painter.setFont(total_font)
        painter.drawRect(QRect(0, y, content_width, totals_height))
        for index, (label, amount) in enumerate(totals):
            x = index * total_width
            if index:
                painter.drawLine(x, y, x, y + totals_height)
            painter.drawText(
                QRect(x + 8, y + 3, total_width - 16, 16),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            painter.drawText(
                QRect(x + 8, y + 19, total_width - 16, 21),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                amount,
            )

        painter.restore()
    finally:
        painter.end()

    return scale
