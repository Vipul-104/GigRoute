"""Local administrator recovery for the owner of the GigRoute database."""
import sys
from contextlib import closing
from getpass import getpass

from .auth import password_hash
from .database import DB, connect


def reset(db, email, password):
    encoded = password_hash(password)
    with db:
        changed = db.execute(
            """UPDATE users SET password_hash=?, failed_attempts=0, locked_until=0
               WHERE role='admin' AND email=? AND active=1""",
            (encoded, email.strip().lower()),
        )
        if changed.rowcount != 1:
            raise ValueError("No matching active administrator. Nothing changed.")


if __name__ == "__main__":
    if not DB.is_file() or not sys.stdin.isatty():
        raise SystemExit("Run from an interactive terminal with an existing GigRoute database.")
    with closing(connect()) as db:
        email = input("GigRoute administrator email: ")
        password = getpass("New GigRoute password (15 to 128 characters): ")
        if password != getpass("Repeat new password: "):
            raise SystemExit("Passwords differ. Nothing changed.")
        try:
            reset(db, email, password)
        except ValueError as error:
            raise SystemExit(str(error))
    print("Administrator password updated. Sign in again at http://127.0.0.1:8501")
