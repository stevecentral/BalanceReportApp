import os
import tempfile
from pathlib import Path

from PySide6.QtCore import QBuffer, QIODevice, QMarginsF, QRect, Qt
from PySide6.QtGui import QFont, QFontMetrics, QPageLayout, QPageSize, QPainter, QPdfWriter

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
        _write_pdf(temporary_path, report)
        with open(temporary_path, "rb") as pdf_file:
            if pdf_file.read(5) != b"%PDF-":
                raise OSError("PDF generation did not produce a valid PDF file.")
        os.replace(temporary_path, destination_path)
    finally:
        if os.path.exists(temporary_path):
            os.remove(temporary_path)


def generate_report_pdf(report):
    buffer = QBuffer()
    if not buffer.open(QIODevice.OpenModeFlag.WriteOnly):
        raise OSError("Could not open the in-memory PDF buffer.")

    try:
        _write_pdf(buffer, report)
        pdf_data = bytes(buffer.data())
    finally:
        buffer.close()

    if pdf_data[:5] != b"%PDF-":
        raise OSError("PDF generation did not produce a valid PDF file.")
    return pdf_data


def _write_pdf(destination, report):
    writer = QPdfWriter(destination)
    writer.setResolution(96)
    writer.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    writer.setPageMargins(
        QMarginsF(18, 18, 18, 18),
        QPageLayout.Unit.Millimeter,
    )

    painter = QPainter()
    if not painter.begin(writer):
        raise OSError("Could not initialize the PDF writer.")

    try:
        painter.setPen(Qt.GlobalColor.black)
        page = writer.pageLayout().paintRectPixels(writer.resolution())
        left = page.left()
        right = page.right()
        top = page.top()
        bottom = page.bottom()
        content_width = page.width()
        y = top

        title_font = QFont("Arial", 19, QFont.Weight.Bold)
        heading_font = QFont("Arial", 13, QFont.Weight.Bold)
        body_font = QFont("Arial", 10)
        table_header_font = QFont("Arial", 10, QFont.Weight.Bold)
        amount_font = QFont("Arial", 10)
        metrics = QFontMetrics(body_font)

        painter.setFont(title_font)
        painter.drawText(
            QRect(left, y, content_width, 32),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            "Balance Report",
        )
        y += 38

        painter.setFont(body_font)
        painter.drawText(
            QRect(left, y, content_width, 22),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"Report date: {report['report_date']}",
        )
        y += 32

        summary_rows = []
        if report["opening_balance"] is not None:
            summary_rows.append(
                ("Opening Balance", report["opening_balance"])
            )
        summary_rows.append(("Total Donations", report["total_donations"]))
        summary_rows.extend(
            (label, report["cash_count_totals"][category])
            for category, label, _ in CASH_COUNT_CATEGORIES
        )
        summary_rows.extend(
            [
                ("Total Income", report["total_income"]),
                ("Total Expenses", report["total_expenses"]),
                ("Net Activity", report["net_activity"]),
            ]
        )
        if report["closing_balance"] is not None:
            summary_rows.append(
                ("Closing Balance", report["closing_balance"])
            )
        label_width = content_width - 140
        for label, amount in summary_rows:
            painter.setFont(
                heading_font
                if label in ("Total Income", "Net Activity", "Closing Balance")
                else body_font
            )
            height = 25
            painter.drawText(
                QRect(left, y, label_width, height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                label,
            )
            painter.drawText(
                QRect(right - 140, y, 140, height),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                amount,
            )
            y += height
        y += 18

        amount_width = 115
        detail_width = content_width - amount_width

        def draw_table_header(section_title, detail_label, amount_first):
            nonlocal y
            if y + 58 > bottom:
                writer.newPage()
                y = top

            painter.setFont(heading_font)
            painter.drawText(
                QRect(left, y, content_width, 25),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                section_title,
            )
            y += 28

            painter.setFont(table_header_font)
            if amount_first:
                painter.drawText(
                    QRect(left, y, amount_width, 24),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    "Amount",
                )
                painter.drawText(
                    QRect(left + amount_width + 10, y, detail_width - 10, 24),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    detail_label,
                )
            else:
                painter.drawText(
                    QRect(left, y, detail_width - 10, 24),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    detail_label,
                )
                painter.drawText(
                    QRect(left + detail_width, y, amount_width, 24),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    "Amount",
                )
            y += 25
            painter.drawLine(left, y, right, y)
            y += 7

        def draw_entries(section_title, entries, detail_label, detail_key, amount_first):
            nonlocal y
            draw_table_header(section_title, detail_label, amount_first)

            if not entries:
                entries_to_draw = [{"amount": "", detail_key: "No entries"}]
            else:
                entries_to_draw = entries

            for entry in entries_to_draw:
                detail = (
                    entry.get(detail_key)
                    or entry.get("description", "")
                    or "—"
                )
                available_width = detail_width - 12
                detail_rect = metrics.boundingRect(
                    0,
                    0,
                    available_width,
                    100000,
                    int(Qt.TextFlag.TextWordWrap),
                    detail,
                )
                row_height = max(25, detail_rect.height() + 8)

                if y + row_height > bottom:
                    writer.newPage()
                    y = top
                    draw_table_header(section_title, detail_label, amount_first)

                painter.setFont(amount_font)
                if amount_first:
                    amount_rect = QRect(left, y, amount_width, row_height)
                    detail_rect = QRect(
                        left + amount_width + 10,
                        y,
                        available_width,
                        row_height,
                    )
                else:
                    detail_rect = QRect(
                        left,
                        y,
                        available_width,
                        row_height,
                    )
                    amount_rect = QRect(
                        left + detail_width,
                        y,
                        amount_width,
                        row_height,
                    )
                painter.setFont(amount_font)
                painter.drawText(
                    amount_rect,
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignTop,
                    entry.get("amount", ""),
                )
                painter.setFont(body_font)
                painter.drawText(
                    detail_rect,
                    Qt.AlignmentFlag.AlignLeft
                    | Qt.AlignmentFlag.AlignTop
                    | Qt.TextFlag.TextWordWrap,
                    detail,
                )
                y += row_height
                painter.drawLine(left, y, right, y)
                y += 4

            y += 18

        def draw_cash_count_table(category):
            nonlocal y
            rows = category["rows"]
            row_height = 25
            table_height = (
                28
                + 25
                + 8
                + row_height * len(rows)
                + 3
                + row_height
                + 14
            )
            if y + table_height > bottom:
                writer.newPage()
                y = top

            painter.setFont(heading_font)
            painter.drawText(
                QRect(left, y, content_width, 25),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                category["label"],
            )
            y += 28

            denomination_width = 150
            quantity_width = 120
            total_width = content_width - denomination_width - quantity_width
            painter.setFont(table_header_font)
            painter.drawText(
                QRect(left, y, denomination_width, 24),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Denomination",
            )
            painter.drawText(
                QRect(left + denomination_width, y, quantity_width, 24),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Quantity",
            )
            painter.drawText(
                QRect(left + denomination_width + quantity_width, y, total_width, 24),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                "Row Total",
            )
            y += 25
            painter.drawLine(left, y, right, y)
            y += 8

            painter.setFont(body_font)
            for row in rows:
                painter.drawText(
                    QRect(left, y, denomination_width, row_height),
                    Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                    f"${row['denomination']}",
                )
                painter.drawText(
                    QRect(left + denomination_width, y, quantity_width, row_height),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    str(row["quantity"]),
                )
                painter.drawText(
                    QRect(left + denomination_width + quantity_width, y, total_width, row_height),
                    Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                    row["total"],
                )
                y += row_height

            painter.drawLine(left, y, right, y)
            y += 3
            painter.setFont(heading_font)
            painter.drawText(
                QRect(left, y, denomination_width + quantity_width, row_height),
                Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
                "Total",
            )
            painter.drawText(
                QRect(left + denomination_width + quantity_width, y, total_width, row_height),
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter,
                category["total"],
            )
            y += row_height + 14

        draw_entries(
            "Donations",
            report["donations"],
            "Donor Name",
            "donor_name",
            False,
        )
        draw_entries(
            "Expenses",
            report["expenses"],
            "Item",
            "description",
            False,
        )
        for category in report["cash_count_breakdowns"]:
            draw_cash_count_table(category)
    finally:
        painter.end()
