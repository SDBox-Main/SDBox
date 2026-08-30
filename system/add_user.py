"""Fullscreen SDBOX profile creator with a controller-friendly keyboard."""

import binascii
import os
import re
import shutil
import struct
import tempfile
import tkinter as tk
import zlib
from pathlib import Path
from typing import Callable, Optional

try:
    from .controller_ui import (
        ControllerNavigator,
        create_controller,
        stop_controller,
    )
except ImportError:  # Allows: python system/add_user.py
    from controller_ui import ControllerNavigator, create_controller, stop_controller


SYSTEM_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SYSTEM_DIR.parent
USERS_DIR = PROJECT_ROOT / "users"

BACKGROUND = "#08131f"
PANEL = "#102439"
PANEL_ALT = "#17324b"
TEXT = "#f4f8fb"
MUTED = "#9eb1c3"
ACCENT = "#22d3a6"
ACCENT_DARK = "#0d8f73"
ERROR = "#ff7b72"

USERNAME_PATTERN = re.compile(r"[a-z0-9](?:[a-z0-9_-]{0,30}[a-z0-9])?\Z")
WINDOWS_RESERVED_NAMES = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}


class UserValidationError(ValueError):
    pass


def validate_username(username: str, users_dir: Path = USERS_DIR) -> str:
    value = username.strip().lower()
    if not value:
        raise UserValidationError("Enter a username.")
    if not USERNAME_PATTERN.fullmatch(value):
        raise UserValidationError(
            "Use 1–32 lowercase letters, numbers, hyphens, or underscores."
        )
    if value in WINDOWS_RESERVED_NAMES:
        raise UserValidationError("That username is reserved by the system.")
    if (Path(users_dir) / value).exists():
        raise UserValidationError("That username already exists.")
    return value


def validate_display_name(display_name: str) -> str:
    value = " ".join(display_name.strip().split())
    if not value:
        raise UserValidationError("Enter a display name.")
    if len(value) > 48:
        raise UserValidationError("Display name must be 48 characters or fewer.")
    if any(ord(character) < 32 for character in value):
        raise UserValidationError("Display name contains an unsupported character.")
    return value


def _png_chunk(chunk_type: bytes, data: bytes) -> bytes:
    payload = chunk_type + data
    return (
        struct.pack(">I", len(data))
        + payload
        + struct.pack(">I", binascii.crc32(payload) & 0xFFFFFFFF)
    )


def default_icon_png(size: int = 256) -> bytes:
    """Build a small dependency-free PNG containing a generic avatar."""

    rows = []
    center = size / 2
    head_y = size * 0.38
    head_radius = size * 0.18
    body_y = size * 0.88
    body_rx = size * 0.35
    body_ry = size * 0.28

    for y in range(size):
        row = bytearray([0])  # PNG filter type: None
        for x in range(size):
            edge_glow = min(x, y, size - 1 - x, size - 1 - y) < size * 0.025
            in_head = (x - center) ** 2 + (y - head_y) ** 2 <= head_radius**2
            in_body = (
                ((x - center) / body_rx) ** 2
                + ((y - body_y) / body_ry) ** 2
                <= 1
            )
            if in_head or in_body:
                color = (234, 246, 251)
            elif edge_glow:
                color = (34, 211, 166)
            else:
                # A subtle vertical gradient behind the silhouette.
                color = (17, 43 + y * 18 // size, 65 + y * 24 // size)
            row.extend(color)
        rows.append(bytes(row))

    raw = b"".join(rows)
    header = struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _png_chunk(b"IHDR", header)
        + _png_chunk(b"IDAT", zlib.compress(raw, level=9))
        + _png_chunk(b"IEND", b"")
    )


def create_user(
    username: str,
    display_name: str,
    users_dir: Path = USERS_DIR,
) -> Path:
    """Validate and atomically create one profile directory."""

    users_path = Path(users_dir)
    users_path.mkdir(parents=True, exist_ok=True)
    safe_username = validate_username(username, users_path)
    safe_display_name = validate_display_name(display_name)
    final_path = users_path / safe_username
    temporary_path = Path(tempfile.mkdtemp(prefix=".new-user-", dir=users_path))

    try:
        (temporary_path / "display_name.txt").write_text(
            safe_display_name + "\n", encoding="utf-8"
        )
        (temporary_path / "icon.png").write_bytes(default_icon_png())
        # The destination was checked above, and rename also protects us from a
        # profile created concurrently between validation and this point.
        temporary_path.rename(final_path)
    except Exception:
        shutil.rmtree(temporary_path, ignore_errors=True)
        if final_path.exists():
            raise UserValidationError("That username already exists.")
        raise

    return final_path


class AddUserScreen(tk.Frame):
    """Embeddable add-user view used by logonui and by this file standalone."""

    KEY_ROWS = [
        list("1234567890") + ["BACKSPACE"],
        list("QWERTYUIOP"),
        list("ASDFGHJKL"),
        ["SHIFT"] + list("ZXCVBNM") + ["SPACE"],
        ["CLEAR", "CANCEL", "NEXT"],
    ]

    KEY_LABELS = {
        "BACKSPACE": "⌫",
        "SHIFT": "⇧ Shift",
        "SPACE": "Space",
        "CLEAR": "Clear",
        "CANCEL": "Cancel",
        "NEXT": "Next",
    }

    def __init__(
        self,
        master,
        on_complete: Callable[[Path], None],
        on_cancel: Callable[[], None],
        users_dir: Path = USERS_DIR,
    ) -> None:
        super().__init__(master, bg=BACKGROUND)
        self.on_complete = on_complete
        self.on_cancel = on_cancel
        self.users_dir = Path(users_dir)
        self.stage = "username"
        self.username = ""
        self.display_name = ""
        self.shift = False
        self.selected_row = 0
        self.selected_column = 0
        self.key_buttons = []
        self._build()
        self._refresh()

    @property
    def current_value(self) -> str:
        return self.username if self.stage == "username" else self.display_name

    @current_value.setter
    def current_value(self, value: str) -> None:
        if self.stage == "username":
            self.username = value
        else:
            self.display_name = value

    def _build(self) -> None:
        content = tk.Frame(self, bg=BACKGROUND)
        content.pack(expand=True, fill="both", padx=70, pady=42)

        top = tk.Frame(content, bg=BACKGROUND)
        top.pack(fill="x")
        tk.Label(
            top,
            text="SDBOX",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")
        self.step_label = tk.Label(
            top,
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 13),
        )
        self.step_label.pack(side="right")

        self.title_label = tk.Label(
            content,
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 34, "bold"),
        )
        self.title_label.pack(pady=(28, 4))
        self.help_label = tk.Label(
            content,
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 14),
        )
        self.help_label.pack(pady=(0, 18))

        field = tk.Frame(
            content,
            bg=PANEL,
            highlightbackground=ACCENT_DARK,
            highlightthickness=2,
        )
        field.pack(fill="x", padx=110, ipady=12)
        self.value_label = tk.Label(
            field,
            bg=PANEL,
            fg=TEXT,
            anchor="w",
            font=("Segoe UI", 24, "bold"),
            padx=18,
        )
        self.value_label.pack(fill="x")

        self.error_label = tk.Label(
            content,
            text="",
            bg=BACKGROUND,
            fg=ERROR,
            font=("Segoe UI", 12, "bold"),
        )
        self.error_label.pack(pady=(8, 4))

        self.keyboard = tk.Frame(content, bg=BACKGROUND)
        self.keyboard.pack(expand=True, pady=(4, 8))
        for row_index, keys in enumerate(self.KEY_ROWS):
            row_frame = tk.Frame(self.keyboard, bg=BACKGROUND)
            row_frame.pack(pady=4)
            button_row = []
            for column_index, key in enumerate(keys):
                width = 5
                if key in {"BACKSPACE", "SHIFT", "SPACE"}:
                    width = 10
                elif key in {"CLEAR", "CANCEL", "NEXT"}:
                    width = 12
                button = tk.Label(
                    row_frame,
                    text=self._label_for_key(key),
                    width=width,
                    height=2,
                    bg=PANEL,
                    fg=TEXT,
                    font=("Segoe UI", 12, "bold"),
                    highlightthickness=2,
                    highlightbackground=PANEL,
                    cursor="hand2",
                )
                button.pack(side="left", padx=4)
                button.bind(
                    "<Button-1>",
                    lambda _event, r=row_index, c=column_index: self._click_key(r, c),
                )
                button_row.append(button)
            self.key_buttons.append(button_row)

        tk.Label(
            content,
            text="D-pad / left stick: move    A: select    X: erase    Y: space    B: back",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack()

    def _label_for_key(self, key: str) -> str:
        if key == "NEXT" and self.stage == "display_name":
            return "Create profile"
        if len(key) == 1 and key.isalpha():
            return key.upper() if self.shift else key.lower()
        return self.KEY_LABELS.get(key, key)

    def _click_key(self, row: int, column: int) -> None:
        self.selected_row = row
        self.selected_column = column
        self._activate_selected()

    def _refresh(self) -> None:
        is_username = self.stage == "username"
        self.step_label.configure(text="Step 1 of 2" if is_username else "Step 2 of 2")
        self.title_label.configure(
            text="Choose a username" if is_username else "Choose a display name"
        )
        self.help_label.configure(
            text=(
                "This becomes the profile folder name."
                if is_username
                else f"This is the name shown on SDBOX for @{self.username}."
            )
        )
        shown_value = self.current_value or (
            "username" if is_username else "Display name"
        )
        self.value_label.configure(
            text=shown_value + ("_" if self.current_value else ""),
            fg=TEXT if self.current_value else MUTED,
        )

        for row_index, row in enumerate(self.key_buttons):
            for column_index, button in enumerate(row):
                key = self.KEY_ROWS[row_index][column_index]
                selected = (
                    row_index == self.selected_row
                    and column_index == self.selected_column
                )
                button.configure(
                    text=self._label_for_key(key),
                    bg=ACCENT_DARK if selected else PANEL,
                    highlightbackground=ACCENT if selected else PANEL,
                )

    def _move(self, vertical: int = 0, horizontal: int = 0) -> None:
        if vertical:
            new_row = (self.selected_row + vertical) % len(self.KEY_ROWS)
            old_length = max(1, len(self.KEY_ROWS[self.selected_row]) - 1)
            ratio = self.selected_column / old_length
            new_length = len(self.KEY_ROWS[new_row])
            self.selected_column = min(new_length - 1, round(ratio * (new_length - 1)))
            self.selected_row = new_row
        elif horizontal:
            row_length = len(self.KEY_ROWS[self.selected_row])
            self.selected_column = (self.selected_column + horizontal) % row_length
        self._refresh()

    def _append_character(self, character: str) -> None:
        if self.stage == "username":
            if character == " ":
                return
            character = character.lower()
            if not (character.isascii() and (character.isalnum() or character in "_-")):
                return
            if len(self.username) >= 32:
                return
        elif len(self.display_name) >= 48:
            return

        self.current_value += character
        self.error_label.configure(text="")
        if self.stage == "display_name" and self.shift and character.isalpha():
            self.shift = False
        self._refresh()

    def _erase(self) -> None:
        self.current_value = self.current_value[:-1]
        self.error_label.configure(text="")
        self._refresh()

    def _advance(self) -> None:
        try:
            if self.stage == "username":
                self.username = validate_username(self.username, self.users_dir)
                self.stage = "display_name"
                self.shift = True
                self.selected_row = len(self.KEY_ROWS) - 1
                self.selected_column = len(self.KEY_ROWS[-1]) - 1
                self.error_label.configure(text="")
                self._refresh()
                return

            path = create_user(self.username, self.display_name, self.users_dir)
        except (UserValidationError, OSError) as exc:
            self.error_label.configure(text=str(exc))
            return
        self.on_complete(path)

    def _go_back(self) -> None:
        if self.stage == "display_name":
            self.stage = "username"
            self.shift = False
            self.error_label.configure(text="")
            self._refresh()
        else:
            self.on_cancel()

    def _activate_selected(self) -> None:
        key = self.KEY_ROWS[self.selected_row][self.selected_column]
        if key == "BACKSPACE":
            self._erase()
        elif key == "SPACE":
            self._append_character(" ")
        elif key == "SHIFT":
            self.shift = not self.shift
            self._refresh()
        elif key == "CLEAR":
            self.current_value = ""
            self._refresh()
        elif key == "CANCEL":
            self._go_back()
        elif key == "NEXT":
            self._advance()
        elif len(key) == 1:
            output = key.upper() if self.shift else key.lower()
            self._append_character(output)

    def handle_action(self, action: str) -> None:
        if action == "up":
            self._move(vertical=-1)
        elif action == "down":
            self._move(vertical=1)
        elif action == "left":
            self._move(horizontal=-1)
        elif action == "right":
            self._move(horizontal=1)
        elif action == "accept":
            self._activate_selected()
        elif action == "back":
            self._go_back()
        elif action == "erase":
            self._erase()
        elif action == "space":
            self._append_character(" ")

    def handle_key(self, event) -> str:
        key = event.keysym
        if key == "Up":
            self.handle_action("up")
        elif key == "Down":
            self.handle_action("down")
        elif key == "Left":
            self.handle_action("left")
        elif key == "Right":
            self.handle_action("right")
        elif key in {"Return", "KP_Enter"}:
            self._advance()
        elif key == "BackSpace":
            self._erase()
        elif key == "Escape":
            self._go_back()
        elif event.char and event.char.isprintable():
            self._append_character(event.char)
        return "break"


def main() -> None:
    root = tk.Tk()
    root.title("SDBOX · Add user")
    root.configure(bg=BACKGROUND)
    root.attributes("-fullscreen", True)

    controller = create_controller()

    def close(_path: Optional[Path] = None) -> None:
        navigator.stop()
        stop_controller(controller)
        root.destroy()

    screen = AddUserScreen(root, on_complete=close, on_cancel=close)
    screen.pack(expand=True, fill="both")
    root.bind("<KeyPress>", screen.handle_key)
    root.protocol("WM_DELETE_WINDOW", close)
    navigator = ControllerNavigator(root, controller, screen.handle_action)
    navigator.start()
    root.mainloop()


if __name__ == "__main__":
    main()
