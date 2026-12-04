from pathlib import Path

from PySide6.QtCore import (
    QByteArray,
    QBuffer,
    QIODevice,
    QSettings,
    QStandardPaths,
    Qt,
)
from PySide6.QtPdf import QPdfDocument
from PySide6.QtPdfWidgets import QPdfView
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from pages.donations_page import format_cents
from services.cash_count import (
    CASH_COUNT_CATEGORIES,
    cash_count_totals,
)
from services.pdf_export import export_report_pdf, generate_report_pdf
from styles import PRIMARY_BUTTON, SECONDARY_BUTTON


SUBSTANTIAL_SCALE_THRESHOLD = 0.75


class ReportSummaryPage(QWidget):
    def __init__(self, app_window):
        super().__init__()

        self.app_window = app_window
        self._preview_buffer = QBuffer(self)
        self.pdf_document = QPdfDocument(self)

        title = QLabel("Report Preview")
        title.setStyleSheet("font-size: 30px; font-weight: bold;")

        self.date_label = QLabel()
        self.date_label.setStyleSheet("font-size: 15px; color: #bdbdbd;")
        self.status_label = QLabel("Saved")
        self.status_label.setStyleSheet("font-size: 14px; color: #bdbdbd;")

        edit_row = QHBoxLayout()
        self.edit_donations_button = QPushButton("Edit Donations")
        self.edit_expenses_button = QPushButton("Edit Expenses")
        self.edit_cash_count_button = QPushButton("Edit Cash Count")
        for button, page in (
            (self.edit_donations_button, "donations"),
            (self.edit_expenses_button, "expenses"),
            (self.edit_cash_count_button, "cash_count"),
        ):
            button.setStyleSheet(SECONDARY_BUTTON)
            button.clicked.connect(self._page_navigation(page))
            edit_row.addWidget(button)
        edit_row.addStretch()

        self.scale_notice_label = QLabel()
        self.scale_notice_label.setStyleSheet(
            "font-size: 13px; font-weight: 600; color: #f0b36a;"
        )
        self.scale_notice_label.setWordWrap(True)
        self.scale_notice_label.hide()

        self.pdf_view = QPdfView()
        self.pdf_view.setObjectName("report_pdf_preview")
        self.pdf_view.setDocument(self.pdf_document)
        self.pdf_view.setPageMode(QPdfView.PageMode.SinglePage)
        self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitInView)
        self.pdf_view.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.pdf_view.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.pdf_view.setStyleSheet(
            "QPdfView { background-color: #242424; border: 1px solid #484848; }"
        )

        self.preview_error_label = QLabel()
        self.preview_error_label.setStyleSheet(
            "font-size: 15px; color: #ff7777; padding: 18px;"
        )
        self.preview_error_label.setWordWrap(True)
        self.preview_error_label.hide()

        back_button = QPushButton("Back")
        back_button.setStyleSheet(SECONDARY_BUTTON)
        back_button.clicked.connect(
            lambda: self.app_window.show_page("cash_count")
        )

        self.reports_folder_button = QPushButton("Reports Folder")
        self.reports_folder_button.setStyleSheet(SECONDARY_BUTTON)
        self.reports_folder_button.setToolTip(
            "Choose or change the default Reports folder"
        )
        self.reports_folder_button.clicked.connect(self.change_reports_folder)

        save_draft_button = QPushButton("Save Draft")
        save_draft_button.setStyleSheet(PRIMARY_BUTTON)
        save_draft_button.clicked.connect(self.app_window.save_current_draft)

        export_button = QPushButton("Save PDF")
        export_button.setStyleSheet(PRIMARY_BUTTON)
        export_button.clicked.connect(self.export_pdf)

        navigation_row = QHBoxLayout()
        navigation_row.addWidget(back_button)
        navigation_row.addStretch()
        navigation_row.addWidget(self.status_label)
        navigation_row.addWidget(self.reports_folder_button)
        navigation_row.addWidget(save_draft_button)
        navigation_row.addWidget(export_button)
        self._update_reports_folder_tooltip()

        layout = QVBoxLayout()
        layout.setContentsMargins(28, 22, 28, 22)
        layout.setSpacing(10)
        layout.addWidget(title)
        layout.addWidget(self.date_label)
        layout.addLayout(edit_row)
        layout.addWidget(self.scale_notice_label)
        layout.addWidget(self.pdf_view, 1)
        layout.addWidget(self.preview_error_label)
        layout.addLayout(navigation_row)
        self.setLayout(layout)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if hasattr(self, "pdf_view"):
            self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitInView)

    def update_save_status(self, dirty):
        if dirty:
            self.status_label.setText("Unsaved changes")
            self.status_label.setStyleSheet(
                "font-size: 14px; font-weight: 600; color: #f0b36a;"
            )
        else:
            self.status_label.setText("Saved")
            self.status_label.setStyleSheet(
                "font-size: 14px; color: #bdbdbd;"
            )

    def update_date(self, report_date):
        self.date_label.setText(
            f"Report date: {report_date.toString('MMMM d, yyyy')}"
        )
        current_key = self.app_window.current_draft_key
        dirty = bool(
            self.app_window.report_drafts.get(current_key, {}).get(
                "dirty", False
            )
        )
        self.update_save_status(dirty)
        self.refresh_preview()

    def _page_navigation(self, page_name):
        def navigate():
            self.app_window.show_page(page_name)

        return navigate

    def get_summary_data(self):
        donations = self.app_window.get_current_draft_entries()
        donation_display_entries = (
            self.app_window.get_donation_display_entries()
        )
        expenses = self.app_window.get_current_expense_entries()
        cash_counts = self.app_window.get_current_cash_counts()
        cash_kept_on_hand_cents = (
            self.app_window.get_current_cash_kept_on_hand_cents()
        )
        cash_totals = cash_count_totals(cash_counts)
        donation_total = sum(entry["amount_cents"] for entry in donations)
        expense_total = sum(
            entry["amount_cents"]
            for entry in expenses
            if not entry.get("donated")
        )
        total_income = donation_total + sum(cash_totals.values())
        net_activity = total_income - expense_total
        deposit_before_floor_cents = (
            net_activity - cash_kept_on_hand_cents
        )
        amount_to_deposit_cents = max(0, deposit_before_floor_cents)
        deposit_shortfall_cents = max(0, -deposit_before_floor_cents)

        cash_count_breakdowns = []
        for category, label, denominations in CASH_COUNT_CATEGORIES:
            category_counts = cash_counts[category]
            cash_count_breakdowns.append(
                {
                    "category": category,
                    "label": label,
                    "rows": [
                        {
                            "denomination": denomination,
                            "quantity": category_counts[denomination],
                            "total": format_cents(
                                category_counts[denomination]
                                * denomination
                                * 100
                            ),
                        }
                        for denomination in denominations
                    ],
                    "total": format_cents(cash_totals[category]),
                }
            )

        return {
            "report_date": self.app_window.selected_report_date.toString(
                "MMMM d, yyyy"
            ),
            "total_donations": format_cents(donation_total),
            "cash_count_totals": {
                category: format_cents(total_cents)
                for category, total_cents in cash_totals.items()
            },
            "cash_count_breakdowns": cash_count_breakdowns,
            "total_income": format_cents(total_income),
            "total_expenses": format_cents(expense_total),
            "net_activity": format_cents(net_activity),
            "cash_kept_on_hand": format_cents(cash_kept_on_hand_cents),
            "amount_to_deposit": format_cents(amount_to_deposit_cents),
            "deposit_shortfall": format_cents(deposit_shortfall_cents),
            "donations": [
                {
                    "amount": format_cents(entry["amount_cents"]),
                    "donor_name": (
                        entry.get("donor_name")
                        or entry.get("description", "")
                    ),
                    "memo": entry.get("memo", ""),
                    "membership_amount": format_cents(
                        entry.get("membership_cents", 0)
                    ),
                    "donation_amount": format_cents(
                        0
                        if entry.get("donated_purchase")
                        else entry["amount_cents"]
                        - entry.get("membership_cents", 0)
                    ),
                    "membership_cents": entry.get(
                        "membership_cents", 0
                    ),
                    "donation_cents": (
                        0
                        if entry.get("donated_purchase")
                        else entry["amount_cents"]
                        - entry.get("membership_cents", 0)
                    ),
                    "donated_purchase": entry.get(
                        "donated_purchase", False
                    ),
                }
                for entry in donation_display_entries
            ],
            "expenses": [
                {
                    "amount": format_cents(entry["amount_cents"]),
                    "description": entry.get("description", ""),
                    "details": entry.get("details", ""),
                    "donated": entry.get("donated", False),
                    "donor_name": entry.get("donor_name", ""),
                }
                for entry in expenses
            ],
        }

    def _update_scale_notice(self, scale):
        if scale < SUBSTANTIAL_SCALE_THRESHOLD:
            self.scale_notice_label.setText(
                "Notice: this long report was scaled down substantially to fit "
                "one page. Review the PDF for readability."
            )
            self.scale_notice_label.show()
        else:
            self.scale_notice_label.clear()
            self.scale_notice_label.hide()

    def refresh_preview(self):
        try:
            pdf_data, scale = generate_report_pdf(self.get_summary_data())
            self.pdf_document.close()
            self._preview_buffer.close()
            self._preview_buffer.setData(QByteArray(pdf_data))
            if not self._preview_buffer.open(
                QIODevice.OpenModeFlag.ReadOnly
            ):
                raise OSError("Could not open the in-memory PDF preview.")
            self.pdf_document.load(self._preview_buffer)
            if self.pdf_document.status() == QPdfDocument.Status.Error:
                raise RuntimeError(
                    f"Could not load generated PDF preview: "
                    f"{self.pdf_document.error()}"
                )
            if self.pdf_document.pageCount() != 1:
                raise RuntimeError(
                    "The generated report preview must contain exactly one page."
                )
            self.pdf_view.setZoomMode(QPdfView.ZoomMode.FitInView)
        except (OSError, RuntimeError) as error:
            self.pdf_view.hide()
            self.scale_notice_label.hide()
            self.preview_error_label.setText(
                f"Could not generate the report preview:\n{error}"
            )
            self.preview_error_label.show()
            return

        self._update_scale_notice(scale)
        self.preview_error_label.clear()
        self.preview_error_label.hide()
        self.pdf_view.show()

    def _reports_settings(self):
        return QSettings(
            QSettings.Format.IniFormat,
            QSettings.Scope.UserScope,
            "BalanceReportApp",
            "BalanceReportApp",
        )

    def _reports_base_folder(self):
        return self._reports_settings().value(
            "reports/base_folder", "", type=str
        )

    def _save_reports_base_folder(self, folder):
        settings = self._reports_settings()
        settings.setValue("reports/base_folder", folder)
        settings.sync()
        if settings.status() != QSettings.Status.NoError:
            QMessageBox.critical(
                self,
                "Reports Folder Not Saved",
                "Could not save the default Reports folder locally. "
                "Check your user settings permissions and try again.",
            )
            return False

        self._update_reports_folder_tooltip(folder)
        return True

    def _update_reports_folder_tooltip(self, folder=None):
        if folder is None:
            folder = self._reports_base_folder()
        tooltip = (
            f"Default Reports folder: {folder}"
            if folder
            else "Choose or change the default Reports folder"
        )
        self.reports_folder_button.setToolTip(tooltip)

    def _choose_reports_base_folder(self):
        current_folder = self._reports_base_folder()
        initial_folder = (
            current_folder
            if current_folder and Path(current_folder).is_dir()
            else QStandardPaths.writableLocation(
                QStandardPaths.StandardLocation.DocumentsLocation
            )
        )
        folder = QFileDialog.getExistingDirectory(
            self,
            "Choose Reports Folder",
            initial_folder,
        )
        if not folder:
            return None
        if not self._save_reports_base_folder(folder):
            return None
        return Path(folder)

    def change_reports_folder(self):
        self._choose_reports_base_folder()

    def export_pdf(self):
        base_folder = self._reports_base_folder()
        if not base_folder:
            selected_folder = self._choose_reports_base_folder()
            if selected_folder is None:
                return
            base_folder = str(selected_folder)

        date_key = self.app_window.selected_report_date.toString("yyyy-MM-dd")
        report_date = self.app_window.selected_report_date
        suggested_path = str(
            Path(base_folder)
            / report_date.toString("yyyy")
            / report_date.toString("MM")
            / f"Balance-Report-{date_key}.pdf"
        )
        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save Report as PDF",
            suggested_path,
            "PDF files (*.pdf)",
        )
        if not file_path:
            return

        if not file_path.lower().endswith(".pdf"):
            file_path += ".pdf"

        destination_path = Path(file_path)
        try:
            destination_path.parent.mkdir(parents=True, exist_ok=True)
            scale = export_report_pdf(
                destination_path,
                self.get_summary_data(),
            )
        except OSError as error:
            QMessageBox.critical(
                self,
                "PDF Export Failed",
                f"Could not write the report to:\n{destination_path}\n\n"
                f"{error}\n\nCheck that the destination is available and "
                "writable, or choose another location.",
            )
            return
        self._update_scale_notice(scale)
