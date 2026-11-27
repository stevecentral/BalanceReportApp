import os
import sqlite3
from pathlib import Path


def default_database_path():
    app_data = os.environ.get("LOCALAPPDATA")
    if app_data:
        data_dir = Path(app_data) / "BalanceReportApp"
    else:
        data_dir = Path.home() / ".local" / "share" / "BalanceReportApp"

    data_dir.mkdir(parents=True, exist_ok=True)
    return data_dir / "balance_report.db"


class DraftRepository:
    def __init__(self, database_path=None):
        self.database_path = Path(database_path) if database_path else default_database_path()
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize_database()

    def _connect(self):
        connection = sqlite3.connect(str(self.database_path))
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_database(self):
        with self._connect() as connection:
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS report_drafts (
                    date_key TEXT PRIMARY KEY,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS donation_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_key TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (date_key) REFERENCES report_drafts(date_key)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_donation_entries_draft_position
                ON donation_entries(date_key, position);

                CREATE TABLE IF NOT EXISTS expense_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_key TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    FOREIGN KEY (date_key) REFERENCES report_drafts(date_key)
                        ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_expense_entries_draft_position
                ON expense_entries(date_key, position);
                """
            )
            columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(report_drafts)")
            }
            if "opening_balance_cents" not in columns:
                connection.execute(
                    "ALTER TABLE report_drafts "
                    "ADD COLUMN opening_balance_cents INTEGER"
                )

    def load_draft(self, date_key):
        with self._connect() as connection:
            donation_rows = connection.execute(
                """
                SELECT amount_cents, description
                FROM donation_entries
                WHERE date_key = ?
                ORDER BY position ASC
                """,
                (date_key,),
            ).fetchall()
            expense_rows = connection.execute(
                """
                SELECT amount_cents, description
                FROM expense_entries
                WHERE date_key = ?
                ORDER BY position ASC
                """,
                (date_key,),
            ).fetchall()
            opening_row = connection.execute(
                """
                SELECT opening_balance_cents
                FROM report_drafts
                WHERE date_key = ?
                """,
                (date_key,),
            ).fetchone()

        return {
            "donations": [
                {"amount_cents": amount_cents, "description": description}
                for amount_cents, description in donation_rows
            ],
            "expenses": [
                {"amount_cents": amount_cents, "description": description}
                for amount_cents, description in expense_rows
            ],
            "opening_balance_cents": (
                opening_row[0] if opening_row is not None else None
            ),
        }

    def list_saved_draft_dates(self):
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT date_key
                FROM report_drafts
                ORDER BY date_key DESC
                """
            ).fetchall()
        return [row[0] for row in rows]

    def save_draft(
        self,
        date_key,
        donations,
        expenses=None,
        opening_balance_cents=None,
    ):
        if isinstance(donations, dict) and "donations" in donations:
            expenses = donations.get("expenses", [])
            opening_balance_cents = donations.get(
                "opening_balance_cents"
            )
            donations = donations.get("donations", [])
        if expenses is None:
            expenses = []

        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            try:
                connection.execute(
                    """
                    INSERT INTO report_drafts(
                        date_key, updated_at, opening_balance_cents
                    )
                    VALUES (?, CURRENT_TIMESTAMP, ?)
                    ON CONFLICT(date_key) DO UPDATE SET
                        updated_at = CURRENT_TIMESTAMP,
                        opening_balance_cents = excluded.opening_balance_cents
                    """,
                    (date_key, opening_balance_cents),
                )
                connection.execute(
                    "DELETE FROM donation_entries WHERE date_key = ?",
                    (date_key,),
                )

                connection.executemany(
                    """
                    INSERT INTO donation_entries(
                        date_key, position, amount_cents, description
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (
                            date_key,
                            position,
                            entry["amount_cents"],
                            entry["description"],
                        )
                        for position, entry in enumerate(donations)
                    ],
                )

                connection.execute(
                    "DELETE FROM expense_entries WHERE date_key = ?",
                    (date_key,),
                )
                connection.executemany(
                    """
                    INSERT INTO expense_entries(
                        date_key, position, amount_cents, description
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (
                            date_key,
                            position,
                            entry["amount_cents"],
                            entry["description"],
                        )
                        for position, entry in enumerate(expenses)
                    ],
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
