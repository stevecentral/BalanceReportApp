from PySide6.QtCore import QDate, QSettings
from PySide6.QtWidgets import (
    QMessageBox,
    QMainWindow,
    QStackedWidget,
)

from database.draft_repository import DraftRepository
from pages.donations_page import DonationsPage
from pages.donor_records_page import DonorRecordsPage
from pages.expenses_page import ExpensesPage
from pages.home_page import HomePage
from pages.cash_count_page import CashCountPage
from pages.report_setup_page import ReportSetupPage
from pages.report_summary_page import ReportSummaryPage
from pages.saved_reports_page import SavedReportsPage
from pages.settings_page import SettingsPage
from services.cash_count import empty_cash_counts, normalize_cash_counts


class MainWindow(QMainWindow):
    def __init__(self, database_path=None):
        super().__init__()

        self.selected_report_date = QDate.currentDate()
        self.report_drafts = {}
        self.current_draft_key = None
        self.draft_repository = DraftRepository(database_path)
        self.user_settings = QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "BalanceReportApp",
            "BalanceReportApp",
        )

        self.setWindowTitle("BalanceReportApp")
        self.resize(1000, 700)
        self.setMinimumSize(850, 600)

        self.page_stack = QStackedWidget()
        self.setCentralWidget(self.page_stack)

        self.pages = {
            "home": HomePage(self),
            "report_setup": ReportSetupPage(self),
            "donations": DonationsPage(self),
            "donor_records": DonorRecordsPage(self),
            "expenses": ExpensesPage(self),
            "cash_count": CashCountPage(self),
            "report_summary": ReportSummaryPage(self),
            "saved_reports": SavedReportsPage(self),
            "settings": SettingsPage(self),
        }

        for page in self.pages.values():
            self.page_stack.addWidget(page)

        self.show_page("home")

    def show_page(self, page_name):
        if page_name == "saved_reports":
            self.pages["saved_reports"].refresh()
        elif page_name == "donations":
            self.pages["donations"].refresh_donor_suggestions()
        elif page_name == "donor_records":
            self.pages["donor_records"].refresh()
        elif page_name == "expenses":
            self.pages["expenses"].refresh_table()
            self.pages["expenses"].refresh_donor_suggestions()
        elif page_name == "cash_count":
            self.pages["cash_count"].refresh_counts()
        elif page_name == "report_summary":
            self.pages["report_summary"].update_date(
                self.selected_report_date
            )
        elif page_name == "settings":
            self.pages["settings"].refresh()
        self.page_stack.setCurrentWidget(self.pages[page_name])

    def start_report(self, report_date):
        self._activate_report(report_date)
        self.show_page("donations")

    def open_saved_report(self, date_key):
        report_date = QDate.fromString(date_key, "yyyy-MM-dd")
        if not report_date.isValid():
            QMessageBox.warning(
                self,
                "Invalid Report Date",
                f"The saved report date is invalid: {date_key}",
            )
            return

        self._activate_report(report_date)
        self.show_page("report_summary")

    def _activate_report(self, report_date):
        self.selected_report_date = report_date
        draft_key = report_date.toString("yyyy-MM-dd")
        self.current_draft_key = draft_key

        if draft_key not in self.report_drafts:
            try:
                draft = self.draft_repository.load_draft(draft_key)
            except Exception:
                draft = {
                    "donations": [],
                    "expenses": [],
                    "opening_balance_cents": None,
                    "cash_counts": empty_cash_counts(),
                    "cash_kept_on_hand_cents": 0,
                }
                load_error = True
            else:
                load_error = False
            self.report_drafts[draft_key] = {
                "donations": draft["donations"],
                "expenses": draft["expenses"],
                "opening_balance_cents": draft.get("opening_balance_cents"),
                "cash_counts": normalize_cash_counts(
                    draft.get("cash_counts", empty_cash_counts())
                ),
                "cash_kept_on_hand_cents": draft.get(
                    "cash_kept_on_hand_cents",
                    0,
                ),
                "dirty": False,
            }
            if load_error:
                QMessageBox.warning(
                    self,
                    "Draft Load Error",
                    "The saved draft could not be loaded. Current entries will remain available for this session.",
                )

        donations = self.report_drafts[draft_key]["donations"]
        expenses = self.report_drafts[draft_key]["expenses"]
        self.pages["donations"].update_date(report_date, donations)
        self.pages["expenses"].update_date(report_date, expenses)
        self.pages["cash_count"].update_date(
            report_date,
            self.report_drafts[draft_key]["cash_counts"],
        )

    def get_current_draft_entries(self):
        if self.current_draft_key is None:
            return []
        return list(self.report_drafts[self.current_draft_key]["donations"])

    def set_current_draft_entries(self, entries):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["donations"] = list(entries)

    def get_current_expense_entries(self):
        if self.current_draft_key is None:
            return []
        return list(self.report_drafts[self.current_draft_key]["expenses"])

    def set_current_expense_entries(self, entries):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["expenses"] = list(entries)
            self.pages["donations"].refresh_table()

    def get_donation_display_entries(self):
        donations = self.get_current_draft_entries()
        donated_purchases = [
            {
                "amount_cents": entry["amount_cents"],
                "donor_id": entry.get("donor_id"),
                "donor_name": entry.get("donor_name", ""),
                "description": "Donated Purchase",
                "memo": "",
                "membership_cents": 0,
                "donated_purchase": True,
            }
            for entry in self.get_current_expense_entries()
            if entry.get("donated")
        ]
        return donations + donated_purchases

    def get_membership_fee_cents(self):
        fee_cents = self.user_settings.value(
            "membership_fee_cents",
            20000,
            type=int,
        )
        if fee_cents <= 0:
            raise ValueError("The saved membership fee must be greater than zero.")
        return fee_cents

    def save_membership_fee_cents(self, fee_cents):
        if type(fee_cents) is not int or fee_cents <= 0:
            raise ValueError("The membership fee must be a positive amount.")
        self.user_settings.setValue("membership_fee_cents", fee_cents)
        self.user_settings.sync()
        if self.user_settings.status() != QSettings.Status.NoError:
            raise OSError("Could not save the membership fee in user settings.")

    def get_current_cash_counts(self):
        if self.current_draft_key is None:
            return empty_cash_counts()
        return normalize_cash_counts(
            self.report_drafts[self.current_draft_key]["cash_counts"]
        )

    def set_current_cash_counts(self, cash_counts):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["cash_counts"] = (
                normalize_cash_counts(cash_counts)
            )

    def get_current_cash_kept_on_hand_cents(self):
        if self.current_draft_key is None:
            return 0
        return self.report_drafts[self.current_draft_key].get(
            "cash_kept_on_hand_cents",
            0,
        )

    def set_current_cash_kept_on_hand_cents(self, amount_cents):
        if type(amount_cents) is not int or amount_cents < 0:
            raise ValueError(
                "Cash kept on hand must be a nonnegative amount in cents."
            )
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key][
                "cash_kept_on_hand_cents"
            ] = amount_cents

    def get_opening_balance_cents(self):
        if self.current_draft_key is None:
            return None
        return self.report_drafts[self.current_draft_key]["opening_balance_cents"]

    def set_opening_balance_cents(self, cents):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["opening_balance_cents"] = cents

    def mark_current_draft_dirty(self):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["dirty"] = True
            self.pages["donations"].update_save_status(True)
            self.pages["expenses"].update_save_status(True)
            self.pages["cash_count"].update_save_status(True)
            self.pages["report_summary"].update_save_status(True)

    def mark_current_draft_saved(self):
        if self.current_draft_key is not None:
            self.report_drafts[self.current_draft_key]["dirty"] = False
            self.pages["donations"].update_save_status(False)
            self.pages["expenses"].update_save_status(False)
            self.pages["cash_count"].update_save_status(False)
            self.pages["report_summary"].update_save_status(False)

    def save_current_draft(self):
        if self.current_draft_key is None:
            return False

        donations = self.get_current_draft_entries()
        expenses = self.get_current_expense_entries()
        opening_balance_cents = self.get_opening_balance_cents()
        cash_counts = self.get_current_cash_counts()
        cash_kept_on_hand_cents = (
            self.get_current_cash_kept_on_hand_cents()
        )
        try:
            self.draft_repository.save_draft(
                self.current_draft_key,
                donations,
                expenses,
                opening_balance_cents,
                cash_counts,
                cash_kept_on_hand_cents,
            )
        except Exception as error:
            QMessageBox.critical(
                self,
                "Save Draft Failed",
                f"Could not save the draft:\n{error}\n\nYour current edits remain available for retry.",
            )
            return False

        self.mark_current_draft_saved()
        self.pages["donations"].refresh_donor_suggestions()
        return True

    def closeEvent(self, event):
        dirty_dates = [
            key
            for key, draft in self.report_drafts.items()
            if draft["dirty"]
        ]
        if dirty_dates:
            response = QMessageBox.question(
                self,
                "Unsaved Draft Changes",
                "One or more report drafts have unsaved changes. Close anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                QMessageBox.StandardButton.No,
            )
            if response != QMessageBox.StandardButton.Yes:
                event.ignore()
                return

        event.accept()