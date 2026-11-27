import sys

from PySide6.QtWidgets import QApplication

from main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    app.setApplicationName("BalanceReportApp")
    app.setStyleSheet(
        "QMainWindow, QWidget { background-color: #f8fafc; }"
    )

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()