import os
import re
import sqlite3
from pathlib import Path

from services.cash_count import (
    CASH_COUNT_CATEGORIES,
    empty_cash_counts,
    normalize_cash_counts,
)


def normalize_donor_name(name):
    return re.sub(r"\s+", " ", name).strip()


def donor_name_key(name):
    return normalize_donor_name(name).casefold()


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

                CREATE TABLE IF NOT EXISTS donors (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    display_name TEXT NOT NULL,
                    normalized_name TEXT NOT NULL UNIQUE
                );

                CREATE TABLE IF NOT EXISTS donation_entries (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date_key TEXT NOT NULL,
                    position INTEGER NOT NULL,
                    amount_cents INTEGER NOT NULL,
                    description TEXT NOT NULL DEFAULT '',
                    donor_id INTEGER,
                    FOREIGN KEY (date_key) REFERENCES report_drafts(date_key)
                        ON DELETE CASCADE,
                    FOREIGN KEY (donor_id) REFERENCES donors(id)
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

                CREATE TABLE IF NOT EXISTS cash_count_entries (
                    date_key TEXT NOT NULL,
                    category TEXT NOT NULL,
                    denomination_dollars INTEGER NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity >= 0),
                    PRIMARY KEY (date_key, category, denomination_dollars),
                    FOREIGN KEY (date_key) REFERENCES report_drafts(date_key)
                        ON DELETE CASCADE
                );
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
            donation_columns = {
                row[1]
                for row in connection.execute("PRAGMA table_info(donation_entries)")
            }
            if "donor_id" not in donation_columns:
                connection.execute(
                    "ALTER TABLE donation_entries "
                    "ADD COLUMN donor_id INTEGER REFERENCES donors(id)"
                )

    def load_draft(self, date_key):
        with self._connect() as connection:
            donation_rows = connection.execute(
                """
                SELECT donation_entries.amount_cents,
                       donation_entries.description,
                       donation_entries.donor_id,
                       donors.display_name
                FROM donation_entries
                LEFT JOIN donors ON donors.id = donation_entries.donor_id
                WHERE donation_entries.date_key = ?
                ORDER BY donation_entries.position ASC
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
            cash_count_rows = connection.execute(
                """
                SELECT category, denomination_dollars, quantity
                FROM cash_count_entries
                WHERE date_key = ?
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

        cash_counts = empty_cash_counts()
        for category, denomination, quantity in cash_count_rows:
            if (
                category not in cash_counts
                or denomination not in cash_counts[category]
                or quantity < 0
            ):
                raise ValueError("Saved cash counts contain invalid values.")
            cash_counts[category][denomination] = quantity

        return {
            "donations": [
                {
                    "amount_cents": amount_cents,
                    "description": description,
                    "donor_id": donor_id,
                    "donor_name": donor_name or "",
                }
                for amount_cents, description, donor_id, donor_name in donation_rows
            ],
            "expenses": [
                {"amount_cents": amount_cents, "description": description}
                for amount_cents, description in expense_rows
            ],
            "opening_balance_cents": (
                opening_row[0] if opening_row is not None else None
            ),
            "cash_counts": cash_counts,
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

    def list_donors(self):
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT id, display_name
                FROM donors
                ORDER BY display_name COLLATE NOCASE, display_name
                """
            ).fetchall()
        return [
            {"donor_id": donor_id, "display_name": display_name}
            for donor_id, display_name in rows
        ]

    def list_donor_totals(self, year):
        start_date = f"{int(year):04d}-01-01"
        end_date = f"{int(year) + 1:04d}-01-01"
        with self._connect() as connection:
            rows = connection.execute(
                """
                SELECT donors.id, donors.display_name,
                       COALESCE(SUM(donation_entries.amount_cents), 0)
                FROM donors
                LEFT JOIN donation_entries
                    ON donation_entries.donor_id = donors.id
                   AND donation_entries.date_key >= ?
                   AND donation_entries.date_key < ?
                GROUP BY donors.id, donors.display_name
                ORDER BY donors.display_name COLLATE NOCASE,
                         donors.display_name
                """,
                (start_date, end_date),
            ).fetchall()
        return [
            {
                "donor_id": donor_id,
                "display_name": display_name,
                "total_cents": total_cents,
            }
            for donor_id, display_name, total_cents in rows
        ]

    def save_draft(
        self,
        date_key,
        donations,
        expenses=None,
        opening_balance_cents=None,
        cash_counts=None,
    ):
        if isinstance(donations, dict) and "donations" in donations:
            expenses = donations.get("expenses", [])
            opening_balance_cents = donations.get(
                "opening_balance_cents"
            )
            cash_counts = donations.get("cash_counts", cash_counts)
            donations = donations.get("donations", [])
        if expenses is None:
            expenses = []
        normalized_cash_counts = normalize_cash_counts(cash_counts)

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

                for position, entry in enumerate(donations):
                    donor_name = normalize_donor_name(
                        entry.get("donor_name", "")
                    )
                    donor_id = entry.get("donor_id")
                    if donor_name:
                        normalized_name = donor_name_key(donor_name)
                        connection.execute(
                            """
                            INSERT OR IGNORE INTO donors(
                                display_name, normalized_name
                            )
                            VALUES (?, ?)
                            """,
                            (donor_name, normalized_name),
                        )
                        donor_id = connection.execute(
                            """
                            SELECT id FROM donors
                            WHERE normalized_name = ?
                            """,
                            (normalized_name,),
                        ).fetchone()[0]

                    connection.execute(
                        """
                        INSERT INTO donation_entries(
                            date_key, position, amount_cents, description,
                            donor_id
                        )
                        VALUES (?, ?, ?, ?, ?)
                        """,
                        (
                            date_key,
                            position,
                            entry["amount_cents"],
                            entry.get("description", ""),
                            donor_id,
                        ),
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
                connection.execute(
                    "DELETE FROM cash_count_entries WHERE date_key = ?",
                    (date_key,),
                )
                connection.executemany(
                    """
                    INSERT INTO cash_count_entries(
                        date_key, category, denomination_dollars, quantity
                    )
                    VALUES (?, ?, ?, ?)
                    """,
                    [
                        (date_key, category, denomination, quantity)
                        for category, _label, denominations
                        in CASH_COUNT_CATEGORIES
                        for denomination, quantity
                        in normalized_cash_counts[category].items()
                    ],
                )
                connection.commit()
            except Exception:
                connection.rollback()
                raise
