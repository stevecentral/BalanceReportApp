from datetime import date

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents
from styles import SECONDARY_BUTTON, TABLE


class DonorRecordsPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Donor Records")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        year_label = QLabel("Calendar year")
        self.year_input = QSpinBox()
        self.year_input.setRange(1, 9999)
        self.year_input.setValue(date.today().year)
        self.year_input.valueChanged.connect(self.refresh)

        year_row = QHBoxLayout()
        year_row.addWidget(year_label)
        year_row.addWidget(self.year_input)
        year_row.addStretch()

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [
                "Donor Name",
                "Membership",
                "Donations",
                "Donated Purchases",
            ]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        for column in range(1, 4):
            self.table.horizontalHeader().setSectionResizeMode(
                column, QHeaderView.ResizeMode.ResizeToContents
            )
        self.table.setSelectionBehavior(
            QAbstractItemView.SelectionBehavior.SelectRows
        )
        self.table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        self.table.setStyleSheet(TABLE)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(lambda: self.app_window.show_page("home"))

        button_row = QHBoxLayout()
        button_row.addWidget(back_button)
        button_row.addStretch()

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 65, 100, 65)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addLayout(year_row)
        layout.addWidget(self.table)
        layout.addStretch()
        layout.addLayout(button_row)
        self.setLayout(layout)

    def refresh(self):
        year = self.year_input.value()
        try:
            donors = self.app_window.draft_repository.list_donor_totals(year)
        except Exception as error:
            QMessageBox.critical(
                self,
                "Donor Records Error",
                f"Could not load donor records:\n{error}",
            )
            return

        self.table.setHorizontalHeaderLabels(
            [
                "Donor Name",
                f"Membership for {year}",
                f"Donations for {year}",
                f"Donated Purchases for {year}",
            ]
        )
        self.table.setRowCount(len(donors))
        for row, donor in enumerate(donors):
            name_item = QTableWidgetItem(donor["display_name"])
            self.table.setItem(row, 0, name_item)
            for column, key in enumerate(
                (
                    "membership_cents",
                    "donation_cents",
                    "donated_purchase_cents",
                ),
                start=1,
            ):
                amount_item = QTableWidgetItem(
                    format_cents(donor[key])
                )
                amount_item.setTextAlignment(
                    Qt.AlignmentFlag.AlignRight
                    | Qt.AlignmentFlag.AlignVCenter
                )
                self.table.setItem(row, column, amount_item)
