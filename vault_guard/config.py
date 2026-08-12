"""Configuration handling for vault-guard."""
from __future__ import annotations

import os
from dataclasses import dataclass

DEFAULT_CONFIG_PATHS = [
    "config.yaml",
    os.path.expanduser("~/.config/vault-guard/config.yaml"),
]


@dataclass
class Config:
    # Discord webhook URL. The still-encrypted archive is uploaded here
    # before being deleted on a wrong password attempt.
    discord_webhook: str = ""
    # How many wrong password attempts are allowed (within a single
    # `open` session) before the vault is uploaded and destroyed.
    max_attempts: int = 1

    @classmethod
    def load(cls, path: str | None = None) -> "Config":
        candidates = [path] if path else DEFAULT_CONFIG_PATHS
        for candidate in candidates:
            if candidate and os.path.isfile(candidate):
                return cls._from_file(candidate)
        return cls()

    @classmethod
    def _from_file(cls, path: str) -> "Config":
        import yaml

        with open(path, "r", encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}

        return cls(
            discord_webhook=data.get("discord_webhook", ""),
            max_attempts=int(data.get("max_attempts", 1)),
        )
