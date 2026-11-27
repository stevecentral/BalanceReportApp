import argparse
import sys
from pathlib import Path

from PySide6.QtWidgets import QApplication

from main_window import MainWindow


def main():
    parser = argparse.ArgumentParser(description="BalanceReportApp")
    parser.add_argument(
        "--data-dir",
        type=Path,
        help="Override the per-user app data root (for isolated runs).",
    )
    args, qt_args = parser.parse_known_args()

    app = QApplication([sys.argv[0], *qt_args])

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

    database_path = (
        args.data_dir / "BalanceReportApp" / "balance_report.db"
        if args.data_dir
        else None
    )
    window = MainWindow(database_path=database_path)
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()