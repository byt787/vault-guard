"""Password-entry GUI shown when opening a vault.

A small black window with a masked text field. Correct password ->
decrypts and opens the folder. Wrong password -> counts against
`max_attempts`; once exceeded, the still-encrypted archive is uploaded
to the configured Discord webhook and then permanently deleted.
"""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pygame

from vault_guard import vault
from vault_guard.config import Config
from vault_guard.discord_notify import send_file
from vault_guard.explorer import open_in_file_browser

WINDOW_W, WINDOW_H = 420, 240

BG_COLOR = (0, 0, 0)
FIELD_COLOR = (30, 30, 30)
FIELD_BORDER = (90, 90, 90)
FIELD_BORDER_FOCUS = (90, 160, 220)
TEXT_COLOR = (230, 230, 230)
MUTED_COLOR = (150, 150, 150)
OK_COLOR = (60, 200, 90)
WARN_COLOR = (220, 190, 60)
DANGER_COLOR = (220, 70, 70)

FIELD_RECT = pygame.Rect((WINDOW_W - 300) // 2, 110, 300, 42)


def _log(msg: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {msg}", flush=True)


def _self_destruct(cfg: Config, archive_path: Path) -> None:
    _log(f"Max attempts exceeded - uploading {archive_path.name} to Discord before deleting it.")
    import socket

    message = (
        f":rotating_light: **Vault destroyed** on `{socket.gethostname()}`\n"
        f"Archive: `{archive_path.name}`\n"
        f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
        "A wrong password was entered too many times. This is the still "
        "AES-encrypted archive, kept here as a backup."
    )
    send_file(cfg.discord_webhook, archive_path, content=message)
    vault.destroy(archive_path)
    _log("Vault destroyed.")


def run(folder: str) -> None:
    folder_path = Path(folder).expanduser().resolve()
    archive_path = vault.archive_path_for(folder_path)
    cfg = Config.load()

    if not archive_path.is_file():
        print(f"[vault-guard] No vault found at {archive_path}")
        sys.exit(1)

    pygame.init()
    pygame.display.set_caption("vault-guard")
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), pygame.NOFRAME)

    title_font = pygame.font.SysFont("arial", 18, bold=True)
    text_font = pygame.font.SysFont("consolas", 20)
    small_font = pygame.font.SysFont("arial", 14)

    password = ""
    attempts_used = 0
    status_text = f"Enter the password for \u201c{folder_path.name}\u201d"
    status_color = MUTED_COLOR
    locked_out = False
    result_delay_until = None
    should_open_folder = False

    clock = pygame.time.Clock()
    running = True

    while running:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False
            elif event.type == pygame.KEYDOWN and not locked_out:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_RETURN:
                    if not password:
                        continue
                    try:
                        ok = vault.try_unlock(archive_path, password, folder_path)
                    except Exception as exc:
                        status_text = f"Error: {exc}"
                        status_color = DANGER_COLOR
                        password = ""
                        continue

                    if ok:
                        status_text = "Unlocked. Opening folder..."
                        status_color = OK_COLOR
                        should_open_folder = True
                        result_delay_until = time.time() + 1.2
                        locked_out = True  # stop accepting further input
                    else:
                        attempts_used += 1
                        remaining = cfg.max_attempts - attempts_used
                        password = ""
                        if remaining > 0:
                            status_text = f"Wrong password. {remaining} attempt(s) left."
                            status_color = WARN_COLOR
                        else:
                            status_text = "Wrong password. Destroying vault..."
                            status_color = DANGER_COLOR
                            locked_out = True
                            pygame.display.flip()  # show the message before we block
                            _self_destruct(cfg, archive_path)
                            status_text = "Vault destroyed."
                            result_delay_until = time.time() + 2.5
                elif event.key == pygame.K_BACKSPACE:
                    password = password[:-1]
                elif event.unicode and event.unicode.isprintable():
                    password += event.unicode

        if result_delay_until is not None and time.time() >= result_delay_until:
            running = False

        # ---- draw ----
        screen.fill(BG_COLOR)

        title_surf = title_font.render("vault-guard", True, TEXT_COLOR)
        screen.blit(title_surf, title_surf.get_rect(center=(WINDOW_W // 2, 34)))

        name_surf = small_font.render(folder_path.name, True, MUTED_COLOR)
        screen.blit(name_surf, name_surf.get_rect(center=(WINDOW_W // 2, 60)))

        pygame.draw.rect(screen, FIELD_COLOR, FIELD_RECT, border_radius=6)
        border_color = FIELD_BORDER_FOCUS if not locked_out else FIELD_BORDER
        pygame.draw.rect(screen, border_color, FIELD_RECT, width=2, border_radius=6)

        masked = "\u2022" * len(password)
        pw_surf = text_font.render(masked, True, TEXT_COLOR)
        screen.blit(pw_surf, (FIELD_RECT.x + 12, FIELD_RECT.y + 9))

        status_surf = small_font.render(status_text, True, status_color)
        screen.blit(status_surf, status_surf.get_rect(center=(WINDOW_W // 2, 175)))

        hint_surf = small_font.render("Enter to unlock \u00b7 Esc to cancel", True, MUTED_COLOR)
        screen.blit(hint_surf, hint_surf.get_rect(center=(WINDOW_W // 2, 205)))

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()

    if should_open_folder:
        open_in_file_browser(folder_path)


def main() -> None:
    import argparse

    parser = argparse.ArgumentParser(description="Password prompt to open a vault-guard vault.")
    parser.add_argument("folder", help="Path to the (plaintext) folder the vault was created from")
    args = parser.parse_args()
    run(args.folder)


if __name__ == "__main__":
    main()
