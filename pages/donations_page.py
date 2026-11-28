import re
from decimal import Decimal, InvalidOperation

from PySide6.QtCore import Qt, QStringListModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCompleter,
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

from database.draft_repository import normalize_donor_name
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TABLE, TEXT_INPUT


def parse_amount(text):
    text = text.strip()
    if not text:
        raise ValueError("Enter an amount.")
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", text):
        raise ValueError("Enter a valid amount with no more than two decimal places.")

    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError("Enter a valid amount.")

    if amount <= 0:
        raise ValueError("Amount must be greater than zero.")

    cents = int(amount * 100)
    if cents <= 0:
        raise ValueError("Amount must be greater than zero.")
    return cents


def format_cents(cents):
    negative = cents < 0
    cents = abs(cents)
    value = f"${cents // 100}.{cents % 100:02d}"
    return f"-{value}" if negative else value


class DonationsPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window
        self.entries = []
        self.editing_index = None

        title = QLabel("Donations")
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

        donor_label = QLabel("Donor Name")
        donor_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        amount_label = QLabel("Amount")
        amount_label.setStyleSheet("font-size: 14px; font-weight: 600;")

        self.donor_input = QLineEdit()
        self.donor_input.setPlaceholderText("Enter donor name")
        self.donor_input.setStyleSheet(TEXT_INPUT)
        self.donor_input.setObjectName("donor_name_input")

        self.amount_input = QLineEdit()
        self.amount_input.setPlaceholderText("0.00")
        self.amount_input.setStyleSheet(TEXT_INPUT)

        self.donor_completer_model = QStringListModel(self)
        self.donor_completer = QCompleter(self.donor_completer_model, self)
        self.donor_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.donor_completer.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        self.donor_completer.setCompletionMode(
            QCompleter.CompletionMode.PopupCompletion
        )
        self.donor_input.setCompleter(self.donor_completer)
        self.donor_completer.activated.connect(self.select_donor_suggestion)

        self.save_button = QPushButton("Add Donation")
        self.save_button.setStyleSheet(PRIMARY_BUTTON)
        self.save_button.clicked.connect(self.save_entry)

        self.cancel_edit_button = QPushButton("Cancel Edit")
        self.cancel_edit_button.setStyleSheet(SECONDARY_BUTTON)
        self.cancel_edit_button.clicked.connect(self.cancel_edit)
        self.cancel_edit_button.hide()

        entry_layout.addWidget(donor_label)
        entry_layout.addWidget(self.donor_input)
        entry_layout.addWidget(amount_label)
        entry_layout.addWidget(self.amount_input)

        button_row = QHBoxLayout()
        button_row.addWidget(self.save_button)
        button_row.addWidget(self.cancel_edit_button)
        button_row.addStretch()
        entry_layout.addLayout(button_row)

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(["Donor Name", "Amount"])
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

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("report_setup")
        )

        expenses_button = QPushButton("Continue to Expenses")
        expenses_button.setStyleSheet(PRIMARY_BUTTON)
        expenses_button.clicked.connect(
            lambda: self.app_window.show_page("expenses")
        )

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        total_label = QLabel("Running Total:")
        total_label.setStyleSheet("font-size: 18px; font-weight: 600;")
        self.total_value = QLabel("$0.00")
        self.total_value.setStyleSheet("font-size: 22px; font-weight: bold;")

        table_button_row = QHBoxLayout()
        table_button_row.addWidget(self.edit_button)
        table_button_row.addWidget(self.remove_button)
        table_button_row.addStretch()
        table_button_row.addWidget(total_label)
        table_button_row.addWidget(self.total_value)
        table_button_row.addWidget(preview_button)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(expenses_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 55, 100, 55)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addWidget(entry_card)
        layout.addWidget(self.table)
        layout.addLayout(table_button_row)
        layout.addStretch()
        layout.addLayout(navigation_row)

        self.setLayout(layout)

    def update_date(self, report_date, entries=None):
        formatted_date = report_date.toString("MMMM d, yyyy")
        self.date_label.setText(f"Report date: {formatted_date}")
        self.entries = list(entries if entries is not None else self.app_window.get_current_draft_entries())
        self.editing_index = None
        self.save_button.setText("Add Donation")
        self.cancel_edit_button.hide()
        self.amount_input.clear()
        self.donor_input.clear()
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
            self.status_label.setStyleSheet("font-size: 14px; font-weight: 600; color: #f0b36a;")
        else:
            self.status_label.setText("Saved")
            self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

    def parse_amount(self, text):
        return parse_amount(text)

    def format_cents(self, cents):
        return format_cents(cents)

    def save_entry(self):
        donor_name = normalize_donor_name(self.donor_input.text())
        if not donor_name:
            QMessageBox.warning(self, "Donor Name Required", "Enter a donor name.")
            self.donor_input.setFocus()
            return

        try:
            cents = self.parse_amount(self.amount_input.text())
        except ValueError as error:
            QMessageBox.warning(self, "Invalid Amount", str(error))
            self.amount_input.setFocus()
            return

        entry = {
            "amount_cents": cents,
            "donor_name": donor_name,
            "donor_id": (
                self.entries[self.editing_index].get("donor_id")
                if self.editing_index is not None
                else None
            ),
            "description": (
                self.entries[self.editing_index].get("description", "")
                if self.editing_index is not None
                else ""
            ),
        }

        if self.editing_index is None:
            self.entries.append(entry)
        else:
            self.entries[self.editing_index] = entry

        self.app_window.set_current_draft_entries(self.entries)
        self.app_window.mark_current_draft_dirty()
        self.cancel_edit()
        self.refresh_table()

    def edit_selected_row(self, *_args):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Donation Selected", "Select a donation to edit.")
            return

        self.editing_index = row
        entry = self.entries[row]
        cents = entry["amount_cents"]
        self.donor_input.setText(entry.get("donor_name", ""))
        self.amount_input.setText(f"{cents // 100}.{cents % 100:02d}")
        self.save_button.setText("Save Changes")
        self.cancel_edit_button.show()
        self.donor_input.setFocus()
        self.donor_input.selectAll()

    def cancel_edit(self):
        self.editing_index = None
        self.save_button.setText("Add Donation")
        self.cancel_edit_button.hide()
        self.donor_input.clear()
        self.amount_input.clear()

    def remove_selected_entry(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Donation Selected", "Select a donation to remove.")
            return

        del self.entries[row]
        self.app_window.set_current_draft_entries(self.entries)
        self.app_window.mark_current_draft_dirty()
        self.cancel_edit()
        self.refresh_table()

    def refresh_table(self):
        self.table.setRowCount(len(self.entries))
        for row, entry in enumerate(self.entries):
            cents = entry["amount_cents"]
            donor_name = entry.get("donor_name") or entry.get("description", "")
            donor_item = QTableWidgetItem(donor_name)
            amount_item = QTableWidgetItem(f"{cents // 100}.{cents % 100:02d}")
            amount_item.setTextAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.table.setItem(row, 0, donor_item)
            self.table.setItem(row, 1, amount_item)

        total_cents = sum(entry["amount_cents"] for entry in self.entries)
        self.total_value.setText(self.format_cents(total_cents))

    def refresh_donor_suggestions(self):
        try:
            donors = self.app_window.draft_repository.list_donors()
        except Exception as error:
            QMessageBox.critical(
                self,
                "Donor Directory Error",
                f"Could not load donor names:\n{error}",
            )
            return
        self.donor_completer_model.setStringList(
            [donor["display_name"] for donor in donors]
        )

    def select_donor_suggestion(self, donor_name):
        self.donor_input.setText(donor_name)