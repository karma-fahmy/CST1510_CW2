"""
setup.py - build the database from the CSV files (needed online, where app.db is not uploaded).
"""

from app_model.datasets import ALL
from app_model.records import load_csv


def load_missing_tables(conn, datasets=ALL):
    """Load each CSV whose table does not exist yet. Existing tables (and edits) are left alone."""
    loaded = []
    for dataset in datasets:
        found = conn.execute("SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?",
                             (dataset.table,)).fetchone()
        if not found and dataset.path.exists():
            load_csv(conn, dataset.path, dataset.table)
            loaded.append(dataset.label)
    return loaded
