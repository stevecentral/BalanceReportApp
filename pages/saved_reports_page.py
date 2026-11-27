from PySide6.QtCore import QDate, Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from styles import PRIMARY_BUTTON, SECONDARY_BUTTON


class SavedReportsPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Saved Reports")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.empty_state = QLabel("No saved reports yet.")
        self.empty_state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_state.setStyleSheet("font-size: 16px; color: #bdbdbd;")

        self.report_list = QListWidget()
        self.report_list.itemSelectionChanged.connect(
            self.update_open_button
        )
        self.report_list.itemDoubleClicked.connect(
            lambda _item: self.open_selected_report()
        )

        self.open_button = QPushButton("Open Report")
        self.open_button.setStyleSheet(PRIMARY_BUTTON)
        self.open_button.setEnabled(False)
        self.open_button.clicked.connect(self.open_selected_report)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("home")
        )

        button_row = QHBoxLayout()
        button_row.addWidget(back_button)
        button_row.addStretch()
        button_row.addWidget(self.open_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 65, 100, 65)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(self.empty_state)
        layout.addWidget(self.report_list)
        layout.addStretch()
        layout.addLayout(button_row)
        self.setLayout(layout)

    def refresh(self):
        self.report_list.clear()
        try:
            date_keys = self.app_window.draft_repository.list_saved_draft_dates()
        except Exception as error:
            self.empty_state.setText("Could not load saved reports.")
            self.empty_state.setVisible(True)
            self.report_list.setVisible(False)
            QMessageBox.critical(
                self,
                "Saved Reports Error",
                f"Could not load saved reports:\n{error}",
            )
            self.update_open_button()
            return

        for date_key in date_keys:
            date = QDate.fromString(date_key, "yyyy-MM-dd")
            display_date = (
                date.toString("MMMM d, yyyy") if date.isValid() else date_key
            )
            item = QListWidgetItem(display_date)
            item.setData(Qt.ItemDataRole.UserRole, date_key)
            self.report_list.addItem(item)

        has_reports = bool(date_keys)
        self.empty_state.setVisible(not has_reports)
        self.report_list.setVisible(has_reports)
        self.update_open_button()

    def update_open_button(self):
        self.open_button.setEnabled(self.report_list.currentItem() is not None)

    def open_selected_report(self):
        item = self.report_list.currentItem()
        if item is None:
            return
        date_key = item.data(Qt.ItemDataRole.UserRole)
        self.app_window.open_saved_report(date_key)
