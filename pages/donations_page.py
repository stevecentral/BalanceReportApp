import re
from decimal import Decimal, InvalidOperation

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
from pages.detail_cell_delegate import DetailCellDelegate
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TABLE, TEXT_INPUT


def parse_amount(text, allow_zero=False):
    text = text.strip()
    if not text:
        raise ValueError("Enter an amount.")
    if not re.fullmatch(r"\d+(?:\.\d{1,2})?", text):
        raise ValueError("Enter a valid amount with no more than two decimal places.")

    try:
        amount = Decimal(text)
    except InvalidOperation:
        raise ValueError("Enter a valid amount.")

    if amount < 0 or (amount == 0 and not allow_zero):
        raise ValueError("Amount must be greater than zero.")

    cents = int(amount * 100)
    if cents < 0 or (cents == 0 and not allow_zero):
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

        memo_label = QLabel("Memo (optional)")
        memo_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.memo_input = QLineEdit()
        self.memo_input.setPlaceholderText("Enter a memo")
        self.memo_input.setStyleSheet(TEXT_INPUT)

        membership_group = QFrame()
        membership_group.setObjectName("membership_options")
        membership_group.setStyleSheet(
            "QFrame#membership_options {"
            "background-color: #2b2b2b;"
            "border: 1px solid #484848;"
            "border-radius: 8px;"
            "}"
        )
        membership_group_layout = QVBoxLayout(membership_group)
        membership_group_layout.setContentsMargins(12, 8, 12, 8)
        membership_group_layout.setSpacing(6)
        self.membership_checkbox = QCheckBox("Membership")
        self.membership_checkbox.toggled.connect(
            self.membership_checkbox_toggled
        )
        self.membership_amount_label = QLabel("Membership Amount")
        self.membership_amount_input = QLineEdit()
        self.membership_amount_input.setPlaceholderText("200.00")
        self.membership_amount_input.setStyleSheet(TEXT_INPUT)
        self.membership_amount_row = QWidget()
        membership_amount_layout = QHBoxLayout(self.membership_amount_row)
        membership_amount_layout.setContentsMargins(24, 0, 0, 0)
        membership_amount_layout.addWidget(self.membership_amount_label)
        membership_amount_layout.addWidget(self.membership_amount_input)
        membership_amount_layout.addStretch()
        self.membership_amount_row.hide()
        membership_group_layout.addWidget(self.membership_checkbox)
        membership_group_layout.addWidget(self.membership_amount_row)

        self.donor_completer_model = QStringListModel(self)
        self.donor_completer = QCompleter(self.donor_completer_model, self)
        self.donor_completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        self.donor_completer.setFilterMode(Qt.MatchFlag.MatchStartsWith)
        self.donor_completer.setCompletionMode(
            QCompleter.CompletionMode.PopupCompletion
        )
        self.donor_input.setCompleter(self.donor_completer)
        self.donor_completer.activated.connect(self.select_donor_suggestion)

        donor_amount_row = QHBoxLayout()
        donor_field = QVBoxLayout()
        donor_field.addWidget(donor_label)
        donor_field.addWidget(self.donor_input)
        amount_field = QVBoxLayout()
        amount_field.addWidget(amount_label)
        amount_field.addWidget(self.amount_input)
        donor_amount_row.addLayout(donor_field, 1)
        donor_amount_row.addLayout(amount_field, 1)

        self.save_button = QPushButton("Add Donation")
        self.save_button.setStyleSheet(PRIMARY_BUTTON)
        self.save_button.clicked.connect(self.save_entry)

        self.cancel_edit_button = QPushButton("Cancel Edit")
        self.cancel_edit_button.setStyleSheet(SECONDARY_BUTTON)
        self.cancel_edit_button.clicked.connect(self.cancel_edit)
        self.cancel_edit_button.hide()

        entry_layout.addLayout(donor_amount_row)
        entry_layout.addWidget(memo_label)
        entry_layout.addWidget(self.memo_input)
        entry_layout.addWidget(membership_group)

        button_row = QHBoxLayout()
        button_row.addWidget(self.save_button)
        button_row.addWidget(self.cancel_edit_button)
        button_row.addStretch()
        entry_layout.addLayout(button_row)

        self.table = QTableWidget(0, 3)
        self.table.setHorizontalHeaderLabels(
            ["Donor Name", "Memo", "Amount"]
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

        total_label = QLabel("Cash Donation Total:")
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

        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(100, 55, 100, 55)
        content_layout.setSpacing(16)
        content_layout.addWidget(title)
        content_layout.addWidget(self.date_label)
        content_layout.addWidget(entry_card)
        content_layout.addWidget(self.table, 1)
        content_layout.addLayout(table_button_row)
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
        self.entries = list(entries if entries is not None else self.app_window.get_current_draft_entries())
        self.editing_index = None
        self.save_button.setText("Add Donation")
        self.cancel_edit_button.hide()
        self.amount_input.clear()
        self.memo_input.clear()
        self.membership_checkbox.setChecked(False)
        self.membership_amount_input.clear()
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

    def membership_checkbox_toggled(self, checked):
        self.membership_amount_row.setVisible(checked)
        if checked and not self.membership_amount_input.text():
            try:
                fee_cents = self.app_window.get_membership_fee_cents()
            except ValueError as error:
                QMessageBox.critical(
                    self,
                    "Membership Fee Settings Error",
                    f"Could not load the saved membership fee:\n{error}",
                )
                self.membership_checkbox.setChecked(False)
                return
            self.membership_amount_input.setText(
                f"{fee_cents // 100}.{fee_cents % 100:02d}"
            )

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

        membership_cents = 0
        if self.membership_checkbox.isChecked():
            try:
                membership_cents = self.parse_amount(
                    self.membership_amount_input.text()
                )
            except ValueError as error:
                QMessageBox.warning(
                    self,
                    "Invalid Membership Amount",
                    str(error),
                )
                self.membership_amount_input.setFocus()
                return
            if membership_cents > cents:
                QMessageBox.warning(
                    self,
                    "Membership Amount Exceeds Payment",
                    "Membership Amount cannot exceed the full payment Amount.",
                )
                self.membership_amount_input.setFocus()
                return

        entry = {
            "amount_cents": cents,
            "donor_name": donor_name,
            "memo": self.memo_input.text(),
            "membership_cents": membership_cents,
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

        if row >= len(self.entries):
            QMessageBox.information(
                self,
                "Donated Purchase",
                "This row is linked to an expense. Edit it on the Expenses page.",
            )
            self.app_window.show_page("expenses")
            return

        self.editing_index = row
        entry = self.entries[row]
        cents = entry["amount_cents"]
        self.donor_input.setText(entry.get("donor_name", ""))
        self.amount_input.setText(f"{cents // 100}.{cents % 100:02d}")
        membership_cents = entry.get("membership_cents", 0)
        self.membership_amount_input.setText(
            f"{membership_cents // 100}.{membership_cents % 100:02d}"
            if membership_cents
            else ""
        )
        self.membership_checkbox.setChecked(bool(membership_cents))
        self.memo_input.setText(entry.get("memo", ""))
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
        self.memo_input.clear()
        self.membership_checkbox.setChecked(False)
        self.membership_amount_input.clear()

    def remove_selected_entry(self):
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.warning(self, "No Donation Selected", "Select a donation to remove.")
            return

        if row >= len(self.entries):
            QMessageBox.information(
                self,
                "Donated Purchase",
                "This row is linked to an expense. Edit or remove it on the "
                "Expenses page.",
            )
            self.app_window.show_page("expenses")
            return

        del self.entries[row]
        self.app_window.set_current_draft_entries(self.entries)
        self.app_window.mark_current_draft_dirty()
        self.cancel_edit()
        self.refresh_table()

    def refresh_table(self):
        display_entries = self.app_window.get_donation_display_entries()
        self.table.setRowCount(len(display_entries))
        for row, entry in enumerate(display_entries):
            cents = entry["amount_cents"]
            donor_name = entry.get("donor_name") or entry.get("description", "")
            donor_item = QTableWidgetItem(donor_name)
            membership_cents = entry.get("membership_cents", 0)
            detail = ""
            if entry.get("donated_purchase"):
                detail = "Donated Purchase"
            elif membership_cents:
                detail = (
                    f"Membership: {self.format_cents(membership_cents)} | "
                    f"Donation: {self.format_cents(cents - membership_cents)}"
                )
            if detail:
                donor_item.setData(Qt.ItemDataRole.UserRole, detail)
                donor_item.setToolTip(f"{donor_name}\n{detail}")

            memo = entry.get("memo", "")
            memo_item = QTableWidgetItem(memo)
            memo_item.setToolTip(memo)
            amount_item = QTableWidgetItem(self.format_cents(cents))
            amount_alignment = Qt.AlignmentFlag.AlignRight
            amount_alignment |= (
                Qt.AlignmentFlag.AlignTop
                if detail
                else Qt.AlignmentFlag.AlignVCenter
            )
            amount_item.setTextAlignment(amount_alignment)
            self.table.setItem(row, 0, donor_item)
            self.table.setItem(row, 1, memo_item)
            self.table.setItem(row, 2, amount_item)
            self.table.setRowHeight(row, 44 if detail else 36)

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