from PySide6.QtCore import QDate
from PySide6.QtWidgets import (
    QDateEdit,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from styles import CARD, DATE_INPUT, PRIMARY_BUTTON, SECONDARY_BUTTON


class ReportSetupPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Create New Report")
        title.setStyleSheet(
            "font-size: 30px; font-weight: bold; color: #111827;"
        )

        description = QLabel(
            "Choose the date that this report belongs to. "
            "It will be filed under the matching year and month."
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 15px; color: #6b7280;")

        date_label = QLabel("Report date")
        date_label.setStyleSheet("font-size: 15px; font-weight: 600;")

        self.date_input = QDateEdit()
        self.date_input.setDate(QDate.currentDate())
        self.date_input.setCalendarPopup(True)
        self.date_input.setDisplayFormat("MMMM d, yyyy")
        self.date_input.setMinimumHeight(45)
        self.date_input.setStyleSheet(DATE_INPUT)

        card = QFrame()
        card.setStyleSheet(CARD)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card_layout.setSpacing(14)
        card_layout.addWidget(date_label)
        card_layout.addWidget(self.date_input)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("home")
        )

        continue_button = QPushButton("Continue to Donations")
        continue_button.setStyleSheet(PRIMARY_BUTTON)
        continue_button.clicked.connect(self.continue_report)

        button_row = QHBoxLayout()
        button_row.addWidget(back_button)
        button_row.addStretch()
        button_row.addWidget(continue_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(120, 80, 120, 80)
        layout.setSpacing(18)
        layout.addWidget(title)
        layout.addWidget(description)
        layout.addSpacing(10)
        layout.addWidget(card)
        layout.addStretch()
        layout.addLayout(button_row)

        self.setLayout(layout)

    def continue_report(self):
        self.app_window.start_report(self.date_input.date())