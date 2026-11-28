from PySide6.QtCore import QDate, QEvent, QPoint, Qt, QTimer
from PySide6.QtWidgets import (
    QCalendarWidget,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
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
        title.setStyleSheet("font-size: 30px; font-weight: bold; color: #f2f2f2;")

        description = QLabel(
            "Choose the date that this report belongs to. "
            "It will be filed under the matching year and month."
        )
        description.setWordWrap(True)
        description.setStyleSheet("font-size: 15px; color: #bdbdbd;")

        date_label = QLabel("Report date")
        date_label.setStyleSheet("font-size: 15px; font-weight: 600; color: #f2f2f2;")

        self.selected_date = QDate.currentDate()
        self.date_input = QLineEdit()
        self.date_input.setObjectName("report_date_input")
        self.date_input.setInputMask("00/00/0000;_")
        self.date_input.setText(self.selected_date.toString("MM/dd/yyyy"))
        self.date_input.setMinimumHeight(45)
        self.date_input.setStyleSheet(DATE_INPUT)
        self.date_input.installEventFilter(self)
        self.date_input.textChanged.connect(self._date_text_changed)

        self.calendar_popup = QFrame(
            self,
            Qt.WindowType.Popup
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowDoesNotAcceptFocus,
        )
        self.calendar_popup.setObjectName("report_date_calendar_popup")
        self.calendar_popup.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.calendar_popup.setStyleSheet(
            "QFrame#report_date_calendar_popup {"
            "background-color: #303030;"
            "border: 1px solid #585858;"
            "}"
        )
        popup_layout = QVBoxLayout(self.calendar_popup)
        popup_layout.setContentsMargins(4, 4, 4, 4)
        self.calendar = QCalendarWidget(self.calendar_popup)
        self.calendar.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.calendar.clicked.connect(self._calendar_date_selected)
        self.calendar.installEventFilter(self)
        for calendar_child in self.calendar.findChildren(QWidget):
            calendar_child.setFocusPolicy(Qt.FocusPolicy.NoFocus)
            calendar_child.installEventFilter(self)
        self.calendar_popup.installEventFilter(self)
        popup_layout.addWidget(self.calendar)

        self.date_error = QLabel("Enter a valid date in MM/DD/YYYY format.")
        self.date_error.setStyleSheet("color: #ff8a80; font-size: 13px;")
        self.date_error.setVisible(False)

        card = QFrame()
        card.setStyleSheet(CARD)

        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(30, 30, 30, 30)
        card_layout.setSpacing(14)
        card_layout.addWidget(date_label)
        card_layout.addWidget(self.date_input)
        card_layout.addWidget(self.date_error)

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

    def eventFilter(self, watched, event):
        if watched is self.date_input:
            if event.type() == QEvent.Type.MouseButtonPress:
                QTimer.singleShot(0, self.show_calendar)
            elif event.type() == QEvent.Type.Wheel:
                event.accept()
                return True
            elif (
                event.type() == QEvent.Type.KeyPress
                and event.key() == Qt.Key.Key_Escape
                and self.calendar_popup.isVisible()
            ):
                self.calendar_popup.hide()
                event.accept()
                return True
        elif (
            (
                watched is self.calendar_popup
                or self.calendar_popup.isAncestorOf(watched)
            )
            and event.type() == QEvent.Type.KeyPress
            and event.key() == Qt.Key.Key_Escape
        ):
            self.calendar_popup.hide()
            self.date_input.setFocus(Qt.FocusReason.OtherFocusReason)
            event.accept()
            return True
        return super().eventFilter(watched, event)

    def show_calendar(self):
        if self.calendar_popup.isVisible():
            return

        valid_date = self._date_value()
        if valid_date is not None:
            self.selected_date = valid_date
        self.calendar.setSelectedDate(self.selected_date)
        self.calendar_popup.adjustSize()
        popup_position = self.date_input.mapToGlobal(
            QPoint(0, self.date_input.height())
        )
        self.calendar_popup.move(popup_position)
        self.calendar_popup.show()

    def _date_value(self):
        if not self.date_input.hasAcceptableInput():
            return None
        date = QDate.fromString(self.date_input.text(), "MM/dd/yyyy")
        return date if date.isValid() else None

    def _date_text_changed(self, _text):
        date = self._date_value()
        if date is not None:
            self.selected_date = date
            self.date_error.setVisible(False)

    def _calendar_date_selected(self, date):
        self.selected_date = date
        self.date_input.setText(date.toString("MM/dd/yyyy"))
        self.calendar_popup.hide()
        self.date_input.setFocus(Qt.FocusReason.OtherFocusReason)

    def continue_report(self):
        report_date = self._date_value()
        if report_date is None:
            self.date_error.setVisible(True)
            self.date_input.setFocus(Qt.FocusReason.OtherFocusReason)
            return

        self.date_error.setVisible(False)
        self.app_window.start_report(report_date)
