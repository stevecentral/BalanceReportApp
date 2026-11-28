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

        self.table = QTableWidget(0, 2)
        self.table.setHorizontalHeaderLabels(
            ["Donor Name", f"Total for {self.year_input.value()}"]
        )
        self.table.horizontalHeader().setSectionResizeMode(
            0, QHeaderView.ResizeMode.Stretch
        )
        self.table.horizontalHeader().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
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
            ["Donor Name", f"Total for {year}"]
        )
        self.table.setRowCount(len(donors))
        for row, donor in enumerate(donors):
            name_item = QTableWidgetItem(donor["display_name"])
            total_item = QTableWidgetItem(format_cents(donor["total_cents"]))
            total_item.setTextAlignment(
                Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
            )
            self.table.setItem(row, 0, name_item)
            self.table.setItem(row, 1, total_item)
