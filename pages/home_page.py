from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from styles import PRIMARY_BUTTON


class HomePage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Balance Report")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet(
            "font-size: 34px; font-weight: bold; color: #111827;"
        )

        subtitle = QLabel("Create and manage financial reports")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 16px; color: #6b7280;")

        new_report_button = QPushButton("Create New Report")
        previous_reports_button = QPushButton("Previous Reports")
        donor_records_button = QPushButton("Donor Records")

        buttons = (
            new_report_button,
            previous_reports_button,
            donor_records_button,
        )

        for button in buttons:
            button.setMinimumHeight(52)
            button.setStyleSheet(PRIMARY_BUTTON)

        new_report_button.clicked.connect(
            lambda: self.app_window.show_page("report_setup")
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(250, 120, 250, 120)
        layout.setSpacing(18)
        layout.addWidget(title)
        layout.addWidget(subtitle)
        layout.addSpacing(30)

        for button in buttons:
            layout.addWidget(button)

        layout.addStretch()
        self.setLayout(layout)