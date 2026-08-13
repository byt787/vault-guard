"""vault_guard.app - the main vault-guard interface.

A small, borderless window (same look & feel as usb-lock) where you
pick a folder, then lock or unlock it - no command line needed.

Run:
    python -m vault_guard.app
"""
from __future__ import annotations

import socket
import sys
import time
from pathlib import Path

import pygame

from vault_guard import vault
from vault_guard.config import Config
from vault_guard.discord_notify import send_file
from vault_guard.explorer import open_in_file_browser

WINDOW_W, WINDOW_H = 400, 430

BG_COLOR = (0, 0, 0)
PANEL_COLOR = (22, 22, 22)
FIELD_COLOR = (30, 30, 30)
BORDER_COLOR = (70, 70, 70)
BORDER_FOCUS = (90, 160, 220)
TEXT_COLOR = (230, 230, 230)
MUTED_COLOR = (140, 140, 140)
OK_COLOR = (60, 200, 90)
WARN_COLOR = (220, 190, 60)
DANGER_COLOR = (220, 70, 70)
BTN_COLOR = (45, 45, 45)
BTN_HOVER = (65, 65, 65)
BTN_DISABLED = (28, 28, 28)
CLOSE_COLOR = (90, 90, 90)
CLOSE_HOVER_COLOR = (200, 60, 60)

MARGIN = 24

SELECT_BTN = pygame.Rect(MARGIN, 78, WINDOW_W - 2 * MARGIN, 38)
VAULT_LINK_RECT = pygame.Rect(MARGIN, 122, WINDOW_W - 2 * MARGIN, 18)
FIELD_RECT = pygame.Rect(MARGIN, 156, WINDOW_W - 2 * MARGIN, 40)
LOCK_BTN = pygame.Rect(MARGIN, 214, (WINDOW_W - 2 * MARGIN - 12) // 2, 44)
UNLOCK_BTN = pygame.Rect(LOCK_BTN.right + 12, 214, LOCK_BTN.width, 44)

CLOSE_RADIUS = 8
CLOSE_CENTER = (WINDOW_W - 16, 16)

LOG_TOP = 292
LOG_LINE_H = 18
MAX_LOG_LINES = 6


class State:
    IDLE = "idle"           # no folder selected
    LOCKED = "locked"       # .vault exists, no plaintext folder
    UNLOCKED = "unlocked"   # plaintext folder exists, no .vault
    CONFIRM_LOCK = "confirm_lock"  # waiting for the password to be retyped


class App:
    def __init__(self) -> None:
        self.cfg = Config.load()
        self.folder_path: Path | None = None
        self.archive_path: Path | None = None
        self.state = State.IDLE
        self.password = ""
        self._pending_password = ""
        self.attempts_used = 0
        self.status_text = "Select a folder to get started."
        self.status_color = MUTED_COLOR
        self.log_lines: list[str] = []

    # ---------------------------------------------------------- logging --
    def log(self, msg: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        line = f"[{stamp}] {msg}"
        print(line, flush=True)
        self.log_lines.append(msg)
        self.log_lines = self.log_lines[-MAX_LOG_LINES:]

    def set_status(self, text: str, color=MUTED_COLOR) -> None:
        self.status_text = text
        self.status_color = color

    # ------------------------------------------------------ folder pick --
    def pick_folder(self) -> None:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askdirectory(title="Select a folder to lock/unlock")
        root.destroy()

        if not chosen:
            return

        path = Path(chosen)
        archive = vault.archive_path_for(path)

        if path.is_dir():
            self.folder_path = path
            self.archive_path = archive
            self.state = State.UNLOCKED if not archive.is_file() else State.LOCKED
            # If both a plaintext folder AND an archive exist, trust the
            # plaintext folder as "the current truth" (unlocked).
            if path.is_dir():
                self.state = State.UNLOCKED
            self.log(f"Selected: {path}")
            self.set_status(
                "Folder is unlocked - ready to lock." if self.state == State.UNLOCKED
                else "Vault found - enter password to unlock.",
                MUTED_COLOR,
            )
        elif archive.is_file():
            # They picked where a folder used to be, but it's locked now.
            self.folder_path = path
            self.archive_path = archive
            self.state = State.LOCKED
            self.log(f"Selected (locked): {archive}")
            self.set_status("Vault found - enter password to unlock.", MUTED_COLOR)
        else:
            self.set_status("That folder doesn't exist (anymore).", DANGER_COLOR)

        self.password = ""
        self.attempts_used = 0

    def pick_vault_file(self) -> None:
        import tkinter as tk
        from tkinter import filedialog

        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        chosen = filedialog.askopenfilename(
            title="Select a .vault file to unlock",
            filetypes=[("Vault files", "*.vault"), ("All files", "*.*")],
        )
        root.destroy()

        if not chosen:
            return

        selected = Path(chosen)
        if not selected.is_file():
            self.set_status("That file doesn't exist (anymore).", DANGER_COLOR)
            return

        archive_path, folder_path = vault.resolve_archive_and_folder(selected)
        self.folder_path = folder_path
        self.archive_path = archive_path
        self.state = State.LOCKED
        self.log(f"Selected (locked): {archive_path}")
        self.set_status("Vault found - enter password to unlock.", MUTED_COLOR)
        self.password = ""
        self.attempts_used = 0

    # -------------------------------------------------------------- lock --
    def request_lock(self) -> None:
        if self.state != State.UNLOCKED or self.folder_path is None:
            return
        if not self.password:
            self.set_status("Type a password first.", WARN_COLOR)
            return

        self._pending_password = self.password
        self.password = ""
        self.state = State.CONFIRM_LOCK
        self.set_status("Re-enter the password to confirm.", WARN_COLOR)

    def confirm_lock(self) -> None:
        if self.password != self._pending_password:
            self.password = ""
            self._pending_password = ""
            self.state = State.UNLOCKED
            self.set_status("Passwords didn't match. Try again.", DANGER_COLOR)
            return

        try:
            archive = vault.lock_folder(self.folder_path, self.password)
        except Exception as exc:
            self.log(f"Lock failed: {exc}")
            self.set_status(f"Lock failed: {exc}", DANGER_COLOR)
            self.state = State.UNLOCKED
            self.password = ""
            self._pending_password = ""
            return

        self.archive_path = archive
        self.state = State.LOCKED
        self.password = ""
        self._pending_password = ""
        self.attempts_used = 0
        self.log(f"Locked -> {archive.name}")
        self.set_status("Locked. Folder is now encrypted.", OK_COLOR)

    # ------------------------------------------------------------ unlock --
    def request_unlock(self) -> None:
        if self.state != State.LOCKED or self.archive_path is None:
            return
        if not self.password:
            self.set_status("Type the password first.", WARN_COLOR)
            return

        try:
            ok = vault.try_unlock(self.archive_path, self.password, self.folder_path)
        except Exception as exc:
            self.log(f"Unlock error: {exc}")
            self.set_status(f"Error: {exc}", DANGER_COLOR)
            self.password = ""
            return

        if ok:
            self.state = State.UNLOCKED
            self.attempts_used = 0
            self.log(f"Unlocked -> {self.folder_path}")
            self.set_status("Unlocked. Opening folder...", OK_COLOR)
            open_in_file_browser(self.folder_path)
            self.password = ""
            return

        self.attempts_used += 1
        remaining = self.cfg.max_attempts - self.attempts_used
        self.password = ""

        if remaining > 0:
            self.set_status(f"Wrong password. {remaining} attempt(s) left.", WARN_COLOR)
            self.log("Wrong password.")
        else:
            self.set_status("Wrong password. Destroying vault...", DANGER_COLOR)
            self._self_destruct()

    def _self_destruct(self) -> None:
        self.log(f"Max attempts exceeded - uploading {self.archive_path.name} to Discord.")
        message = (
            f":rotating_light: **Vault destroyed** on `{socket.gethostname()}`\n"
            f"Archive: `{self.archive_path.name}`\n"
            f"Time: {time.strftime('%Y-%m-%d %H:%M:%S')}\n"
            "A wrong password was entered too many times. This is the still "
            "AES-encrypted archive, kept here as a backup."
        )
        send_file(self.cfg.discord_webhook, self.archive_path, content=message)
        vault.destroy(self.archive_path)
        self.log("Vault destroyed.")
        self.set_status("Vault destroyed. Nothing left to unlock.", DANGER_COLOR)
        self.state = State.IDLE
        self.folder_path = None
        self.archive_path = None

    # --------------------------------------------------------- submit key -
    def submit(self) -> None:
        if self.state == State.UNLOCKED:
            self.request_lock()
        elif self.state == State.CONFIRM_LOCK:
            self.confirm_lock()
        elif self.state == State.LOCKED:
            self.request_unlock()


def _draw_button(surface, rect, label, font, enabled, hovered, color_override=None):
    if not enabled:
        color = BTN_DISABLED
        text_color = MUTED_COLOR
    elif color_override:
        color = color_override
        text_color = (10, 10, 10)
    else:
        color = BTN_HOVER if hovered else BTN_COLOR
        text_color = TEXT_COLOR
    pygame.draw.rect(surface, color, rect, border_radius=8)
    label_surf = font.render(label, True, text_color)
    surface.blit(label_surf, label_surf.get_rect(center=rect.center))


def _draw_link(surface, rect, text, font, hovered):
    color = TEXT_COLOR if hovered else MUTED_COLOR
    text_surf = font.render(text, True, color)
    text_rect = text_surf.get_rect(center=rect.center)
    surface.blit(text_surf, text_rect)
    if hovered:
        underline_y = text_rect.bottom + 1
        pygame.draw.line(surface, color, (text_rect.left, underline_y), (text_rect.right, underline_y), 1)


def _truncate(text: str, font, max_width: int) -> str:
    if font.size(text)[0] <= max_width:
        return text
    ellipsis = "..."
    while text and font.size(text + ellipsis)[0] > max_width:
        text = text[:-1]
    return text + ellipsis


def run() -> None:
    import os

    os.environ.setdefault("SDL_VIDEO_CENTERED", "1")
    pygame.init()
    pygame.display.set_caption("vault-guard")
    screen = pygame.display.set_mode((WINDOW_W, WINDOW_H), pygame.NOFRAME)

    title_font = pygame.font.SysFont("arial", 20, bold=True)
    label_font = pygame.font.SysFont("arial", 14)
    field_font = pygame.font.SysFont("consolas", 18)
    btn_font = pygame.font.SysFont("arial", 15, bold=True)
    log_font = pygame.font.SysFont("consolas", 12)

    app = App()

    try:
        from pygame._sdl2.video import Window
        sdl_window = Window.from_display_module()
    except Exception:
        sdl_window = None

    dragging = False
    clock = pygame.time.Clock()
    running = True

    while running:
        mouse_pos = pygame.mouse.get_pos()

        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                running = False

            elif event.type == pygame.KEYDOWN:
                if event.key == pygame.K_ESCAPE:
                    running = False
                elif event.key == pygame.K_RETURN:
                    app.submit()
                elif event.key == pygame.K_BACKSPACE:
                    app.password = app.password[:-1]
                elif event.unicode and event.unicode.isprintable():
                    app.password += event.unicode

            elif event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                dx = event.pos[0] - CLOSE_CENTER[0]
                dy = event.pos[1] - CLOSE_CENTER[1]
                if dx * dx + dy * dy <= (CLOSE_RADIUS + 4) ** 2:
                    running = False
                elif SELECT_BTN.collidepoint(event.pos):
                    app.pick_folder()
                elif VAULT_LINK_RECT.collidepoint(event.pos):
                    app.pick_vault_file()
                elif LOCK_BTN.collidepoint(event.pos) and app.state in (State.UNLOCKED, State.CONFIRM_LOCK):
                    app.submit()
                elif UNLOCK_BTN.collidepoint(event.pos) and app.state == State.LOCKED:
                    app.request_unlock()
                elif not FIELD_RECT.collidepoint(event.pos) and sdl_window is not None:
                    dragging = True
                    pygame.mouse.get_rel()

            elif event.type == pygame.MOUSEBUTTONUP and event.button == 1:
                dragging = False

            elif event.type == pygame.MOUSEMOTION and dragging and sdl_window is not None:
                rel_x, rel_y = event.rel
                x, y = sdl_window.position
                sdl_window.position = (x + rel_x, y + rel_y)

        # ---------------------------------------------------------- draw --
        screen.fill(BG_COLOR)

        title_surf = title_font.render("vault-guard", True, TEXT_COLOR)
        screen.blit(title_surf, title_surf.get_rect(center=(WINDOW_W // 2, 32)))

        folder_label = (
            _truncate(str(app.folder_path), label_font, WINDOW_W - 2 * MARGIN)
            if app.folder_path else "No folder selected"
        )
        state_icon = {"idle": "", "locked": "\U0001F512 ", "unlocked": "\U0001F513 ", "confirm_lock": "\U0001F513 "}[app.state]
        folder_surf = label_font.render(state_icon + folder_label, True, MUTED_COLOR)
        screen.blit(folder_surf, (MARGIN, 56))

        select_hovered = SELECT_BTN.collidepoint(mouse_pos)
        _draw_button(screen, SELECT_BTN, "Select Folder", btn_font, True, select_hovered)

        link_hovered = VAULT_LINK_RECT.collidepoint(mouse_pos)
        _draw_link(screen, VAULT_LINK_RECT, "...or select a .vault file directly", label_font, link_hovered)

        pygame.draw.rect(screen, FIELD_COLOR, FIELD_RECT, border_radius=6)
        field_border = BORDER_FOCUS if app.state in (State.UNLOCKED, State.LOCKED, State.CONFIRM_LOCK) else BORDER_COLOR
        pygame.draw.rect(screen, field_border, FIELD_RECT, width=2, border_radius=6)
        masked = "\u2022" * len(app.password)
        pw_surf = field_font.render(masked, True, TEXT_COLOR)
        screen.blit(pw_surf, (FIELD_RECT.x + 12, FIELD_RECT.y + 8))
        pw_hint = "Password" if app.state != State.CONFIRM_LOCK else "Confirm password"
        if not app.password:
            hint_surf = field_font.render(pw_hint, True, MUTED_COLOR)
            screen.blit(hint_surf, (FIELD_RECT.x + 12, FIELD_RECT.y + 8))

        lock_enabled = app.state in (State.UNLOCKED, State.CONFIRM_LOCK)
        unlock_enabled = app.state == State.LOCKED
        lock_label = "Confirm" if app.state == State.CONFIRM_LOCK else "Lock"
        _draw_button(
            screen, LOCK_BTN, lock_label, btn_font, lock_enabled,
            LOCK_BTN.collidepoint(mouse_pos),
            color_override=OK_COLOR if lock_enabled else None,
        )
        _draw_button(
            screen, UNLOCK_BTN, "Unlock", btn_font, unlock_enabled,
            UNLOCK_BTN.collidepoint(mouse_pos),
            color_override=(90, 160, 220) if unlock_enabled else None,
        )

        status_surf = label_font.render(app.status_text, True, app.status_color)
        screen.blit(status_surf, status_surf.get_rect(center=(WINDOW_W // 2, 284)))

        y = LOG_TOP
        for line in app.log_lines:
            line_surf = log_font.render(_truncate(line, log_font, WINDOW_W - 2 * MARGIN), True, MUTED_COLOR)
            screen.blit(line_surf, (MARGIN, y))
            y += LOG_LINE_H

        hovered_close = (
            (mouse_pos[0] - CLOSE_CENTER[0]) ** 2 + (mouse_pos[1] - CLOSE_CENTER[1]) ** 2
            <= (CLOSE_RADIUS + 4) ** 2
        )
        pygame.draw.circle(
            screen, CLOSE_HOVER_COLOR if hovered_close else CLOSE_COLOR, CLOSE_CENTER, CLOSE_RADIUS
        )

        pygame.display.flip()
        clock.tick(30)

    pygame.quit()
    sys.exit(0)


if __name__ == "__main__":
    run()
