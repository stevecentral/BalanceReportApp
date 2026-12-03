from PySide6.QtCore import Qt
from PySide6.QtWidgets import QLabel, QPushButton, QVBoxLayout, QWidget

from styles import PRIMARY_BUTTON


class HomePage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Balance Report")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        title.setStyleSheet("font-size: 34px; font-weight: bold; color: #f2f2f2;")

        subtitle = QLabel("Create and manage financial reports")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)
        subtitle.setStyleSheet("font-size: 16px; color: #bdbdbd;")

        new_report_button = QPushButton("Create New Report")
        saved_reports_button = QPushButton("Saved Reports")
        previous_reports_button = QPushButton("Previous Reports")
        donor_records_button = QPushButton("Donor Records")
        settings_button = QPushButton("Settings")

        buttons = (
            new_report_button,
            saved_reports_button,
            previous_reports_button,
            donor_records_button,
            settings_button,
        )

        for button in buttons:
            button.setMinimumHeight(52)
            button.setStyleSheet(PRIMARY_BUTTON)

        new_report_button.clicked.connect(
            lambda: self.app_window.show_page("report_setup")
        )
        saved_reports_button.clicked.connect(
            lambda: self.app_window.show_page("saved_reports")
        )
        donor_records_button.clicked.connect(
            lambda: self.app_window.show_page("donor_records")
        )
        settings_button.clicked.connect(
            lambda: self.app_window.show_page("settings")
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