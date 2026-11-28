from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents, parse_amount
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TABLE, TEXT_INPUT


class ExpensesPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window
        self.entries = []
        self.editing_index = None

        title = QLabel("Expenses")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #bdbdbd;")
        self.status_label = QLabel("Saved")
        self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

        entry_card = QFrame()
        entry_card.setStyleSheet(CARD)
        entry_layout = QVBoxLayout(entry_card)
        entry_layout.setContentsMargins(20, 18, 20, 18)
        entry_layout.setSpacing(10)

        item_label = QLabel("Item")
        item_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        amount_label = QLabel("Amount")
        amount_label.setStyleSheet("font-size: 14px; font-weight: 600;")

        self.item_input = QLineEdit()
        self.item_input.setPlaceholderText("Enter expense item")
        self.item_input.setStyleSheet(TEXT_INPUT)

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("0.00")
        self.amount_input.setStyleSheet(TEXT_INPUT)

        self.save_button = QPushButton("Add Expense")
        self.save_button.setStyleSheet(PRIMARY_BUTTON)
        self.save_button.clicked.connect(self.save_entry)

        self.cancel_edit_button = QPushButton("Cancel Edit")
        self.cancel_edit_button.setStyleSheet(SECONDARY_BUTTON)
        self.cancel_edit_button.clicked.connect(self.cancel_edit)
        self.cancel_edit_button.hide()

        entry_layout.addWidget(item_label)
        entry_layout.addWidget(self.item_input)
        entry_layout.addWidget(amount_label)
        entry_layout.addWidget(self.amount_input)

        button_row = QHBoxLayout()
        button_row.addWidget(self.save_button)
        button_row.addWidget(self.cancel_edit_button)
        button_row.addStretch()
        entry_layout.addLayout(button_row)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Item", "Amount"])
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setMinimumHeight(220)
        self.table.setStyleSheet(TABLE)
        self.table.doubleClicked.connect(self.edit_selected_row)

        self.edit_button = QPushButton("Edit")
        self.edit_button.setStyleSheet(SECONDARY_BUTTON)
        self.edit_button.clicked.connect(self.edit_selected_row)

        self.remove_button = QPushButton("Remove")
        self.remove_button.setStyleSheet(SECONDARY_BUTTON)
        self.remove_button.clicked.connect(self.remove_selected_entry)

        preview_button = QPushButton("Return to Preview")
        preview_button.setStyleSheet(SECONDARY_BUTTON)
        preview_button.clicked.connect(
            lambda: self.app_window.show_page("report_summary")
        )

        donations_button = QPushButton("Back to Donations")
        donations_button.setStyleSheet(SECONDARY_BUTTON)
        donations_button.clicked.connect(
            lambda: self.app_window.show_page("donations")
        )

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        cash_count_button = QPushButton("Continue to Cash Count")
        cash_count_button.setStyleSheet(PRIMARY_BUTTON)
        cash_count_button.clicked.connect(
            lambda: self.app_window.show_page("cash_count")
        )

        table_button_row = QHBoxLayout()
        table_button_row.addWidget(self.edit_button)
        table_button_row.addWidget(self.remove_button)
        table_button_row.addStretch()
        table_button_row.addWidget(preview_button)

        summary_card = QFrame()
        summary_card.setStyleSheet(CARD)
        summary_layout = QHBoxLayout(summary_card)
        summary_layout.setContentsMargins(18, 14, 18, 14)

        self.donations_total = QLabel("Total Donations: $0.00")
        self.expenses_total = QLabel("Total Expenses: $0.00")
        self.net_activity = QLabel("Net Activity: $0.00")
        for label in (self.donations_total, self.expenses_total, self.net_activity):
            label.setStyleSheet("font-size: 16px; font-weight: 600;")
            summary_layout.addWidget(label)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(donations_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(cash_count_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 55, 100, 55)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addWidget(entry_card)
        layout.addWidget(self.table)
        layout.addLayout(table_button_row)
        layout.addWidget(summary_card)
        layout.addStretch()
        layout.addLayout(navigation_row)

        self.setLayout(layout)

    def update_date(self, report_date, entries=None):
        formatted_date = report_date.toString("MMMM d, yyyy")
        self.date_label.setText(f"Report date: {formatted_date}")
        self.entries = list(
            entries
            if entries is not None
            else self.app_window.get_current_expense_entries()
        )
        self.editing_index = None
        self.save_button.setText("Add Expense")
        self.cancel_edit_button.hide()
        self.item_input.clear()
        self.amount_input.clear()
        self.update_save_status(
            bool(
                self.app_window.report_drafts.get(
                    self.app_window.current_draft_key, {}
                ).get("dirty", False)
            )
        )
        self.refresh_table()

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

    def save_entry(self):
        try:
            cents = parse_amount(self.amount_input.text())
        except ValueError as error:
            QMessageBox.warning(self, "Invalid Amount", str(error))
            self.amount_input.setFocus()
            return

        entry = {
            "amount_cents": cents,
            "description": self.item_input.text().strip(),
        }
        if self.editing_index is None:
            self.entries.append(entry)
        else:
            self.entries[self.editing_index] = entry

        self.app_window.set_current_expense_entries(self.entries)
        self.app_window.mark_current_draft_dirty()
        self.cancel_edit()
        self.refresh_table()

    def edit_selected_row(self, *_args):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Expense Selected", "Select an expense to edit.")
            return

        self.editing_index = row
        entry = self.entries[row]
        cents = entry["amount_cents"]
        self.item_input.setText(entry["description"])
        self.amount_input.setText(f"{cents // 100}.{cents % 100:02d}")
        self.save_button.setText("Save Changes")
        self.cancel_edit_button.show()
        self.item_input.setFocus()
        self.item_input.selectAll()

    def cancel_edit(self):
        self.editing_index = None
        self.save_button.setText("Add Expense")
        self.cancel_edit_button.hide()
        self.item_input.clear()
        self.amount_input.clear()

    def remove_selected_entry(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Expense Selected", "Select an expense to remove.")
            return

        del self.entries[row]
        self.app_window.set_current_expense_entries(self.entries)
        self.app_window.mark_current_draft_dirty()
        self.cancel_edit()
        self.refresh_table()

    def refresh_table(self):
        self.table.setRowCount(len(self.entries))
        for row, entry in enumerate(self.entries):
            cents = entry["amount_cents"]
            item_item = QTableWidgetItem(entry["description"])
            amount_item = QTableWidgetItem(format_cents(cents))
            amount_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.table.setItem(row, 0, item_item)
            self.table.setItem(row, 1, amount_item)

        donations = sum(
            entry["amount_cents"]
            for entry in self.app_window.get_current_draft_entries()
        )
        expenses = sum(entry["amount_cents"] for entry in self.entries)
        net = donations - expenses

        self.donations_total.setText(
            f"Total Donations: {format_cents(donations)}"
        )
        self.expenses_total.setText(
            f"Total Expenses: {format_cents(expenses)}"
        )
        self.net_activity.setText(
            f"Net Activity: {format_cents(net)}"
        )
