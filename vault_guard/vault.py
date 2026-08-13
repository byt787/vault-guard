"""Password-protected vault: AES-256 encrypts a folder into a single
archive file (<folder>.vault) and removes the plaintext folder.

The archive is only ever decrypted in memory when the correct password
is supplied. A wrong password never gets the chance to see the
contents - pyzipper verifies an authentication tag before extracting
anything, so a wrong guess fails cleanly without leaking data.
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

import pyzipper

VAULT_SUFFIX = ".vault"


def _iter_files(folder: Path):
    for root, _dirs, files in os.walk(folder):
        for name in files:
            full = Path(root) / name
            yield full, full.relative_to(folder)


def archive_path_for(folder: str | Path) -> Path:
    """Returns the .vault archive path that corresponds to a plaintext folder path."""
    folder = Path(folder)
    return folder.parent / (folder.name + VAULT_SUFFIX)


def resolve_archive_and_folder(path: str | Path) -> tuple[Path, Path]:
    """Accepts either a plaintext folder path or a .vault archive path and
    returns (archive_path, folder_path) either way.

    This lets callers - like a double-click file association - hand over
    whichever path the user actually has (the .vault file) without
    needing to know the original folder name separately.
    """
    path = Path(path).expanduser().resolve()
    if path.suffix == VAULT_SUFFIX:
        archive_path = path
        folder_path = path.with_suffix("")
    else:
        folder_path = path
        archive_path = archive_path_for(folder_path)
    return archive_path, folder_path


def lock_folder(folder: str | Path, password: str) -> Path:
    """Encrypts `folder` into `<folder>.vault` (AES-256) and removes the
    plaintext folder afterwards. Returns the path to the created archive."""
    folder = Path(folder)
    if not folder.is_dir():
        raise NotADirectoryError(f"{folder} is not a directory")

    archive_path = archive_path_for(folder)
    if archive_path.exists():
        raise FileExistsError(f"{archive_path} already exists")

    with pyzipper.AESZipFile(
        archive_path, "w",
        compression=pyzipper.ZIP_LZMA,
        encryption=pyzipper.WZ_AES,
    ) as zf:
        zf.setpassword(password.encode("utf-8"))
        for full_path, rel_path in _iter_files(folder):
            zf.write(full_path, str(rel_path))

    shutil.rmtree(folder)
    return archive_path


def try_unlock(archive_path: str | Path, password: str, extract_to: str | Path) -> bool:
    """Attempts to decrypt `archive_path` with `password` into `extract_to`.

    Returns True on success (the folder is restored), False on a wrong
    password. Any other unexpected error (corrupt archive, missing file,
    ...) is raised to the caller instead of being swallowed.
    """
    archive_path = Path(archive_path)
    extract_to = Path(extract_to)

    with pyzipper.AESZipFile(archive_path) as zf:
        zf.setpassword(password.encode("utf-8"))
        names = zf.namelist()

        if names:
            try:
                # Reading one member forces pyzipper to verify the AES
                # authentication tag, which reliably detects a wrong
                # password even for tiny or empty files.
                zf.read(names[0])
            except RuntimeError:
                return False

        extract_to.mkdir(parents=True, exist_ok=True)
        zf.extractall(path=extract_to)

    # The archive is now redundant - the plaintext folder is what's
    # authoritative going forward. Removing it here means re-locking the
    # same folder later won't collide with a leftover .vault file.
    archive_path.unlink()
    return True


def destroy(archive_path: str | Path) -> None:
    """Permanently deletes the encrypted archive."""
    archive_path = Path(archive_path)
    if archive_path.exists():
        archive_path.unlink()
