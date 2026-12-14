"""Reset an Owlnyx password locally when email recovery is unavailable."""

from __future__ import annotations

import argparse
import getpass
import re
import sys

from backend.auth import AuthStore, validate_desktop_password
from backend.database import Database

_EMAIL_PATTERN = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Reset an account password directly in the local Owlnyx database."
    )
    parser.add_argument("email", help="email address of the account to reset")
    args = parser.parse_args(argv)
    email = args.email.strip().casefold()
    if not _EMAIL_PATTERN.fullmatch(email):
        parser.error("enter a valid email address")

    password = getpass.getpass("New password (minimum 8 characters, uppercase and special symbol): ")
    confirmation = getpass.getpass("Confirm new password: ")
    if password != confirmation:
        print("Passwords do not match.", file=sys.stderr)
        return 1
    try:
        validate_desktop_password(password)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    auth = AuthStore(Database())
    if not auth.reset_password_locally(email, password):
        print("No account with that email exists in the configured local database.", file=sys.stderr)
        return 1
    print("Password reset. All sessions for this account have been signed out.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
