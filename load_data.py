"""
load_data.py - put the CSV files and the old users into the database.

Run it:  python load_data.py        (this replaces edits made on the Manage pages)
"""

from app_model.datasets import ALL, DATA_DIR
from app_model.db import connect_database
from app_model.records import load_csv
from app_model.schema import create_user_table
from app_model.users import migrate_users_file

if __name__ == "__main__":
    conn = connect_database()
    create_user_table(conn)
    print("Users added:", migrate_users_file(conn, DATA_DIR / "users.txt"))
    for dataset in ALL:
        if dataset.path.exists():
            print(f"{dataset.label}: loaded {load_csv(conn, dataset.path, dataset.table)} rows")
        else:
            print(f"{dataset.label}: {dataset.filename} not found, skipped")
    conn.close()
