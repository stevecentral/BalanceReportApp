import sys

from PySide6.QtWidgets import QApplication

from main_window import MainWindow


def main():
    app = QApplication(sys.argv)

    app.setApplicationName("BalanceReportApp")
    app.setStyleSheet("""
        QWidget {
            background-color: #242424;
            color: #f2f2f2;
        }

        QLabel {
            background-color: transparent;
        }
    """)

    window = MainWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()