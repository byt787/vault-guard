"""vault-guard: password-protects a folder, and self-destructs it (after
uploading a backup to Discord) if the wrong password is entered too
many times.

Usage:
    python -m vault_guard.main lock <folder>
    python -m vault_guard.main open <folder>
"""
from __future__ import annotations

import argparse
import getpass
import sys

from vault_guard import vault


def cmd_lock(args: argparse.Namespace) -> None:
    print(f"Locking '{args.folder}' ...")
    password = getpass.getpass("Set a password: ")
    confirm = getpass.getpass("Confirm password: ")
    if password != confirm:
        print("Passwords don't match. Aborted.")
        sys.exit(1)
    if not password:
        print("Password cannot be empty. Aborted.")
        sys.exit(1)

    try:
        archive_path = vault.lock_folder(args.folder, password)
    except Exception as exc:
        print(f"Failed to lock folder: {exc}")
        sys.exit(1)

    print(f"Done. Encrypted archive created at: {archive_path}")
    print("The original plaintext folder has been removed.")


def cmd_open(args: argparse.Namespace) -> None:
    from vault_guard import gui

    gui.run(args.folder)


def main() -> None:
    parser = argparse.ArgumentParser(description="Password-protect a folder with a self-destruct on wrong password.")
    subparsers = parser.add_subparsers(dest="command", required=True)

    lock_parser = subparsers.add_parser("lock", help="Encrypt a folder into a vault")
    lock_parser.add_argument("folder", help="Path to the folder to lock")
    lock_parser.set_defaults(func=cmd_lock)

    open_parser = subparsers.add_parser("open", help="Prompt for a password and unlock a vault")
    open_parser.add_argument("folder", help="Path to the folder the vault was created from")
    open_parser.set_defaults(func=cmd_open)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
