from PySide6.QtCore import Qt, QStringListModel
from PySide6.QtWidgets import (
    QAbstractItemView,
    QCheckBox,
    QCompleter,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from database.draft_repository import normalize_donor_name
from pages.donations_page import format_cents, parse_amount
from pages.detail_cell_delegate import DetailCellDelegate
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

        item_amount_row = QHBoxLayout()
        item_field = QVBoxLayout()
        item_field.addWidget(item_label)
        item_field.addWidget(self.item_input)
        amount_field = QVBoxLayout()
        amount_field.addWidget(amount_label)
        amount_field.addWidget(self.amount_input)
        item_amount_row.addLayout(item_field, 1)
        item_amount_row.addLayout(amount_field, 1)

        description_group = QFrame()
        description_group.setObjectName("donated_expense_options")
        description_group.setStyleSheet(
            "QFrame#donated_expense_options {"
            "background-color: #2b2b2b;"
            "border: 1px solid #484848;"
            "border-radius: 8px;"
            "}"
        )
        description_group_layout = QVBoxLayout(description_group)
        description_group_layout.setContentsMargins(12, 8, 12, 8)
        description_group_layout.setSpacing(6)

        description_label = QLabel("Description (optional)")
        description_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.details_input = QLineEdit()
        self.details_input.setPlaceholderText("Enter an optional description")
        self.details_input.setStyleSheet(TEXT_INPUT)
        details_row = QHBoxLayout()
        details_row.addWidget(self.details_input, 1)
        self.donated_checkbox = QCheckBox("Donated")
        self.donated_checkbox.toggled.connect(self.donated_checkbox_toggled)
        details_row.addWidget(self.donated_checkbox)

        self.donor_label = QLabel("Donor Name")
        self.donor_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.donor_input = QLineEdit()
        self.donor_input.setPlaceholderText("Select or enter donor name")
        self.donor_input.setStyleSheet(TEXT_INPUT)
        self.donor_input.setObjectName("donated_expense_donor_input")
        self.donor_completer_model = QStringListModel(self)
        self.donor_completer = QCompleter(self.donor_completer_model, self)
        self.donor_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.donor_completer.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        self.donor_completer.setCompletionMode(
            QCompleter.CompletionMode.PopupCompletion
        )
        self.donor_input.setCompleter(self.donor_completer)
        self.donor_completer.activated.connect(self.donor_input.setText)
        self.donor_row = QWidget()
        donor_row = QHBoxLayout(self.donor_row)
        donor_row.setContentsMargins(24, 0, 0, 0)
        donor_row.setSpacing(8)
        donor_row.addWidget(self.donor_label)
        donor_row.addWidget(self.donor_input, 1)
        self.donor_row.hide()

        description_group_layout.addWidget(description_label)
        description_group_layout.addLayout(details_row)
        description_group_layout.addWidget(self.donor_row)

        self.save_button = QPushButton("Add Expense")
        self.save_button.setStyleSheet(PRIMARY_BUTTON)
        self.save_button.clicked.connect(self.save_entry)

        self.cancel_edit_button = QPushButton("Cancel Edit")
        self.cancel_edit_button.setStyleSheet(SECONDARY_BUTTON)
        self.cancel_edit_button.clicked.connect(self.cancel_edit)
        self.cancel_edit_button.hide()

        entry_layout.addLayout(item_amount_row)
        entry_layout.addWidget(description_group)

        button_row = QHBoxLayout()
        button_row.addWidget(self.save_button)
        button_row.addWidget(self.cancel_edit_button)
        button_row.addStretch()
        entry_layout.addLayout(button_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Item", "Description", "Amount"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            2, QHeaderView.ResizeMode.ResizeToContents
        )
        self.table.setItemDelegateForColumn(
            0, DetailCellDelegate(self.table)
        )
        self.table.setTextElideMode(Qt.TextElideMode.ElideRight)
        self.table.setWordWrap(False)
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

        self.donations_total = QLabel("Cash Donations: $0.00")
        self.expenses_total = QLabel("Total Expenses: $0.00")
        self.donated_total = QLabel("Donated Purchases: $0.00")
        self.net_activity = QLabel("Net Activity: $0.00")
        for label in (
            self.donations_total,
            self.expenses_total,
            self.donated_total,
            self.net_activity,
        ):
            label.setStyleSheet("font-size: 16px; font-weight: 600;")
            summary_layout.addWidget(label)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(donations_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(cash_count_button)

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(100, 55, 100, 55)
        content_layout.setSpacing(16)
        content_layout.addWidget(title)
        content_layout.addWidget(self.date_label)
        content_layout.addWidget(entry_card)
        content_layout.addWidget(self.table)
        content_layout.addLayout(table_button_row)
        content_layout.addWidget(summary_card)
        content_layout.addStretch()
        content_layout.addLayout(navigation_row)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll_area.setWidget(content)
        self.scroll_area = scroll_area

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(scroll_area)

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
        self.details_input.clear()
        self.donated_checkbox.setChecked(False)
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

        donated = self.donated_checkbox.isChecked()
        donor_name = (
            normalize_donor_name(self.donor_input.text())
            if donated
            else ""
        )
        if donated and not donor_name:
            QMessageBox.warning(
                self,
                "Donor Name Required",
                "Enter a donor name for a donated expense.",
            )
            self.donor_input.setFocus()
            return

        entry = {
            "amount_cents": cents,
            "description": self.item_input.text().strip(),
            "details": self.details_input.text(),
            "donated": donated,
            "donor_name": donor_name,
            "donor_id": (
                self.entries[self.editing_index].get("donor_id")
                if self.editing_index is not None
                else None
            ),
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
        self.details_input.setText(entry.get("details", ""))
        self.donated_checkbox.setChecked(bool(entry.get("donated")))
        self.donor_input.setText(entry.get("donor_name", ""))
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
        self.details_input.clear()
        self.donated_checkbox.setChecked(False)
        self.donor_input.clear()

    def donated_checkbox_toggled(self, checked):
        self.donor_row.setVisible(checked)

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
            if entry.get("donated"):
                donated_detail = (
                    "Donated by "
                    f"{entry.get('donor_name') or 'Donor required'}"
                )
                item_item.setData(
                    Qt.ItemDataRole.UserRole,
                    donated_detail,
                )
                item_item.setToolTip(
                    f"{entry['description']}\n{donated_detail}"
                )

            details = entry.get("details", "")
            details_item = QTableWidgetItem(details)
            details_item.setToolTip(details)
            amount_item = QTableWidgetItem(format_cents(cents))
            amount_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight
                | (
                    Qt.AlignmentFlag.AlignTop
                    if entry.get("donated")
                    else Qt.AlignmentFlag.AlignVCenter
                )
            )
            self.table.setItem(row, 0, item_item)
            self.table.setItem(row, 1, details_item)
            self.table.setItem(row, 2, amount_item)
            self.table.setRowHeight(row, 44 if entry.get("donated") else 36)

        donations = sum(
            entry["amount_cents"]
            for entry in self.app_window.get_current_draft_entries()
        )
        expenses = sum(
            entry["amount_cents"]
            for entry in self.entries
            if not entry.get("donated")
        )
        donated_purchases = sum(
            entry["amount_cents"]
            for entry in self.entries
            if entry.get("donated")
        )
        net = donations - expenses

        self.donations_total.setText(
            f"Cash Donations: {format_cents(donations)}"
        )
        self.expenses_total.setText(
            f"Total Expenses: {format_cents(expenses)}"
        )
        self.donated_total.setText(
            f"Donated Purchases: {format_cents(donated_purchases)}"
        )
        self.net_activity.setText(
            f"Net Activity: {format_cents(net)}"
        )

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
