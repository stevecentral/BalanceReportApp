from PySide6.QtCore import QEvent, Qt
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents, parse_amount
from services.cash_count import (
    CASH_COUNT_CATEGORIES,
    empty_cash_counts,
    normalize_cash_counts,
)
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TABLE, TEXT_INPUT


class CashCountPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window
        self.cash_counts = empty_cash_counts()
        self.cash_kept_on_hand_cents = 0
        self.quantity_inputs = {}
        self.tables = {}
        self.quantity_input_order = []

        title = QLabel("Cash Count")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #bdbdbd;")
        self.status_label = QLabel("Saved")
        self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

        content = QWidget()
        content_layout = QHBoxLayout(content)
        content_layout.setContentsMargins(0, 0, 0, 0)
        content_layout.setSpacing(12)

        for category, label, denominations in CASH_COUNT_CATEGORIES:
            category_card = QFrame()
            category_card.setStyleSheet(CARD)
            category_card.setMinimumWidth(292)
            card_layout = QVBoxLayout(category_card)
            card_layout.setContentsMargins(8, 12, 8, 12)
            card_layout.setSpacing(8)

            category_label = QLabel(label)
            category_label.setStyleSheet(
                "font-size: 16px; font-weight: 600;"
            )
            category_label.setSizePolicy(
                QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Fixed
            )
            card_layout.addWidget(category_label)

            table = QTableWidget(len(denominations) + 1, 3)
            table.setObjectName(f"{category}_cash_count_table")
            table.setHorizontalHeaderLabels(
                ["Quantity", "Denomination", "Row Total"]
            )
            table.horizontalHeader().setSectionResizeMode(
                0, QHeaderView.ResizeMode.Fixed
            )
            table.horizontalHeader().setSectionResizeMode(
                1, QHeaderView.ResizeMode.Fixed
            )
            table.horizontalHeader().setSectionResizeMode(
                2, QHeaderView.ResizeMode.Stretch
            )
            table.setColumnWidth(0, 88)
            table.setColumnWidth(1, 104)
            table.setMinimumWidth(280)
            table.verticalHeader().setVisible(False)
            table.verticalHeader().setDefaultSectionSize(38)
            table.verticalHeader().setMinimumSectionSize(38)
            table.setSelectionMode(QTableWidget.SelectionMode.NoSelection)
            table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
            table.setAlternatingRowColors(True)
            table.setStyleSheet(TABLE)
            table.setHorizontalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            )
            table.setVerticalScrollBarPolicy(
                Qt.ScrollBarPolicy.ScrollBarAlwaysOff
            )
            table.setFixedHeight(
                (len(denominations) + 1) * 38
                + table.horizontalHeader().sizeHint().height()
                + 2 * table.frameWidth()
            )

            self.quantity_inputs[category] = {}
            for row, denomination in enumerate(denominations):
                quantity_input = QSpinBox()
                quantity_input.setRange(0, 2_147_483_647)
                quantity_input.setValue(0)
                quantity_input.setButtonSymbols(
                    QSpinBox.ButtonSymbols.NoButtons
                )
                quantity_input.setAlignment(Qt.AlignmentFlag.AlignCenter)
                quantity_input.setMinimumWidth(0)
                quantity_input.setFixedHeight(30)
                quantity_input.setFrame(False)
                quantity_input.lineEdit().setStyleSheet(
                    "QLineEdit {"
                    "background-color: #383838;"
                    "color: #ffffff;"
                    "border: 1px solid #686868;"
                    "border-radius: 5px;"
                    "padding: 0px 2px;"
                    "font-size: 13px;"
                    "selection-background-color: #596f8a;"
                    "selection-color: #ffffff;"
                    "}"
                    "QLineEdit:focus {"
                    "border: 2px solid #f0b36a;"
                    "}"
                )
                quantity_input.lineEdit().setAlignment(
                    Qt.AlignmentFlag.AlignCenter
                )
                quantity_input.lineEdit().setText(
                    str(quantity_input.value())
                )
                quantity_input.setObjectName(
                    f"{category}_{denomination}_quantity"
                )
                quantity_input.installEventFilter(self)
                quantity_input.lineEdit().installEventFilter(self)
                quantity_input.valueChanged.connect(
                    lambda value, key=category, denom=denomination:
                    self._set_quantity(key, denom, value)
                )
                quantity_input.lineEdit().textChanged.connect(
                    lambda text, key=category, denom=denomination:
                    self._quantity_text_changed(key, denom, text)
                )
                quantity_input.editingFinished.connect(
                    lambda spin=quantity_input:
                    self._normalize_cleared_input(spin)
                )
                table.setCellWidget(row, 0, quantity_input)

                denomination_item = QTableWidgetItem(f"${denomination}")
                denomination_item.setFlags(
                    denomination_item.flags()
                    & ~Qt.ItemFlag.ItemIsEditable
                )
                table.setItem(row, 1, denomination_item)
                row_total_item = QTableWidgetItem("$0.00")
                row_total_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter
                )
                row_total_item.setFlags(
                    row_total_item.flags() & ~Qt.ItemFlag.ItemIsEditable
                )
                table.setItem(row, 2, row_total_item)

                self.quantity_inputs[category][denomination] = quantity_input
                self.quantity_input_order.append(quantity_input)

            total_row = len(denominations)
            total_item = QTableWidgetItem("Total")
            total_item.setFlags(total_item.flags() & ~Qt.ItemFlag.ItemIsEditable)
            table.setItem(total_row, 0, total_item)
            denomination_total_item = QTableWidgetItem("")
            denomination_total_item.setFlags(
                denomination_total_item.flags()
                & ~Qt.ItemFlag.ItemIsEditable
            )
            table.setItem(total_row, 1, denomination_total_item)
            category_total_item = QTableWidgetItem("$0.00")
            category_total_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            category_total_item.setFlags(
                category_total_item.flags() & ~Qt.ItemFlag.ItemIsEditable
            )
            table.setItem(total_row, 2, category_total_item)
            card_layout.addWidget(table)
            card_layout.addStretch()
            content_layout.addWidget(category_card, 1)
            self.tables[category] = table

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        scroll_area.setWidget(content)
        self.scroll_area = scroll_area

        cash_kept_row = QHBoxLayout()
        cash_kept_label = QLabel("Cash Kept on Hand")
        cash_kept_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        cash_kept_row.addWidget(cash_kept_label)
        cash_kept_row.addWidget(QLabel("$"))
        self.cash_kept_on_hand_input = QLineEdit("0.00")
        self.cash_kept_on_hand_input.setObjectName(
            "cash_kept_on_hand_input"
        )
        self.cash_kept_on_hand_input.setPlaceholderText("0.00")
        self.cash_kept_on_hand_input.setStyleSheet(TEXT_INPUT)
        self.cash_kept_on_hand_input.setMaximumWidth(180)
        self.cash_kept_on_hand_input.editingFinished.connect(
            self._commit_cash_kept_on_hand
        )
        cash_kept_row.addWidget(self.cash_kept_on_hand_input)
        cash_kept_row.addStretch()

        back_button = QPushButton("Back to Expenses")
        self.back_button = back_button
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("expenses")
        )

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        review_button = QPushButton("Return to Preview")
        review_button.setStyleSheet(PRIMARY_BUTTON)
        review_button.clicked.connect(self.open_report_summary)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(review_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(28, 32, 28, 32)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addWidget(scroll_area, 1)
        layout.addLayout(cash_kept_row)
        layout.addLayout(navigation_row)
        self.setLayout(layout)

        for first, second in zip(
            self.quantity_input_order, self.quantity_input_order[1:]
        ):
            self.setTabOrder(first, second)
        if self.quantity_input_order:
            self.setTabOrder(
                self.quantity_input_order[-1],
                self.cash_kept_on_hand_input,
            )
        self.setTabOrder(self.cash_kept_on_hand_input, back_button)

    def update_date(self, report_date, cash_counts=None):
        self.date_label.setText(
            f"Report date: {report_date.toString('MMMM d, yyyy')}"
        )
        if cash_counts is None:
            cash_counts = self.app_window.get_current_cash_counts()
        self.cash_counts = normalize_cash_counts(cash_counts)
        self.refresh_counts(self.cash_counts)
        self.cash_kept_on_hand_cents = (
            self.app_window.get_current_cash_kept_on_hand_cents()
        )
        self.cash_kept_on_hand_input.setText(
            f"{self.cash_kept_on_hand_cents // 100}."
            f"{self.cash_kept_on_hand_cents % 100:02d}"
        )
        self.update_save_status(
            bool(
                self.app_window.report_drafts.get(
                    self.app_window.current_draft_key, {}
                ).get("dirty", False)
            )
        )

    def refresh_counts(self, cash_counts=None):
        if cash_counts is None:
            cash_counts = self.app_window.get_current_cash_counts()
        self.cash_counts = normalize_cash_counts(cash_counts)
        for category, quantities in self.quantity_inputs.items():
            for denomination, quantity_input in quantities.items():
                quantity_input.blockSignals(True)
                quantity_input.lineEdit().blockSignals(True)
                quantity_input.setValue(
                    self.cash_counts[category][denomination]
                )
                quantity_input.lineEdit().blockSignals(False)
                quantity_input.blockSignals(False)
            self._refresh_category_totals(category)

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

    def _quantity_text_changed(self, category, denomination, text):
        if not text:
            self._set_quantity(category, denomination, 0)

    def _normalize_cleared_input(self, quantity_input):
        if not quantity_input.lineEdit().text().strip():
            quantity_input.setValue(0)

    def _set_quantity(self, category, denomination, quantity):
        if self.cash_counts[category][denomination] == quantity:
            return
        self.cash_counts[category][denomination] = quantity
        self._refresh_category_totals(category)
        self.app_window.set_current_cash_counts(self.cash_counts)
        self.app_window.mark_current_draft_dirty()

    def _commit_cash_kept_on_hand(self):
        try:
            amount_cents = parse_amount(
                self.cash_kept_on_hand_input.text(),
                allow_zero=True,
            )
        except ValueError as error:
            QMessageBox.warning(
                self,
                "Invalid Cash Kept on Hand",
                f"Enter a nonnegative amount with no more than two "
                f"decimal places:\n{error}",
            )
            self.cash_kept_on_hand_input.setText(
                f"{self.cash_kept_on_hand_cents // 100}."
                f"{self.cash_kept_on_hand_cents % 100:02d}"
            )
            self.cash_kept_on_hand_input.setFocus()
            return

        if amount_cents == self.cash_kept_on_hand_cents:
            self.cash_kept_on_hand_input.setText(
                f"{amount_cents // 100}.{amount_cents % 100:02d}"
            )
            return

        self.cash_kept_on_hand_cents = amount_cents
        self.app_window.set_current_cash_kept_on_hand_cents(amount_cents)
        self.app_window.mark_current_draft_dirty()
        self.cash_kept_on_hand_input.setText(
            f"{amount_cents // 100}.{amount_cents % 100:02d}"
        )

    def _refresh_category_totals(self, category):
        table = self.tables[category]
        denominations = self.cash_counts[category]
        total_cents = 0
        for row, (denomination, quantity) in enumerate(denominations.items()):
            row_total_cents = quantity * denomination * 100
            total_cents += row_total_cents
            table.item(row, 2).setText(format_cents(row_total_cents))
        table.item(table.rowCount() - 1, 2).setText(
            format_cents(total_cents)
        )

    def open_report_summary(self):
        self.app_window.show_page("report_summary")

    def eventFilter(self, watched, event):
        if (
            event.type() == QEvent.Type.KeyPress
            and event.key() in (Qt.Key.Key_Tab, Qt.Key.Key_Backtab)
        ):
            quantity_input = next(
                (
                    candidate
                    for candidate in self.quantity_input_order
                    if watched is candidate or watched is candidate.lineEdit()
                ),
                None,
            )
            if quantity_input is not None:
                index = self.quantity_input_order.index(quantity_input)
                backwards = (
                    event.key() == Qt.Key.Key_Backtab
                    or event.modifiers() & Qt.KeyboardModifier.ShiftModifier
                )
                next_index = index - 1 if backwards else index + 1
                if 0 <= next_index < len(self.quantity_input_order):
                    target = self.quantity_input_order[next_index]
                elif not backwards:
                    target = self.cash_kept_on_hand_input
                else:
                    return super().eventFilter(watched, event)

                self._normalize_cleared_input(quantity_input)
                if isinstance(target, QSpinBox):
                    self.scroll_area.ensureWidgetVisible(target, 8, 8)
                target.setFocus(Qt.FocusReason.TabFocusReason)
                if isinstance(target, QSpinBox):
                    target.lineEdit().setFocus(Qt.FocusReason.TabFocusReason)
                event.accept()
                return True
        return super().eventFilter(watched, event)
