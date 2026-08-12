"""Minimal Discord webhook client - sends text alerts and file
attachments. Failures never raise; they just get logged, so a webhook
outage or network hiccup never blocks the local self-destruct.
"""
from __future__ import annotations

import time
from pathlib import Path

import requests

# Conservative default for non-boosted Discord servers. Larger files get
# a text-only fallback alert instead of a failed upload.
MAX_UPLOAD_BYTES = 8 * 1024 * 1024


def _log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] [discord] {msg}", flush=True)


def send_message(webhook_url: str, content: str) -> bool:
    if not webhook_url:
        _log("No webhook configured, skipping alert.")
        return False
    try:
        resp = requests.post(webhook_url, json={"content": content}, timeout=10)
        ok = resp.status_code in (200, 204)
        if not ok:
            _log(f"Message send failed: HTTP {resp.status_code} {resp.text[:200]}")
        return ok
    except Exception as exc:
        _log(f"Message send error: {exc}")
        return False


def send_file(webhook_url: str, file_path: str | Path, content: str = "") -> bool:
    if not webhook_url:
        _log("No webhook configured, skipping upload.")
        return False

    file_path = Path(file_path)
    if not file_path.is_file():
        _log(f"File not found: {file_path}")
        return False

    size = file_path.stat().st_size
    if size > MAX_UPLOAD_BYTES:
        _log(
            f"File too large for a single webhook upload "
            f"({size / 1_048_576:.1f} MB > {MAX_UPLOAD_BYTES / 1_048_576:.0f} MB); "
            "sending a text alert instead."
        )
        return send_message(
            webhook_url,
            f"{content}\n\n:warning: Vault archive was too large to upload "
            f"({size / 1_048_576:.1f} MB) - it was still deleted locally.",
        )

    try:
        with open(file_path, "rb") as f:
            resp = requests.post(
                webhook_url,
                data={"content": content} if content else None,
                files={"file": (file_path.name, f)},
                timeout=30,
            )
        ok = resp.status_code in (200, 204)
        if not ok:
            _log(f"File upload failed: HTTP {resp.status_code} {resp.text[:200]}")
        return ok
    except Exception as exc:
        _log(f"File upload error: {exc}")
        return False
