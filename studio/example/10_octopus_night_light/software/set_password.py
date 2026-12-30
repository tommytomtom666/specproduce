"""Sets the password of the page. Only its hash is stored."""
import getpass
import os
import sys

from main import FOLDER
from web import hash_password


def main():
    password = getpass.getpass("New password, at least 10 characters: ")
    if len(password) < 10 or password != getpass.getpass("Once more: "):
        sys.exit("Too short or not the same, nothing changed.")
    with open(os.open(FOLDER / "password", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as f:
        f.write(hash_password(password))
    print("Saved. Now run: sudo systemctl restart octopus")


if __name__ == "__main__":
    main()
