import re
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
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
        summary_layout = QVBoxLayout(summary_card)
        summary_layout.setContentsMargins(24, 22, 24, 22)
        summary_layout.setSpacing(14)

        self.opening_value = QLabel("Opening Balance: —")
        self.donations_value = QLabel("Total Donations: $0.00")
        self.expenses_value = QLabel("Total Expenses: $0.00")
        self.net_value = QLabel("Net Activity: $0.00")
        self.closing_value = QLabel("Closing Balance: unavailable")

        for label in (
            self.opening_value,
            self.donations_value,
            self.expenses_value,
            self.net_value,
            self.closing_value,
        ):
            label.setStyleSheet("font-size: 18px; font-weight: 600;")
            summary_layout.addWidget(label)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("expenses")
        )

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(save_draft_button)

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
        opening_cents = self.app_window.get_opening_balance_cents()
        donations = sum(
            entry["amount_cents"]
            for entry in self.app_window.get_current_draft_entries()
        )
        expenses = sum(
            entry["amount_cents"]
            for entry in self.app_window.get_current_expense_entries()
        )
        net = donations - expenses

        if opening_cents is None:
            self.opening_value.setText("Opening Balance: —")
            self.closing_value.setText("Closing Balance: unavailable")
        else:
            self.opening_value.setText(
                f"Opening Balance: {format_cents(opening_cents)}"
            )
            closing = opening_cents + net
            self.closing_value.setText(
                f"Closing Balance: {format_cents(closing)}"
            )

        self.donations_value.setText(
            f"Total Donations: {format_cents(donations)}"
        )
        self.expenses_value.setText(
            f"Total Expenses: {format_cents(expenses)}"
        )
        self.net_value.setText(
            f"Net Activity: {format_cents(net)}"
        )
