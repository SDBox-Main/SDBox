"""Controller-first fullscreen overlays used by the SDBOX dashboard."""

import os
import string
import tkinter as tk
from pathlib import Path


BACKGROUND = "#08131f"
PANEL = "#102439"
PANEL_ALT = "#17324b"
TEXT = "#f4f8fb"
MUTED = "#9eb1c3"
ACCENT = "#22d3a6"
ACCENT_DARK = "#0d8f73"
ERROR = "#ff7b72"


class ControllerTextEditor(tk.Frame):
    """A small fullscreen text editor with an on-screen keyboard."""

    KEY_ROWS = [
        list("1234567890") + ["BACKSPACE"],
        list("QWERTYUIOP"),
        list("ASDFGHJKL"),
        ["SHIFT"] + list("ZXCVBNM") + ["SPACE"],
        ["CLEAR", "CANCEL", "SAVE"],
    ]
    LABELS = {
        "BACKSPACE": "⌫",
        "SHIFT": "⇧ Shift",
        "SPACE": "Space",
        "CLEAR": "Clear",
        "CANCEL": "Cancel",
        "SAVE": "Save",
    }

    def __init__(
        self,
        master,
        title,
        initial_value,
        on_save,
        on_cancel,
        max_length=48,
    ):
        super().__init__(master, bg=BACKGROUND)
        self.editor_title = title
        self.value = initial_value
        self.on_save = on_save
        self.on_cancel = on_cancel
        self.max_length = max_length
        self.shift = False
        self.selected_row = 0
        self.selected_column = 0
        self.buttons = []
        self._build()
        self._refresh()

    def _build(self):
        content = tk.Frame(self, bg=BACKGROUND)
        content.pack(expand=True, fill="both", padx=70, pady=42)

        tk.Label(
            content,
            text="SDBOX PROFILE",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 16, "bold"),
        ).pack()
        tk.Label(
            content,
            text=self.editor_title,
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 34, "bold"),
        ).pack(pady=(12, 18))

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
        self.error_label.pack(pady=(8, 2))

        keyboard = tk.Frame(content, bg=BACKGROUND)
        keyboard.pack(expand=True, pady=4)
        for row_index, keys in enumerate(self.KEY_ROWS):
            row_frame = tk.Frame(keyboard, bg=BACKGROUND)
            row_frame.pack(pady=4)
            button_row = []
            for column_index, key in enumerate(keys):
                width = 5
                if key in {"BACKSPACE", "SHIFT", "SPACE"}:
                    width = 10
                elif key in {"CLEAR", "CANCEL", "SAVE"}:
                    width = 12
                button = tk.Label(
                    row_frame,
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
                    lambda _event, r=row_index, c=column_index: self._click(r, c),
                )
                button_row.append(button)
            self.buttons.append(button_row)

        tk.Label(
            content,
            text="D-pad / stick: move    A: select    X: erase    Y: space    B: cancel",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack()

    def _key_label(self, key):
        if len(key) == 1 and key in string.ascii_uppercase:
            return key if self.shift else key.lower()
        return self.LABELS.get(key, key)

    def _refresh(self):
        self.value_label.configure(text=(self.value or "Display name") + "_")
        for row_index, row in enumerate(self.buttons):
            for column_index, button in enumerate(row):
                selected = (
                    row_index == self.selected_row
                    and column_index == self.selected_column
                )
                key = self.KEY_ROWS[row_index][column_index]
                button.configure(
                    text=self._key_label(key),
                    bg=ACCENT_DARK if selected else PANEL,
                    highlightbackground=ACCENT if selected else PANEL,
                )

    def _click(self, row, column):
        self.selected_row = row
        self.selected_column = column
        self._activate()

    def _move(self, vertical=0, horizontal=0):
        if vertical:
            new_row = (self.selected_row + vertical) % len(self.KEY_ROWS)
            old_max = max(1, len(self.KEY_ROWS[self.selected_row]) - 1)
            ratio = self.selected_column / old_max
            new_max = len(self.KEY_ROWS[new_row]) - 1
            self.selected_column = round(ratio * new_max)
            self.selected_row = new_row
        elif horizontal:
            row_length = len(self.KEY_ROWS[self.selected_row])
            self.selected_column = (self.selected_column + horizontal) % row_length
        self._refresh()

    def _append(self, character):
        if len(self.value) >= self.max_length:
            return
        if ord(character) < 32:
            return
        self.value += character
        self.error_label.configure(text="")
        if self.shift and character.isalpha():
            self.shift = False
        self._refresh()

    def _erase(self):
        self.value = self.value[:-1]
        self.error_label.configure(text="")
        self._refresh()

    def _save(self):
        try:
            result = self.on_save(self.value)
        except (ValueError, OSError) as exc:
            self.error_label.configure(text=str(exc))
            return
        if result is False:
            return

    def _activate(self):
        key = self.KEY_ROWS[self.selected_row][self.selected_column]
        if key == "BACKSPACE":
            self._erase()
        elif key == "SHIFT":
            self.shift = not self.shift
            self._refresh()
        elif key == "SPACE":
            self._append(" ")
        elif key == "CLEAR":
            self.value = ""
            self._refresh()
        elif key == "CANCEL":
            self.on_cancel()
        elif key == "SAVE":
            self._save()
        else:
            self._append(key if self.shift else key.lower())

    def handle_action(self, action):
        if action == "up":
            self._move(vertical=-1)
        elif action == "down":
            self._move(vertical=1)
        elif action == "left":
            self._move(horizontal=-1)
        elif action == "right":
            self._move(horizontal=1)
        elif action == "accept":
            self._activate()
        elif action == "back":
            self.on_cancel()
        elif action == "erase":
            self._erase()
        elif action == "space":
            self._append(" ")

    def handle_key(self, event):
        mapping = {
            "Up": "up",
            "Down": "down",
            "Left": "left",
            "Right": "right",
        }
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
        elif event.keysym in {"Return", "KP_Enter"}:
            self._save()
        elif event.keysym == "BackSpace":
            self._erase()
        elif event.keysym == "Escape":
            self.on_cancel()
        elif event.char and event.char.isprintable():
            self._append(event.char)
        return "break"


class ControllerFileSelector(tk.Frame):
    """A fullscreen image selector designed for D-pad navigation."""

    IMAGE_SUFFIXES = {".png", ".gif", ".ppm", ".pgm"}
    ROW_HEIGHT = 58

    def __init__(self, master, on_select, on_cancel, initial_directory=None):
        super().__init__(master, bg=BACKGROUND)
        self.on_select = on_select
        self.on_cancel = on_cancel
        self.current_directory = None
        self.items = []
        self.rows = []
        self.selected_index = 0
        self.preview_image = None
        self._build()

        start = initial_directory
        if start is None or not Path(start).is_dir():
            pictures = Path.home() / "Pictures"
            start = pictures if pictures.is_dir() else Path.home()
        self._load_directory(Path(start))

    def _build(self):
        header = tk.Frame(self, bg=BACKGROUND)
        header.pack(fill="x", padx=58, pady=(38, 12))
        tk.Label(
            header,
            text="CHOOSE PROFILE ICON",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 16, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text="PNG, GIF, PPM, or PGM",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(side="right")

        self.path_label = tk.Label(
            self,
            text="",
            bg=BACKGROUND,
            fg=TEXT,
            anchor="w",
            font=("Segoe UI", 15, "bold"),
        )
        self.path_label.pack(fill="x", padx=58, pady=(0, 12))

        body = tk.Frame(self, bg=BACKGROUND)
        body.pack(expand=True, fill="both", padx=58, pady=4)

        list_panel = tk.Frame(
            body,
            bg=PANEL,
            highlightbackground=PANEL_ALT,
            highlightthickness=2,
        )
        list_panel.pack(side="left", expand=True, fill="both", padx=(0, 16))
        self.canvas = tk.Canvas(
            list_panel, bg=PANEL, highlightthickness=0, borderwidth=0
        )
        self.canvas.pack(expand=True, fill="both")
        self.row_frame = tk.Frame(self.canvas, bg=PANEL)
        self.row_window = self.canvas.create_window(
            (0, 0), window=self.row_frame, anchor="nw"
        )
        self.canvas.bind("<Configure>", self._resize_rows)
        self.row_frame.bind("<Configure>", self._update_scroll_region)

        preview_panel = tk.Frame(
            body,
            width=330,
            bg=PANEL,
            highlightbackground=PANEL_ALT,
            highlightthickness=2,
        )
        preview_panel.pack(side="right", fill="y")
        preview_panel.pack_propagate(False)
        self.preview = tk.Label(
            preview_panel,
            text="Select an image\nto preview it",
            bg=PANEL,
            fg=MUTED,
            font=("Segoe UI", 14),
            wraplength=290,
        )
        self.preview.pack(expand=True, padx=18, pady=18)

        self.status_label = tk.Label(
            self,
            text="",
            bg=BACKGROUND,
            fg=ERROR,
            font=("Segoe UI", 11, "bold"),
        )
        self.status_label.pack(pady=4)
        tk.Label(
            self,
            text="Up/Down: choose    A/Right: open or select    B/Left: parent    X: cancel",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(pady=(0, 30))

    def _resize_rows(self, event):
        self.canvas.itemconfigure(self.row_window, width=event.width)

    def _update_scroll_region(self, _event=None):
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    @staticmethod
    def _locations():
        locations = []
        candidates = [Path.home() / "Pictures", Path.home()]
        if os.name == "nt":
            for letter in string.ascii_uppercase:
                candidate = Path(letter + ":/")
                try:
                    if candidate.exists():
                        candidates.append(candidate)
                except OSError:
                    pass
        else:
            candidates.append(Path("/"))

        seen = set()
        for path in candidates:
            try:
                key = str(path.resolve()).casefold()
            except OSError:
                continue
            if path.is_dir() and key not in seen:
                seen.add(key)
                locations.append(path)
        return locations

    def _read_items(self, directory):
        if directory is None:
            return [(path.name or str(path), path, "directory") for path in self._locations()]
        directories = []
        images = []
        try:
            children = list(directory.iterdir())
        except (OSError, PermissionError) as exc:
            self.status_label.configure(text=str(exc))
            return []
        for path in children:
            if path.name.startswith("."):
                continue
            try:
                if path.is_dir():
                    directories.append((path.name, path, "directory"))
                elif path.suffix.lower() in self.IMAGE_SUFFIXES:
                    images.append((path.name, path, "image"))
            except OSError:
                continue
        key = lambda item: item[0].casefold()
        return sorted(directories, key=key) + sorted(images, key=key)

    def _load_directory(self, directory):
        self.current_directory = directory
        self.status_label.configure(text="")
        self.items = self._read_items(directory)
        self.selected_index = 0
        self.path_label.configure(
            text="Locations" if directory is None else str(directory)
        )
        self._rebuild_rows()

    def _rebuild_rows(self):
        for row in self.rows:
            row.destroy()
        self.rows = []
        if not self.items:
            empty = tk.Label(
                self.row_frame,
                text="No folders or supported images here.",
                bg=PANEL,
                fg=MUTED,
                font=("Segoe UI", 14),
                pady=30,
            )
            empty.pack(fill="x")
            self.rows.append(empty)
            self._show_preview()
            return

        for index, (name, _path, kind) in enumerate(self.items):
            selected = index == self.selected_index
            row = tk.Label(
                self.row_frame,
                text=("▸  " if kind == "directory" else "▣  ") + name,
                height=2,
                anchor="w",
                padx=18,
                bg=ACCENT_DARK if selected else PANEL,
                fg=TEXT,
                font=("Segoe UI", 13, "bold" if selected else "normal"),
                cursor="hand2",
            )
            row.pack(fill="x", padx=6, pady=3)
            row.bind("<Button-1>", lambda _event, i=index: self._click_row(i))
            self.rows.append(row)
        self.row_frame.update_idletasks()
        self._update_scroll_region()
        self._show_preview()

    def _click_row(self, index):
        if index == self.selected_index:
            self._activate()
        else:
            self._select(index)

    def _set_row_selected(self, index, selected):
        if index >= len(self.items):
            return
        self.rows[index].configure(
            bg=ACCENT_DARK if selected else PANEL,
            font=("Segoe UI", 13, "bold" if selected else "normal"),
        )

    def _select(self, index):
        if not self.items:
            return
        old_index = self.selected_index
        self.selected_index = index % len(self.items)
        self._set_row_selected(old_index, False)
        self._set_row_selected(self.selected_index, True)
        self.status_label.configure(text="")
        self._scroll_selected_into_view()
        self._show_preview()

    def _scroll_selected_into_view(self):
        row = self.rows[self.selected_index]
        self.row_frame.update_idletasks()
        row_top = row.winfo_y()
        row_bottom = row_top + row.winfo_height()
        viewport_height = max(1, self.canvas.winfo_height())
        current_top = self.canvas.canvasy(0)
        content_height = max(1, self.row_frame.winfo_reqheight())
        if row_top < current_top:
            target = row_top
        elif row_bottom > current_top + viewport_height:
            target = row_bottom - viewport_height
        else:
            return
        self.canvas.yview_moveto(max(0.0, target / content_height))

    def _show_preview(self):
        self.preview_image = None
        if not self.items:
            self.preview.configure(text="Nothing to preview", image="")
            return
        name, path, kind = self.items[self.selected_index]
        if kind == "directory":
            self.preview.configure(text="Folder\n\n" + name, image="")
            return
        try:
            image = tk.PhotoImage(file=str(path))
            factor = max(1, max(image.width(), image.height()) // 260)
            if factor > 1:
                image = image.subsample(factor, factor)
            self.preview_image = image
            self.preview.configure(text=name, image=image, compound="top")
        except (OSError, tk.TclError) as exc:
            self.preview.configure(text="Preview unavailable\n\n" + str(exc), image="")

    def _activate(self):
        if not self.items:
            return
        _name, path, kind = self.items[self.selected_index]
        if kind == "directory":
            self._load_directory(path)
        else:
            self.on_select(path)

    def _go_parent(self):
        if self.current_directory is None:
            self.on_cancel()
            return
        parent = self.current_directory.parent
        if parent == self.current_directory:
            self._load_directory(None)
        else:
            self._load_directory(parent)

    def handle_action(self, action):
        if action == "up":
            self._select(self.selected_index - 1)
        elif action == "down":
            self._select(self.selected_index + 1)
        elif action in {"right", "accept"}:
            self._activate()
        elif action in {"left", "back"}:
            self._go_parent()
        elif action == "erase":
            self.on_cancel()

    def handle_key(self, event):
        mapping = {
            "Up": "up",
            "Down": "down",
            "Left": "left",
            "Right": "right",
            "Return": "accept",
            "KP_Enter": "accept",
            "Escape": "erase",
        }
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
            return "break"
        return ""
