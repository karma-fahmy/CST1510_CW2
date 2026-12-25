"""
make_admin.py - give a registered user the admin role.

Run it:  python make_admin.py USERNAME
"""

import sys

from app_model.db import connect_database
from app_model.users import get_user, update_role

if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit("Usage: python make_admin.py USERNAME")
    conn = connect_database()
    if get_user(conn, sys.argv[1]) is None:
        sys.exit("No user has that name. Register first.")
    update_role(conn, sys.argv[1], "admin")
    print(sys.argv[1], "is now an admin.")
