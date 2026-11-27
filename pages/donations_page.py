from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from styles import SECONDARY_BUTTON


class DonationsPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Donations")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #6b7280;")

        placeholder = QLabel(
            "The donation-entry table and donor autocomplete will go here next."
        )
        placeholder.setAlignment(Qt.AlignmentFlag.AlignCenter)
        placeholder.setStyleSheet(
            """
            background-color: white;
            border: 2px dashed #d1d5db;
            border-radius: 12px;
            color: #6b7280;
            font-size: 16px;
            padding: 80px;
            """
        )

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("report_setup")
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 70, 100, 70)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addSpacing(15)
        layout.addWidget(placeholder)
        layout.addStretch()
        layout.addWidget(
            back_button,
            alignment=Qt.AlignmentFlag.AlignLeft,
        )

        self.setLayout(layout)

    def update_date(self, report_date):
        formatted_date = report_date.toString("MMMM d, yyyy")
        self.date_label.setText(f"Report date: {formatted_date}")