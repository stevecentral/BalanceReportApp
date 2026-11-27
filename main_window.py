from PySide6.QtCore import QDate
from PySide6.QtWidgets import QMainWindow, QStackedWidget

from pages.donations_page import DonationsPage
from pages.home_page import HomePage
from pages.report_setup_page import ReportSetupPage


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()

        self.selected_report_date = QDate.currentDate()

        self.setWindowTitle("BalanceReportApp")
        self.resize(1000, 700)
        self.setMinimumSize(850, 600)

        self.page_stack = QStackedWidget()
        self.setCentralWidget(self.page_stack)

        self.pages = {
            "home": HomePage(self),
            "report_setup": ReportSetupPage(self),
            "donations": DonationsPage(self),
        }

        for page in self.pages.values():
            self.page_stack.addWidget(page)

        self.show_page("home")

    def show_page(self, page_name):
        self.page_stack.setCurrentWidget(self.pages[page_name])

    def start_report(self, report_date):
        self.selected_report_date = report_date
        self.pages["donations"].update_date(report_date)
        self.show_page("donations")