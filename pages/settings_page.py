from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import parse_amount
from styles import CARD, PRIMARY_BUTTON, SECONDARY_BUTTON, TEXT_INPUT


class SettingsPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window

        title = QLabel("Settings")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        membership_card = QFrame()
        membership_card.setStyleSheet(CARD)
        membership_layout = QVBoxLayout(membership_card)
        membership_layout.setContentsMargins(20, 18, 20, 18)
        membership_layout.setSpacing(10)

        membership_label = QLabel("Membership Fee")
        membership_label.setStyleSheet("font-size: 14px; font-weight: 600;")
        amount_row = QHBoxLayout()
        amount_row.addWidget(QLabel("$"))
        self.membership_fee_input = QLineEdit()
        self.membership_fee_input.setObjectName("membership_fee_input")
        self.membership_fee_input.setPlaceholderText("200.00")
        self.membership_fee_input.setStyleSheet(TEXT_INPUT)
        amount_row.addWidget(self.membership_fee_input)
        amount_row.addStretch()

        membership_layout.addWidget(membership_label)
        membership_layout.addLayout(amount_row)

        save_button = QPushButton("Save Settings")
        save_button.setStyleSheet(PRIMARY_BUTTON)
        save_button.clicked.connect(self.save)

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(lambda: self.app_window.show_page("home"))

        button_row = QHBoxLayout()
        button_row.addWidget(back_button)
        button_row.addStretch()
        button_row.addWidget(save_button)

        layout = QVBoxLayout()
        layout.setContentsMargins(100, 65, 100, 65)
        layout.setSpacing(16)
        layout.addWidget(title)
        layout.addWidget(membership_card)
        layout.addStretch()
        layout.addLayout(button_row)
        self.setLayout(layout)

        self.refresh()

    def refresh(self):
        try:
            fee_cents = self.app_window.get_membership_fee_cents()
        except ValueError as error:
            QMessageBox.critical(
                self,
                "Membership Fee Settings Error",
                f"Could not load the saved membership fee:\n{error}",
            )
            return
        self.membership_fee_input.setText(
            f"{fee_cents // 100}.{fee_cents % 100:02d}"
        )

    def save(self):
        try:
            fee_cents = parse_amount(self.membership_fee_input.text())
            self.app_window.save_membership_fee_cents(fee_cents)
        except (OSError, ValueError) as error:
            QMessageBox.warning(
                self,
                "Invalid Membership Fee",
                f"Could not save the membership fee:\n{error}",
            )
            self.membership_fee_input.setFocus()
            return

        QMessageBox.information(
            self,
            "Settings Saved",
            "The membership fee will be used as the default for future entries.",
        )
