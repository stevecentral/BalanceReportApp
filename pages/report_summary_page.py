import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from PySide6.QtCore import QSettings, QStandardPaths, Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents
from services.cash_count import CASH_COUNT_CATEGORIES, cash_count_totals
from services.pdf_export import export_report_pdf
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TEXT_INPUT


class ReportSummaryPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Report Summary")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #bdbdbd;")
        self.status_label = QLabel("Saved")
        self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

        opening_card = QFrame()
        opening_card.setStyleSheet(CARD)
        opening_layout = QHBoxLayout(opening_card)
        opening_layout.setContentsMargins(20, 18, 20, 18)

        opening_label = QLabel("Opening Balance")
        opening_label.setStyleSheet("font-size: 15px; font-weight: 600;")
        self.opening_input = QLineEdit()
        self.opening_input.setPlaceholderText("Enter 100.00 or -25.00")
        self.opening_input.setStyleSheet(TEXT_INPUT)
        opening_layout.addWidget(opening_label)
        opening_layout.addWidget(self.opening_input)

        set_opening_button = QPushButton("Set Opening Balance")
        set_opening_button.setStyleSheet(PRIMARY_BUTTON)
        set_opening_button.clicked.connect(self.set_opening_balance)
        opening_layout.addWidget(set_opening_button)

        summary_card = QFrame()
        summary_card.setStyleSheet(CARD)
        summary_layout = QGridLayout(summary_card)
        summary_layout.setContentsMargins(24, 22, 24, 22)
        summary_layout.setHorizontalSpacing(24)
        summary_layout.setVerticalSpacing(14)

        self.opening_value = QLabel("Opening Balance: —")
        self.donations_value = QLabel("Total Donations: $0.00")
        self.cash_count_values = {
            category: QLabel(f"{label}: $0.00")
            for category, label, _denominations in CASH_COUNT_CATEGORIES
        }
        self.total_income_value = QLabel("Total Income: $0.00")
        self.expenses_value = QLabel("Total Expenses: $0.00")
        self.net_value = QLabel("Net Activity: $0.00")
        self.closing_value = QLabel("Closing Balance: unavailable")

        summary_values = (
            self.opening_value,
            self.donations_value,
            *self.cash_count_values.values(),
            self.total_income_value,
            self.expenses_value,
            self.net_value,
            self.closing_value,
        )
        for index, label in enumerate(summary_values):
            label.setStyleSheet("font-size: 18px; font-weight: 600;")
            summary_layout.addWidget(label, index // 2, index % 2)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("cash_count")
        )

        donations_button = QPushButton("Donations")
        donations_button.setStyleSheet(SECONDARY_BUTTON)
        donations_button.clicked.connect(
            lambda: self.app_window.show_page("donations")
        )

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        export_button = QPushButton("Export PDF")
        export_button.setStyleSheet(PRIMARY_BUTTON)
        export_button.clicked.connect(self.export_pdf)

        self.reports_folder_button = QPushButton("Reports Folder")
        self.reports_folder_button.setStyleSheet(SECONDARY_BUTTON)
        self.reports_folder_button.setToolTip(
            "Choose or change the default Reports folder"
        )
        self.reports_folder_button.clicked.connect(
            self.change_reports_folder
        )

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addWidget(donations_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(self.reports_folder_button)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(export_button)
        self._update_reports_folder_tooltip()

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 55, 100, 55)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addWidget(opening_card)
        layout.addWidget(summary_card)
        layout.addStretch()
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
            raise ValueError("Enter an opening balance.")
        if not re.fullmatch(r"[+-]?\d+(?:\.\d{1,2})?", text):
            raise ValueError(
                "Enter a valid opening balance with no more than two decimal places."
            )
        try:
            amount = Decimal(text)
        except InvalidOperation:
            raise ValueError("Enter a valid opening balance.")

        cents = int(amount * 100)
        if cents == 0 and text.startswith("-"):
            cents = 0
        return cents

    def set_opening_balance(self):
        try:
            cents = self.parse_opening_balance(self.opening_input.text())
        except ValueError as error:
            QMessageBox.warning(self, "Invalid Opening Balance", str(error))
            self.opening_input.setFocus()
            return

        self.app_window.set_opening_balance_cents(cents)
        self.app_window.mark_current_draft_dirty()
        self.refresh_summary()

    def update_date(self, report_date, entries=None):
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

        current_key = self.app_window.current_draft_key
        dirty = bool(
            self.app_window.report_drafts.get(current_key, {}).get(
                "dirty", False
            )
        )
        self.update_save_status(dirty)
        self.refresh_summary()

    def refresh_summary(self):
        summary = self.get_summary_data()
        opening_cents = summary["opening_balance_cents"]

        if opening_cents is None:
            self.opening_value.setText("Opening Balance: —")
            self.closing_value.setText("Closing Balance: unavailable")
        else:
            self.opening_value.setText(
                f"Opening Balance: {summary['opening_balance']}"
            )
            self.closing_value.setText(
                f"Closing Balance: {summary['closing_balance']}"
            )

        self.donations_value.setText(
            f"Total Donations: {summary['total_donations']}"
        )
        for category, label, _denominations in CASH_COUNT_CATEGORIES:
            self.cash_count_values[category].setText(
                f"{label}: {summary['cash_count_totals'][category]}"
            )
        self.total_income_value.setText(
            f"Total Income: {summary['total_income']}"
        )
        self.expenses_value.setText(
            f"Total Expenses: {summary['total_expenses']}"
        )
        self.net_value.setText(
            f"Net Activity: {summary['net_activity']}"
        )

    def get_summary_data(self):
        opening_cents = self.app_window.get_opening_balance_cents()
        donations = self.app_window.get_current_draft_entries()
        expenses = self.app_window.get_current_expense_entries()
        cash_totals = cash_count_totals(
            self.app_window.get_current_cash_counts()
        )
        donation_total = sum(entry["amount_cents"] for entry in donations)
        expense_total = sum(entry["amount_cents"] for entry in expenses)
        total_income = donation_total + sum(cash_totals.values())
        net = total_income - expense_total
        closing = (
            opening_cents + net if opening_cents is not None else None
        )

        return {
            "report_date": self.app_window.selected_report_date.toString(
                "MMMM d, yyyy"
            ),
            "opening_balance_cents": opening_cents,
            "opening_balance": (
                format_cents(opening_cents)
                if opening_cents is not None
                else "Unavailable"
            ),
            "total_donations": format_cents(donation_total),
            "cash_count_totals": {
                category: format_cents(total_cents)
                for category, total_cents in cash_totals.items()
            },
            "total_income": format_cents(total_income),
            "total_expenses": format_cents(expense_total),
            "net_activity": format_cents(net),
            "closing_balance": (
                format_cents(closing) if closing is not None else "Unavailable"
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
                    "description": entry["description"],
                }
                for entry in expenses
            ],
        }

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
        if self.app_window.get_opening_balance_cents() is None:
            QMessageBox.warning(
                self,
                "Opening Balance Required",
                "Set a valid opening balance before exporting the report.",
            )
            self.opening_input.setFocus()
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
        file_path, _selected_filter = QFileDialog.getSaveFileName(
            self,
            "Export Report as PDF",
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
