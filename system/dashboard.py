"""Fullscreen tabbed shell for the SDBOX console interface."""

import base64
import ctypes
import os
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path

try:
    from .add_user import default_icon_png, validate_display_name
    from .controller_test import ControllerTestScreen
    from .controller_ui import ControllerNavigator, create_controller, stop_controller
    from .dashboard_overlays import ControllerFileSelector, ControllerTextEditor
except ImportError:
    from add_user import default_icon_png, validate_display_name
    from controller_test import ControllerTestScreen
    from controller_ui import ControllerNavigator, create_controller, stop_controller
    from dashboard_overlays import ControllerFileSelector, ControllerTextEditor


SYSTEM_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SYSTEM_DIR.parent
USERS_DIR = PROJECT_ROOT / "users"
GAMES_DIR = PROJECT_ROOT / "games"
APPS_DIR = PROJECT_ROOT / "apps"
BLUETOOTH_MANAGER = SYSTEM_DIR / "bluetooth_manager.py"
LOGON_UI = SYSTEM_DIR / "logonui.py"

BACKGROUND = "#08131f"
PANEL = "#102439"
PANEL_ALT = "#17324b"
TEXT = "#f4f8fb"
MUTED = "#9eb1c3"
ACCENT = "#22d3a6"
ACCENT_DARK = "#0d8f73"
WARNING = "#ffcc66"
ERROR = "#ff7b72"


class LibraryEntry:
    def __init__(self, directory, display_name, icon_path, main_path):
        self.directory = Path(directory)
        self.display_name = display_name
        self.icon_path = Path(icon_path)
        self.main_path = Path(main_path)


def _read_name(directory):
    display_file = Path(directory) / "display_name.txt"
    try:
        value = display_file.read_text(encoding="utf-8").strip()
        if value:
            return value.splitlines()[0].strip()
    except (OSError, UnicodeError):
        pass
    return Path(directory).name


def discover_library(directory):
    """Return launchable directory entries sorted by their display name."""
    root = Path(directory)
    root.mkdir(parents=True, exist_ok=True)
    entries = []
    for child in root.iterdir():
        try:
            if not child.is_dir() or child.name.startswith("."):
                continue
        except OSError:
            continue
        entries.append(
            LibraryEntry(
                directory=child,
                display_name=_read_name(child),
                icon_path=child / "icon.png",
                main_path=child / "main.py",
            )
        )
    return sorted(entries, key=lambda item: (item.display_name.casefold(), item.directory.name.casefold()))


def resolve_profile(users_dir, username):
    """Resolve an environment username without permitting path traversal."""
    if not username:
        return None
    users_root = Path(users_dir).resolve()
    candidate = (users_root / username).resolve()
    if candidate.parent != users_root or not candidate.is_dir():
        return None
    return candidate


def find_disc_games():
    """Find root-level main.py launchers on mounted optical media."""
    candidates = []
    roots = []
    if os.name == "nt":
        try:
            get_drive_type = ctypes.windll.kernel32.GetDriveTypeW
            for letter_code in range(ord("A"), ord("Z") + 1):
                root = Path(chr(letter_code) + ":/")
                try:
                    if get_drive_type(str(root)) == 5:  # DRIVE_CDROM
                        roots.append(root)
                except OSError:
                    continue
        except (AttributeError, OSError):
            pass
    else:
        for mount_parent in (Path("/media"), Path("/mnt"), Path("/run/media")):
            if not mount_parent.is_dir():
                continue
            try:
                roots.extend(path for path in mount_parent.iterdir() if path.is_dir())
            except OSError:
                continue

    for root in roots:
        main_path = root / "main.py"
        try:
            if main_path.is_file():
                candidates.append(
                    LibraryEntry(root, _read_name(root) or "Disc game", root / "icon.png", main_path)
                )
        except OSError:
            continue
    return candidates


class DashboardCard(tk.Frame):
    def __init__(
        self,
        master,
        index,
        title,
        subtitle,
        on_click,
        selected=False,
        image=None,
        glyph="▶",
        width=220,
        height=245,
    ):
        background = PANEL_ALT if selected else PANEL
        super().__init__(
            master,
            width=width,
            height=height,
            bg=background,
            highlightbackground=ACCENT if selected else PANEL,
            highlightthickness=4 if selected else 2,
            cursor="hand2",
        )
        self.index = index
        self.on_click = on_click
        self.grid_propagate(False)

        if image is not None:
            icon = tk.Label(self, image=image, bg=background)
        else:
            icon = tk.Label(
                self,
                text=glyph,
                bg=background,
                fg=ACCENT,
                font=("Segoe UI Symbol", 52, "normal"),
            )
        icon.pack(expand=True, pady=(18, 4))
        title_label = tk.Label(
            self,
            text=title,
            bg=background,
            fg=TEXT,
            font=("Segoe UI", 15, "bold"),
            wraplength=width - 24,
        )
        title_label.pack(pady=(0, 2))
        subtitle_label = tk.Label(
            self,
            text=subtitle,
            bg=background,
            fg=MUTED,
            font=("Segoe UI", 10),
            wraplength=width - 24,
        )
        subtitle_label.pack(pady=(0, 16))
        for widget in (self, icon, title_label, subtitle_label):
            widget.bind("<Button-1>", lambda _event: self.on_click(self.index))

    def set_selected(self, selected):
        background = PANEL_ALT if selected else PANEL
        self.configure(
            bg=background,
            highlightbackground=ACCENT if selected else PANEL,
            highlightthickness=4 if selected else 2,
        )
        for child in self.winfo_children():
            child.configure(bg=background)


class DashboardApp:
    TAB_NAMES = ("Main", "Games", "Apps", "Settings")

    def __init__(self, root):
        self.root = root
        self.controller = create_controller()
        self.navigator = ControllerNavigator(root, self.controller, self.handle_action)
        self.current_tab = 0
        self.selected_index = 0
        self.card_columns = 1
        self.cards = []
        self.actions = []
        self.images = []
        self.overlay = None
        self.action_canvas = None
        self.action_grid = None
        self.child_process = None
        self.child_name = ""
        self.input_suspended = False
        self.current_username = os.environ.get("SDBOX_USERNAME", "")
        self.profile_directory = resolve_profile(USERS_DIR, self.current_username)
        self.display_name = self._profile_display_name()

        os.environ.setdefault("SDBOX_DIR", str(PROJECT_ROOT))
        GAMES_DIR.mkdir(parents=True, exist_ok=True)
        APPS_DIR.mkdir(parents=True, exist_ok=True)

        root.title("SDBOX · Dashboard")
        root.configure(bg=BACKGROUND)
        root.attributes("-fullscreen", True)
        root.bind("<KeyPress>", self.handle_key)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self.placeholder_image = self._placeholder_image(150)
        self._build_shell()
        self.switch_tab(0)
        self.navigator.start()

    def _profile_display_name(self):
        if self.profile_directory is None:
            return self.current_username or "Guest"
        return _read_name(self.profile_directory)

    @staticmethod
    def _placeholder_image(size):
        encoded = base64.b64encode(default_icon_png(size)).decode("ascii")
        return tk.PhotoImage(data=encoded)

    def _load_image(self, path, max_size=140):
        try:
            image = tk.PhotoImage(file=str(path))
            largest = max(image.width(), image.height())
            factor = max(1, (largest + max_size - 1) // max_size)
            if factor > 1:
                image = image.subsample(factor, factor)
            self.images.append(image)
            return image
        except (OSError, tk.TclError):
            return self.placeholder_image

    def _build_shell(self):
        header = tk.Frame(self.root, bg=BACKGROUND)
        header.pack(fill="x", padx=56, pady=(32, 6))
        tk.Label(
            header,
            text="SDBOX",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 20, "bold"),
        ).pack(side="left")
        self.identity_label = tk.Label(
            header,
            text=self.display_name,
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 13, "bold"),
        )
        self.identity_label.pack(side="right")

        self.tab_bar = tk.Frame(self.root, bg=BACKGROUND)
        self.tab_bar.pack(fill="x", padx=56, pady=(8, 4))
        self.tab_labels = []
        for index, name in enumerate(self.TAB_NAMES):
            label = tk.Label(
                self.tab_bar,
                text=name,
                bg=BACKGROUND,
                fg=MUTED,
                font=("Segoe UI", 15, "bold"),
                padx=22,
                pady=10,
                cursor="hand2",
            )
            label.pack(side="left")
            label.bind("<Button-1>", lambda _event, i=index: self.switch_tab(i))
            self.tab_labels.append(label)

        self.content = tk.Frame(self.root, bg=BACKGROUND)
        self.content.pack(expand=True, fill="both", padx=50, pady=(4, 0))
        self.status_label = tk.Label(
            self.root,
            text="",
            bg=BACKGROUND,
            fg=WARNING,
            font=("Segoe UI", 11, "bold"),
        )
        self.status_label.pack(pady=(3, 3))
        self.controls_label = tk.Label(
            self.root,
            text="D-pad / stick: move    A: open    LB/RB: tabs    B: Main",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 10),
        )
        self.controls_label.pack(pady=(0, 24))

    def _clear_content(self):
        for child in self.content.winfo_children():
            child.destroy()
        self.cards = []
        self.actions = []
        self.images = []
        self.selected_index = 0
        self.action_canvas = None
        self.action_grid = None

    def switch_tab(self, index):
        if self.input_suspended:
            return
        self.current_tab = index % len(self.TAB_NAMES)
        for tab_index, label in enumerate(self.tab_labels):
            selected = tab_index == self.current_tab
            label.configure(
                fg=TEXT if selected else MUTED,
                bg=PANEL_ALT if selected else BACKGROUND,
            )
        self.status_label.configure(text="")
        self._clear_content()
        if self.current_tab == 0:
            self._render_main()
        elif self.current_tab == 1:
            self._render_library(GAMES_DIR, "Games", "game")
        elif self.current_tab == 2:
            self._render_library(APPS_DIR, "Apps", "app")
        else:
            self._render_settings()

    def _page_header(self, title, subtitle):
        tk.Label(
            self.content,
            text=title,
            bg=BACKGROUND,
            fg=TEXT,
            anchor="w",
            font=("Segoe UI", 30, "bold"),
        ).pack(fill="x", padx=8, pady=(10, 0))
        tk.Label(
            self.content,
            text=subtitle,
            bg=BACKGROUND,
            fg=MUTED,
            anchor="w",
            font=("Segoe UI", 12),
        ).pack(fill="x", padx=8, pady=(0, 12))

    def _begin_card_grid(self):
        self.action_canvas = tk.Canvas(
            self.content,
            bg=BACKGROUND,
            highlightthickness=0,
            borderwidth=0,
        )
        self.action_canvas.pack(expand=True, fill="both")
        self.action_grid = tk.Frame(self.action_canvas, bg=BACKGROUND)
        self.action_window = self.action_canvas.create_window(
            (0, 0), window=self.action_grid, anchor="nw"
        )
        self.action_canvas.bind(
            "<Configure>",
            lambda event: self.action_canvas.itemconfigure(self.action_window, width=event.width),
        )
        self.action_grid.bind(
            "<Configure>",
            lambda _event: self.action_canvas.configure(scrollregion=self.action_canvas.bbox("all")),
        )

    def _add_card(
        self,
        title,
        subtitle,
        callback,
        row,
        column,
        image=None,
        glyph="▶",
        width=220,
        height=245,
    ):
        index = len(self.cards)
        card = DashboardCard(
            self.action_grid,
            index,
            title,
            subtitle,
            self._card_clicked,
            selected=index == self.selected_index,
            image=image,
            glyph=glyph,
            width=width,
            height=height,
        )
        card.grid(row=row, column=column, padx=12, pady=10)
        self.action_grid.grid_columnconfigure(column, weight=1)
        self.cards.append(card)
        self.actions.append(callback)

    def _finish_card_grid(self):
        self.action_grid.update_idletasks()
        self.action_canvas.configure(scrollregion=self.action_canvas.bbox("all"))

    def _render_main(self):
        self._page_header(
            "Welcome, " + self.display_name,
            "Jump back into a game, open an app, or start something from disc.",
        )
        self._begin_card_grid()
        self.card_columns = max(1, min(5, self.root.winfo_screenwidth() // 245))
        specs = [
            ("Games", "Browse installed games", lambda: self.switch_tab(1), "◈"),
            ("CD / DVD", "Launch main.py from an inserted game disc", self.launch_disc, "◉"),
            ("Apps", "Open installed console apps", lambda: self.switch_tab(2), "▦"),
            ("Settings", "Profile and connected devices", lambda: self.switch_tab(3), "⚙"),
            ("Sign out", "Return to profile selection", self.sign_out, "↩"),
        ]
        for index, (title, subtitle, callback, glyph) in enumerate(specs):
            self._add_card(
                title,
                subtitle,
                callback,
                index // self.card_columns,
                index % self.card_columns,
                glyph=glyph,
            )
        self._finish_card_grid()

    def _render_library(self, directory, title, singular):
        entries = discover_library(directory)
        self._page_header(
            title,
            f"{len(entries)} installed {singular}{'' if len(entries) == 1 else 's'}",
        )
        if not entries:
            tk.Label(
                self.content,
                text=f"No {title.lower()} installed yet.\nAdd a folder containing display_name.txt, icon.png, and main.py to {directory}.",
                bg=BACKGROUND,
                fg=MUTED,
                justify="center",
                font=("Segoe UI", 15),
            ).pack(expand=True)
            return
        self._begin_card_grid()
        self.card_columns = max(1, min(5, self.root.winfo_screenwidth() // 250))
        for index, entry in enumerate(entries):
            subtitle = "Ready" if entry.main_path.is_file() else "main.py missing"
            image = self._load_image(entry.icon_path)
            self._add_card(
                entry.display_name,
                subtitle,
                lambda item=entry: self.launch_entry(item),
                index // self.card_columns,
                index % self.card_columns,
                image=image,
            )
        self._finish_card_grid()

    def _render_settings(self):
        self._page_header(
            "Settings",
            "Manage the current profile and console devices.",
        )
        profile = tk.Frame(self.content, bg=BACKGROUND)
        profile.pack(fill="x", padx=8, pady=(0, 8))
        icon_path = self.profile_directory / "icon.png" if self.profile_directory else Path("")
        profile_image = self._load_image(icon_path, max_size=90)
        tk.Label(profile, image=profile_image, bg=BACKGROUND).pack(side="left", padx=(0, 14))
        identity = tk.Frame(profile, bg=BACKGROUND)
        identity.pack(side="left")
        tk.Label(
            identity,
            text=self.display_name,
            bg=BACKGROUND,
            fg=TEXT,
            anchor="w",
            font=("Segoe UI", 20, "bold"),
        ).pack(fill="x")
        tk.Label(
            identity,
            text="@" + self.current_username if self.current_username else "No profile selected",
            bg=BACKGROUND,
            fg=MUTED,
            anchor="w",
            font=("Segoe UI", 11),
        ).pack(fill="x")

        self._begin_card_grid()
        self.card_columns = 2
        tk.Label(
            self.action_grid,
            text="PROFILE",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 12, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", padx=12, pady=(4, 0))
        self._add_card(
            "Display name",
            self.display_name,
            self.edit_display_name,
            1,
            0,
            glyph="Aa",
            width=270,
            height=170,
        )
        self._add_card(
            "Profile icon",
            "Choose an image file",
            self.choose_profile_icon,
            1,
            1,
            image=profile_image,
            width=270,
            height=170,
        )
        tk.Label(
            self.action_grid,
            text="DEVICES",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 12, "bold"),
        ).grid(row=2, column=0, columnspan=2, sticky="w", padx=12, pady=(12, 0))
        self._add_card(
            "Bluetooth",
            "Pair and manage wireless devices",
            self.open_bluetooth,
            3,
            0,
            glyph="ᛒ",
            width=270,
            height=170,
        )
        self._add_card(
            "Controller test",
            "Buttons, sticks, triggers, and rumble",
            self.open_controller_test,
            3,
            1,
            glyph="◈",
            width=270,
            height=170,
        )
        self._finish_card_grid()

    def _card_clicked(self, index):
        if self.input_suspended:
            return
        if index == self.selected_index:
            self._activate_selected()
        else:
            self._select_card(index)

    def _select_card(self, index):
        if not self.cards:
            return
        old_index = self.selected_index
        self.selected_index = index % len(self.cards)
        self.cards[old_index].set_selected(False)
        self.cards[self.selected_index].set_selected(True)
        self.status_label.configure(text="")
        self._ensure_selected_visible()

    def _ensure_selected_visible(self):
        if self.action_canvas is None or not self.cards:
            return
        card = self.cards[self.selected_index]
        self.action_grid.update_idletasks()
        card_top = card.winfo_y()
        card_bottom = card_top + card.winfo_height()
        viewport = max(1, self.action_canvas.winfo_height())
        current_top = self.action_canvas.canvasy(0)
        content_height = max(1, self.action_grid.winfo_reqheight())
        if card_top < current_top:
            target = card_top
        elif card_bottom > current_top + viewport:
            target = card_bottom - viewport
        else:
            return
        self.action_canvas.yview_moveto(max(0.0, target / content_height))

    def _move_card(self, row_delta=0, column_delta=0):
        if not self.cards:
            return
        if column_delta:
            target = (self.selected_index + column_delta) % len(self.cards)
        else:
            row_count = (len(self.cards) + self.card_columns - 1) // self.card_columns
            row, column = divmod(self.selected_index, self.card_columns)
            target_row = (row + row_delta) % row_count
            first = target_row * self.card_columns
            length = min(self.card_columns, len(self.cards) - first)
            target = first + min(column, length - 1)
        self._select_card(target)

    def _activate_selected(self):
        if self.input_suspended:
            return
        if self.actions:
            self.actions[self.selected_index]()

    def launch_entry(self, entry):
        if self.input_suspended or (
            self.child_process is not None and self.child_process.poll() is None
        ):
            self.status_label.configure(
                text="Close " + (self.child_name or "the running app") + " first.",
                fg=WARNING,
            )
            return
        if not entry.main_path.is_file():
            self.status_label.configure(
                text=entry.display_name + " cannot start because main.py is missing.",
                fg=ERROR,
            )
            return
        try:
            process = subprocess.Popen(
                [sys.executable, str(entry.main_path)],
                cwd=str(entry.directory),
                env=os.environ.copy(),
            )
        except OSError as exc:
            self.status_label.configure(text="Could not start: " + str(exc), fg=ERROR)
            return

        self.child_process = process
        self.child_name = entry.display_name
        self.input_suspended = True
        self.navigator.stop()
        self.status_label.configure(text="Running " + entry.display_name + ".", fg=ACCENT)
        self.root.withdraw()
        threading.Thread(
            target=self._wait_for_child,
            args=(process, entry.display_name),
            name="SDBOXAppWaiter",
            daemon=True,
        ).start()

    def _wait_for_child(self, process, display_name):
        try:
            return_code = process.wait()
        except Exception:
            return_code = -1
        try:
            self.root.after(
                0,
                lambda: self._resume_after_child(process, display_name, return_code),
            )
        except (tk.TclError, RuntimeError):
            pass

    def _resume_after_child(self, process, display_name, return_code):
        if process is not self.child_process:
            return
        self.child_process = None
        self.child_name = ""
        self.input_suspended = False
        try:
            self.root.deiconify()
            self.root.attributes("-fullscreen", True)
            self.root.lift()
            self.root.focus_force()
        except tk.TclError:
            return
        self.navigator.start()
        if return_code == 0:
            self.status_label.configure(
                text="Closed " + display_name + ".",
                fg=ACCENT,
            )
        else:
            self.status_label.configure(
                text=display_name + " exited with code " + str(return_code) + ".",
                fg=WARNING,
            )

    def launch_disc(self):
        games = find_disc_games()
        if not games:
            self.status_label.configure(
                text="No CD/DVD game with a root-level main.py was found.",
                fg=WARNING,
            )
            return
        self.launch_entry(games[0])

    def sign_out(self):
        if not LOGON_UI.is_file():
            self.status_label.configure(text="Login screen is missing.", fg=ERROR)
            return
        environment = os.environ.copy()
        environment.pop("SDBOX_USERNAME", None)
        try:
            subprocess.Popen(
                [sys.executable, str(LOGON_UI)],
                cwd=str(PROJECT_ROOT),
                env=environment,
            )
        except OSError as exc:
            self.status_label.configure(text="Could not sign out: " + str(exc), fg=ERROR)
            return
        os.environ.pop("SDBOX_USERNAME", None)
        self.close()

    def open_bluetooth(self):
        if not BLUETOOTH_MANAGER.is_file():
            self.status_label.configure(text="Bluetooth manager is missing.", fg=ERROR)
            return
        window = None
        try:
            try:
                from .bluetooth_manager import BluetoothUI
            except ImportError:
                from bluetooth_manager import BluetoothUI

            self.navigator.stop()
            window = tk.Toplevel(self.root)

            def bluetooth_closed():
                self.navigator.start()
                self.root.focus_force()

            BluetoothUI(
                window,
                controller=self.controller,
                on_close=bluetooth_closed,
            )
            window.focus_force()
            self.status_label.configure(text="Bluetooth manager opened.", fg=ACCENT)
        except Exception as exc:
            if window is not None:
                try:
                    window.destroy()
                except tk.TclError:
                    pass
            self.navigator.start()
            self.status_label.configure(text="Could not open Bluetooth: " + str(exc), fg=ERROR)

    def _show_overlay(self, overlay):
        if self.overlay is not None:
            self.overlay.destroy()
        self.overlay = overlay
        self.overlay.place(x=0, y=0, relwidth=1, relheight=1)
        self.overlay.lift()

    def close_overlay(self):
        if self.overlay is not None:
            overlay = self.overlay
            self.overlay = None
            overlay.destroy()
        self.root.focus_force()

    def open_controller_test(self):
        self._show_overlay(
            ControllerTestScreen(self.root, self.controller, self.close_overlay)
        )

    def edit_display_name(self):
        if self.profile_directory is None:
            self.status_label.configure(text="No current profile is available.", fg=ERROR)
            return
        editor = ControllerTextEditor(
            self.root,
            "Edit display name",
            self.display_name,
            self._save_display_name,
            self.close_overlay,
        )
        self._show_overlay(editor)

    def _save_display_name(self, value):
        display_name = validate_display_name(value)
        temporary = self.profile_directory / ".display_name.tmp"
        temporary.write_text(display_name + "\n", encoding="utf-8")
        os.replace(str(temporary), str(self.profile_directory / "display_name.txt"))
        self.display_name = display_name
        self.identity_label.configure(text=display_name)
        self.close_overlay()
        self.switch_tab(3)
        self.status_label.configure(text="Display name updated.", fg=ACCENT)
        return True

    def choose_profile_icon(self):
        if self.profile_directory is None:
            self.status_label.configure(text="No current profile is available.", fg=ERROR)
            return
        pictures = Path.home() / "Pictures"
        initial = pictures if pictures.is_dir() else Path.home()
        selector = ControllerFileSelector(
            self.root,
            self._save_profile_icon,
            self.close_overlay,
            initial_directory=initial,
        )
        self._show_overlay(selector)

    def _save_profile_icon(self, source):
        temporary = self.profile_directory / ".icon.tmp.png"
        destination = self.profile_directory / "icon.png"
        try:
            image = tk.PhotoImage(file=str(source))
            image.write(str(temporary), format="png")
            os.replace(str(temporary), str(destination))
        except (OSError, tk.TclError) as exc:
            if temporary.exists():
                try:
                    temporary.unlink()
                except OSError:
                    pass
            if self.overlay is not None and hasattr(self.overlay, "status_label"):
                self.overlay.status_label.configure(text="Could not use image: " + str(exc))
            return False
        self.close_overlay()
        self.switch_tab(3)
        self.status_label.configure(text="Profile icon updated.", fg=ACCENT)
        return True

    def handle_action(self, action):
        if self.input_suspended:
            return
        if self.overlay is not None:
            self.overlay.handle_action(action)
            return
        if action == "left":
            self._move_card(column_delta=-1)
        elif action == "right":
            self._move_card(column_delta=1)
        elif action == "up":
            self._move_card(row_delta=-1)
        elif action == "down":
            self._move_card(row_delta=1)
        elif action == "accept":
            self._activate_selected()
        elif action == "tab_left":
            self.switch_tab(self.current_tab - 1)
        elif action == "tab_right":
            self.switch_tab(self.current_tab + 1)
        elif action == "back" and self.current_tab != 0:
            self.switch_tab(0)

    def handle_key(self, event):
        if self.input_suspended:
            return "break"
        if self.overlay is not None:
            return self.overlay.handle_key(event)
        mapping = {
            "Left": "left",
            "Right": "right",
            "Up": "up",
            "Down": "down",
            "Return": "accept",
            "KP_Enter": "accept",
            "Escape": "back",
            "Prior": "tab_left",
            "Next": "tab_right",
        }
        if event.keysym == "Tab":
            self.switch_tab(self.current_tab + (-1 if event.state & 1 else 1))
            return "break"
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
            return "break"
        return ""

    def close(self):
        if self.overlay is not None:
            self.overlay.destroy()
            self.overlay = None
        self.navigator.stop()
        stop_controller(self.controller)
        self.root.destroy()


def main():
    root = tk.Tk()
    DashboardApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
