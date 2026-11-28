import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from PySide6.QtCore import QByteArray, QBuffer, QIODevice, QSettings, QStandardPaths
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents
from services.cash_count import (
    CASH_COUNT_CATEGORIES,
    cash_count_totals,
)
from services.pdf_export import export_report_pdf, generate_report_pdf
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TEXT_INPUT


class ReportSummaryPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window
        self._preview_buffer = QBuffer(self)
        self.pdf_document = QPdfDocument(self)

        title = QLabel("Report Preview")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #bdbdbd;")
        self.status_label = QLabel("Saved")
        self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

        opening_card = QFrame()
        opening_card.setStyleSheet(CARD)
        opening_layout = QVBoxLayout(opening_card)
        opening_layout.setContentsMargins(18, 12, 18, 12)
        opening_layout.setSpacing(6)

        opening_input_row = QHBoxLayout()
        opening_label = QLabel(
            "Opening Balance (amount on hand before this report period)"
        )
        opening_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.opening_input = QLineEdit()
        self.opening_input.setPlaceholderText("Optional, e.g. 100.00 or -25.00")
        self.opening_input.setStyleSheet(TEXT_INPUT)
        self.opening_input.setObjectName("opening_balance_input")
        self.opening_input.editingFinished.connect(self.set_opening_balance)
        opening_input_row.addWidget(opening_label)
        opening_input_row.addWidget(self.opening_input, 1)

        self.set_opening_button = QPushButton("Apply")
        self.set_opening_button.setStyleSheet(SECONDARY_BUTTON)
        self.set_opening_button.clicked.connect(self.set_opening_balance)
        opening_input_row.addWidget(self.set_opening_button)
        opening_layout.addLayout(opening_input_row)

        self.opening_error_label = QLabel()
        self.opening_error_label.setStyleSheet("color: #ff7777; font-size: 13px;")
        self.opening_error_label.hide()
        opening_layout.addWidget(self.opening_error_label)

        edit_row = QHBoxLayout()
        self.edit_donations_button = QPushButton("Edit Donations")
        self.edit_expenses_button = QPushButton("Edit Expenses")
        self.edit_cash_count_button = QPushButton("Edit Cash Count")
        for button, page in (
            (self.edit_donations_button, "donations"),
            (self.edit_expenses_button, "expenses"),
            (self.edit_cash_count_button, "cash_count"),
        ):
            button.setStyleSheet(SECONDARY_BUTTON)
            button.clicked.connect(self._page_navigation(page))
            edit_row.addWidget(button)
        edit_row.addStretch()

        self.pdf_view = QPdfView()
        self.pdf_view.setObjectName("report_pdf_preview")
        self.pdf_view.setDocument(self.pdf_document)
        self.pdf_view.setPageMode(QPdfView.PageMode.MultiPage)
        self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitToWidth)
        self.pdf_view.setStyleSheet(
            "QPdfView { background-color: #242424; border: 1px solid #484848; }"
        )

        self.preview_error_label = QLabel()
        self.preview_error_label.setStyleSheet(
            "font-size: 15px; color: #ff7777; padding: 18px;"
        )
        self.preview_error_label.setWordWrap(True)
        self.preview_error_label.hide()

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("cash_count")
        )

        self.reports_folder_button = QPushButton("Reports Folder")
        self.reports_folder_button.setStyleSheet(SECONDARY_BUTTON)
        self.reports_folder_button.setToolTip(
            "Choose or change the default Reports folder"
        )
        self.reports_folder_button.clicked.connect(self.change_reports_folder)

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.save_draft)

        export_button = QPushButton("Save PDF")
        export_button.setStyleSheet(PRIMARY_BUTTON)
        export_button.clicked.connect(self.export_pdf)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(self.reports_folder_button)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(export_button)
        self._update_reports_folder_tooltip()

        layout = QVBoxLayout()
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addWidget(opening_card)
        layout.addLayout(edit_row)
        layout.addWidget(self.pdf_view, 1)
        layout.addWidget(self.preview_error_label)
        layout.addLayout(navigation_row)
        self.setLayout(layout)

    def update_save_status(self, dirty):
        if dirty:
            self.status_label.setText("Unsaved changes")
            self.status_label.setStyleSheet(
                "font-size: 14px; font-weight: 600; color: #f0b36a;"
            )
        else:
            self.status_label.setText("Saved")
            self.status_label.setStyleSheet(
                "font-size: 14px; color: #bdbdbd;"
            )

    def parse_opening_balance(self, text):
        text = text.strip()
        if not text:
            return None
        if not re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", text):
            raise ValueError(
                "Enter a valid opening balance with no more than two decimal places."
            )
        try:
            amount = Decimal(text)
        except InvalidOperation as error:
            raise ValueError("Enter a valid opening balance.") from error
        return int(amount * 100)

    def set_opening_balance(self):
        try:
            cents = self.parse_opening_balance(self.opening_input.text())
        except ValueError as error:
            self.opening_error_label.setText(str(error))
            self.opening_error_label.show()
            self.opening_input.setFocus()
            return False

        self.opening_error_label.clear()
        self.opening_error_label.hide()
        if cents != self.app_window.get_opening_balance_cents():
            self.app_window.set_opening_balance_cents(cents)
            self.app_window.mark_current_draft_dirty()
        self.refresh_preview()
        return True

    def save_draft(self):
        if self.set_opening_balance():
            self.app_window.save_current_draft()

    def update_date(self, report_date):
        formatted_date = report_date.toString("MMMM d, yyyy")
        self.date_label.setText(f"Report date: {formatted_date}")
        opening_cents = self.app_window.get_opening_balance_cents()
        if opening_cents is None:
            self.opening_input.clear()
        else:
            sign = "-" if opening_cents < 0 else ""
            absolute = abs(opening_cents)
            self.opening_input.setText(
                f"{sign}{absolute // 100}.{absolute % 100:02d}"
            )

        self.opening_error_label.clear()
        self.opening_error_label.hide()
        current_key = self.app_window.current_draft_key
        dirty = bool(
            self.app_window.report_drafts.get(current_key, {}).get(
                "dirty", False
            )
        )
        self.update_save_status(dirty)
        self.refresh_preview()

    def _page_navigation(self, page_name):
        def navigate():
            self.app_window.show_page(page_name)

        return navigate

    def get_summary_data(self):
        opening_cents = self.app_window.get_opening_balance_cents()
        donations = self.app_window.get_current_draft_entries()
        expenses = self.app_window.get_current_expense_entries()
        cash_counts = self.app_window.get_current_cash_counts()
        cash_totals = cash_count_totals(cash_counts)
        donation_total = sum(entry["amount_cents"] for entry in donations)
        expense_total = sum(entry["amount_cents"] for entry in expenses)
        total_income = donation_total + sum(cash_totals.values())
        net = total_income - expense_total
        closing = (
            opening_cents + net if opening_cents is not None else None
        )
        cash_count_breakdowns = []
        for category, label, denominations in CASH_COUNT_CATEGORIES:
            category_counts = cash_counts[category]
            cash_count_breakdowns.append(
                {
                    "category": category,
                    "label": label,
                    "rows": [
                        {
                            "denomination": denomination,
                            "quantity": category_counts[denomination],
                            "total": format_cents(
                                category_counts[denomination]
                                * denomination
                                * 100
                            ),
                        }
                        for denomination in denominations
                    ],
                    "total": format_cents(cash_totals[category]),
                }
            )

        return {
            "report_date": self.app_window.selected_report_date.toString(
                "MMMM d, yyyy"
            ),
            "opening_balance_cents": opening_cents,
            "opening_balance": (
                format_cents(opening_cents)
                if opening_cents is not None
                else None
            ),
            "total_donations": format_cents(donation_total),
            "cash_count_totals": {
                category: format_cents(total_cents)
                for category, total_cents in cash_totals.items()
            },
            "cash_count_breakdowns": cash_count_breakdowns,
            "total_income": format_cents(total_income),
            "total_expenses": format_cents(expense_total),
            "net_activity": format_cents(net),
            "closing_balance": (
                format_cents(closing) if closing is not None else None
            ),
            "donations": [
                {
                    "amount": format_cents(entry["amount_cents"]),
                    "donor_name": (
                        entry.get("donor_name")
                        or entry.get("description", "")
                    ),
                    "description": entry.get("description", ""),
                }
                for entry in donations
            ],
            "expenses": [
                {
                    "amount": format_cents(entry["amount_cents"]),
                    "description": entry.get("description", ""),
                }
                for entry in expenses
            ],
        }

    def refresh_preview(self):
        try:
            pdf_data = generate_report_pdf(self.get_summary_data())
            self.pdf_document.close()
            self._preview_buffer.close()
            self._preview_buffer.setData(QByteArray(pdf_data))
            if not self._preview_buffer.open(
                QIODevice.OpenModeFlag.ReadOnly
            ):
                raise OSError("Could not open the in-memory PDF preview.")
            self.pdf_document.load(self._preview_buffer)
            if self.pdf_document.status() == QPdfDocument.Status.Error:
                raise RuntimeError(
                    f"Could not load generated PDF preview: "
                    f"{self.pdf_document.error()}"
                )
            if self.pdf_document.pageCount() < 1:
                raise RuntimeError("The generated PDF preview contains no pages.")
        except (OSError, RuntimeError) as error:
            self.pdf_view.hide()
            self.preview_error_label.setText(
                f"Could not generate the report preview:\n{error}"
            )
            self.preview_error_label.show()
            return

        self.preview_error_label.clear()
        self.preview_error_label.hide()
        self.pdf_view.show()

    def _reports_settings(self):
        return QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "BalanceReportApp",
            "BalanceReportApp",
        )

    def _reports_base_folder(self):
        return self._reports_settings().value(
            "reports/base_folder", "", type=str
        )

    def _save_reports_base_folder(self, folder):
        settings = self._reports_settings()
        settings.setValue("reports/base_folder", folder)
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            QMessageBox.critical(
                self,
                "Reports Folder Not Saved",
                "Could not save the default Reports folder locally. "
                "Check your user settings permissions and try again.",
            )
            return False

        self._update_reports_folder_tooltip(folder)
        return True

    def _update_reports_folder_tooltip(self, folder=None):
        if folder is None:
            folder = self._reports_base_folder()
        tooltip = (
            f"Default Reports folder: {folder}"
            if folder
            else "Choose or change the default Reports folder"
        )
        self.reports_folder_button.setToolTip(tooltip)

    def _choose_reports_base_folder(self):
        current_folder = self._reports_base_folder()
        initial_folder = (
            current_folder
            if current_folder and Path(current_folder).is_dir()
            else QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DocumentsLocation
            )
        )
        folder = QFileDialog.getExistingDirectory(
            self,
            "Choose Reports Folder",
            initial_folder,
        )
        if not folder:
            return None
        if not self._save_reports_base_folder(folder):
            return None
        return Path(folder)

    def change_reports_folder(self):
        self._choose_reports_base_folder()

    def export_pdf(self):
        if not self.set_opening_balance():
            return

        base_folder = self._reports_base_folder()
        if not base_folder:
            selected_folder = self._choose_reports_base_folder()
            if selected_folder is None:
                return
            base_folder = str(selected_folder)

        date_key = self.app_window.selected_report_date.toString("yyyy-MM-dd")
        report_date = self.app_window.selected_report_date
        suggested_path = str(
            Path(base_folder)
            / report_date.toString("yyyy")
            / report_date.toString("MM")
            / f"Balance-Report-{date_key}.pdf"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Report as PDF",
            suggested_path,
            "PDF files (*.pdf)",
        )
        if not file_path:
            return

        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        destination_path = Path(file_path)
        try:
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            export_report_pdf(destination_path, self.get_summary_data())
        except OSError as error:
            QMessageBox.critical(
                self,
                "PDF Export Failed",
                f"Could not write the report to:\n{destination_path}\n\n"
                f"{error}\n\nCheck that the destination is available and "
                "writable, or choose another location.",
            )
