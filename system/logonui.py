"""Fullscreen SDBOX profile chooser."""

import os
import base64
import subprocess
import sys
import time
import tkinter as tk
from pathlib import Path
from typing import Optional

try:
    from .add_user import AddUserScreen, default_icon_png
    from .controller_ui import (
        ControllerNavigator,
        create_controller,
        stop_controller,
    )
except ImportError:  # Allows: python system/logonui.py
    from add_user import AddUserScreen, default_icon_png
    from controller_ui import ControllerNavigator, create_controller, stop_controller


SYSTEM_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SYSTEM_DIR.parent
USERS_DIR = PROJECT_ROOT / "users"
DASHBOARD_PATH = SYSTEM_DIR / "dashboard.py"

BACKGROUND = "#08131f"
PANEL = "#102439"
PANEL_ALT = "#17324b"
TEXT = "#f4f8fb"
MUTED = "#9eb1c3"
ACCENT = "#22d3a6"
ACCENT_DARK = "#0d8f73"
WARNING = "#ffcc66"


class Profile:
    def __init__(self, username, display_name, directory, icon_path):
        self.username = username
        self.display_name = display_name
        self.directory = directory
        self.icon_path = icon_path


def discover_profiles(users_dir: Path = USERS_DIR):
    users_path = Path(users_dir)
    users_path.mkdir(parents=True, exist_ok=True)
    profiles = []
    for directory in users_path.iterdir():
        if not directory.is_dir() or directory.name.startswith("."):
            continue
        display_name = directory.name
        display_file = directory / "display_name.txt"
        try:
            candidate = display_file.read_text(encoding="utf-8").strip()
            if candidate:
                display_name = candidate.splitlines()[0].strip()
        except (OSError, UnicodeError):
            pass
        profiles.append(
            Profile(
                username=directory.name,
                display_name=display_name,
                directory=directory,
                icon_path=directory / "icon.png",
            )
        )
    return sorted(profiles, key=lambda profile: (profile.display_name.casefold(), profile.username.casefold()))


class LogonScreen(tk.Frame):
    CARD_WIDTH = 210
    CARD_HEIGHT = 270
    SCROLL_ANIMATION_MS = 220
    ANIMATION_FRAME_MS = 16

    def __init__(self, app, selected_username: Optional[str] = None) -> None:
        super().__init__(app.root, bg=BACKGROUND)
        self.app = app
        self.profiles = discover_profiles(app.users_dir)
        self.items = [*self.profiles, None]  # None is the Add user tile.
        self.selected_index = 0
        if selected_username:
            for index, profile in enumerate(self.profiles):
                if profile.username == selected_username:
                    self.selected_index = index
                    break
        self.cards = []
        self.images = []
        self.left_spacer = None
        self.right_spacer = None
        self._resize_after_id = None
        self._scroll_after_id = None
        self._build()
        self.bind("<Configure>", self._on_resize)
        self.after_idle(self._build_cards)

    def _build(self) -> None:
        header = tk.Frame(self, bg=BACKGROUND)
        header.pack(fill="x", padx=64, pady=(44, 10))
        tk.Label(
            header,
            text="SDBOX",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 20, "bold"),
        ).pack(side="left")
        tk.Label(
            header,
            text="WHO'S PLAYING?",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 13, "bold"),
        ).pack(side="right")

        tk.Label(
            self,
            text="Choose your profile",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 38, "bold"),
        ).pack(pady=(8, 5))
        tk.Label(
            self,
            text="Your games, saves, and settings are waiting.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 15),
        ).pack(pady=(0, 22))

        self.card_area = tk.Canvas(
            self,
            bg=BACKGROUND,
            highlightthickness=0,
            borderwidth=0,
        )
        self.card_area.pack(expand=True, fill="both", padx=45)
        self.card_grid = tk.Frame(self.card_area, bg=BACKGROUND)
        self.card_window = self.card_area.create_window(
            (0, 0), window=self.card_grid, anchor="nw"
        )
        self.card_grid.bind("<Configure>", self._update_scroll_region)

        self.status_label = tk.Label(
            self,
            text="",
            bg=BACKGROUND,
            fg=WARNING,
            font=("Segoe UI", 12, "bold"),
        )
        self.status_label.pack(pady=(2, 4))
        tk.Label(
            self,
            text="D-pad / left stick: move    A: select    Keyboard: arrows + Enter",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(pady=(0, 32))

    def _on_resize(self, _event=None) -> None:
        if self._resize_after_id is not None:
            self.after_cancel(self._resize_after_id)
        self._resize_after_id = self.after(80, self._resize_carousel)

    def _update_scroll_region(self, _event=None) -> None:
        self.card_area.configure(scrollregion=self.card_area.bbox("all"))

    def _placeholder_image(self):
        encoded = base64.b64encode(default_icon_png(160)).decode("ascii")
        image = tk.PhotoImage(data=encoded)
        return image

    def _load_icon(self, profile: Profile):
        try:
            image = tk.PhotoImage(file=str(profile.icon_path))
            factor = max(1, max(image.width(), image.height()) // 150)
            if factor > 1:
                image = image.subsample(factor, factor)
            return image
        except (OSError, tk.TclError):
            return self._placeholder_image()

    def _make_card(self, index: int, item) -> tk.Frame:
        selected = index == self.selected_index
        card = tk.Frame(
            self.card_grid,
            width=self.CARD_WIDTH,
            height=self.CARD_HEIGHT,
            bg=PANEL_ALT if selected else PANEL,
            highlightbackground=ACCENT if selected else PANEL,
            highlightthickness=4 if selected else 2,
            cursor="hand2",
        )
        card.grid_propagate(False)

        if item is None:
            icon = tk.Label(
                card,
                text="+",
                bg=PANEL_ALT if selected else PANEL,
                fg=ACCENT,
                font=("Segoe UI", 80, "normal"),
            )
            icon.pack(expand=True, pady=(12, 0))
            name = "Add user"
            subtitle = "Create a profile"
        else:
            image = self._load_icon(item)
            self.images.append(image)
            icon = tk.Label(
                card,
                image=image,
                bg=PANEL_ALT if selected else PANEL,
            )
            icon.pack(expand=True, pady=(18, 4))
            name = item.display_name
            subtitle = f"@{item.username}"

        name_label = tk.Label(
            card,
            text=name,
            bg=PANEL_ALT if selected else PANEL,
            fg=TEXT,
            font=("Segoe UI", 15, "bold"),
            wraplength=self.CARD_WIDTH - 24,
        )
        name_label.pack(pady=(0, 2))
        subtitle_label = tk.Label(
            card,
            text=subtitle,
            bg=PANEL_ALT if selected else PANEL,
            fg=MUTED,
            font=("Segoe UI", 10),
        )
        subtitle_label.pack(pady=(0, 16))

        for widget in (card, icon, name_label, subtitle_label):
            widget.bind("<Button-1>", lambda _event, i=index: self._select_with_mouse(i))
        return card

    def _select_with_mouse(self, index: int) -> None:
        if index == self.selected_index:
            self._activate()
        else:
            self._select_index(index)

    def _build_cards(self) -> None:
        """Create the carousel once; selection changes never rebuild it."""
        if self.cards:
            self._resize_carousel()
            return

        self.left_spacer = tk.Frame(self.card_grid, bg=BACKGROUND, width=1)
        self.left_spacer.grid(row=0, column=0)
        for index, item in enumerate(self.items):
            card = self._make_card(index, item)
            card.grid(row=0, column=index + 1, padx=14, pady=10)
            self.cards.append(card)

        self.right_spacer = tk.Frame(self.card_grid, bg=BACKGROUND, width=1)
        self.right_spacer.grid(row=0, column=len(self.items) + 1)
        self._resize_carousel()

    def _resize_carousel(self) -> None:
        self._resize_after_id = None
        if not self.cards:
            return

        viewport_width = max(1, self.card_area.winfo_width())
        viewport_height = max(1, self.card_area.winfo_height())
        side_space = max(0, (viewport_width - self.CARD_WIDTH) // 2 - 14)
        self.left_spacer.configure(width=side_space, height=1)
        self.right_spacer.configure(width=side_space, height=1)
        carousel_y = max(0, (viewport_height - self.CARD_HEIGHT - 20) // 2)
        self.card_area.coords(self.card_window, 0, carousel_y)
        self.card_grid.update_idletasks()
        self._update_scroll_region()
        self._center_selected(animate=False)

    def _center_selected(self, animate: bool = True) -> None:
        """Place the selected card in the horizontal center of the viewport."""
        if not self.cards:
            return

        self.card_grid.update_idletasks()
        selected = self.cards[self.selected_index]
        viewport_width = max(1, self.card_area.winfo_width())
        scroll_region = self.card_area.bbox("all")
        if scroll_region is None:
            return
        region_left, _top, region_right, _bottom = scroll_region
        region_width = max(1, region_right - region_left)
        selected_center = selected.winfo_x() + selected.winfo_width() / 2
        target_left = selected_center - viewport_width / 2
        fraction = (target_left - region_left) / region_width
        target_fraction = max(0.0, min(1.0, fraction))
        if animate:
            self._animate_scroll_to(target_fraction)
        else:
            self._cancel_scroll_animation()
            self.card_area.xview_moveto(target_fraction)

    def _cancel_scroll_animation(self) -> None:
        if self._scroll_after_id is not None:
            try:
                self.after_cancel(self._scroll_after_id)
            except tk.TclError:
                pass
            self._scroll_after_id = None

    def _animate_scroll_to(self, target_fraction: float) -> None:
        """Smoothly retarget the carousel without queueing old animations."""
        self._cancel_scroll_animation()
        start_fraction = self.card_area.xview()[0]
        distance = target_fraction - start_fraction
        if abs(distance) < 0.0001:
            self.card_area.xview_moveto(target_fraction)
            return

        started_at = time.monotonic()
        duration = self.SCROLL_ANIMATION_MS / 1000.0

        def animate_frame() -> None:
            elapsed = time.monotonic() - started_at
            progress = min(1.0, elapsed / duration)
            # Cubic ease-in-out gives movement a gentle start and finish.
            if progress < 0.5:
                eased = 4 * progress * progress * progress
            else:
                eased = 1 - ((-2 * progress + 2) ** 3) / 2
            self.card_area.xview_moveto(start_fraction + distance * eased)

            if progress < 1.0:
                self._scroll_after_id = self.after(
                    self.ANIMATION_FRAME_MS, animate_frame
                )
            else:
                self.card_area.xview_moveto(target_fraction)
                self._scroll_after_id = None

        animate_frame()

    def _set_card_selected(self, index: int, selected: bool) -> None:
        card = self.cards[index]
        background = PANEL_ALT if selected else PANEL
        card.configure(
            bg=background,
            highlightbackground=ACCENT if selected else PANEL,
            highlightthickness=4 if selected else 2,
        )
        for child in card.winfo_children():
            child.configure(bg=background)

    def _select_index(self, index: int) -> None:
        if not self.items or index == self.selected_index:
            return
        old_index = self.selected_index
        self.selected_index = index % len(self.items)
        self._set_card_selected(old_index, False)
        self._set_card_selected(self.selected_index, True)
        self.status_label.configure(text="")
        self._center_selected(animate=True)

    def _move(self, offset: int) -> None:
        if self.items:
            self._select_index((self.selected_index + offset) % len(self.items))

    def _activate(self) -> None:
        selected = self.items[self.selected_index]
        if selected is None:
            self.app.show_add_user()
        else:
            self.app.launch_profile(selected)

    def handle_action(self, action: str) -> None:
        if action in {"left", "up"}:
            self._move(-1)
        elif action in {"right", "down"}:
            self._move(1)
        elif action == "accept":
            self._activate()

    def handle_key(self, event) -> str:
        mapping = {
            "Left": "left",
            "Right": "right",
            "Up": "up",
            "Down": "down",
            "Return": "accept",
            "KP_Enter": "accept",
        }
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
            return "break"
        return ""

    def destroy(self) -> None:
        self._cancel_scroll_animation()
        if self._resize_after_id is not None:
            try:
                self.after_cancel(self._resize_after_id)
            except tk.TclError:
                pass
            self._resize_after_id = None
        super().destroy()


class LogonApp:
    def __init__(self, root: tk.Tk, users_dir: Path = USERS_DIR) -> None:
        self.root = root
        self.users_dir = Path(users_dir)
        self.active_screen = None
        self.snail_code = None
        self.controller = create_controller()
        self.navigator = ControllerNavigator(root, self.controller, self._handle_action)

        root.title("SDBOX · Sign in")
        root.configure(bg=BACKGROUND)
        root.attributes("-fullscreen", True)
        root.bind("<KeyPress>", self._handle_key)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.show_logon()
        self.navigator.start()

    def _replace_screen(self, screen) -> None:
        if self.active_screen is not None:
            self.active_screen.destroy()
        self.active_screen = screen
        self.active_screen.pack(expand=True, fill="both")

    def show_logon(self, selected_username: Optional[str] = None) -> None:
        self._replace_screen(LogonScreen(self, selected_username))

    def show_add_user(self) -> None:
        screen = AddUserScreen(
            self.root,
            on_complete=self._user_created,
            on_cancel=self.show_logon,
            users_dir=self.users_dir,
        )
        self._replace_screen(screen)

    def _user_created(self, path: Path) -> None:
        self.show_logon(selected_username=path.name)

    def _handle_action(self, action: str) -> None:
        if self.active_screen is not None:
            self.active_screen.handle_action(action)

    def launch_snail_easter_egg(self):
        subprocess.Popen([sys.executable, os.path.join(os.path.dirname(__file__), "easter_egg", "easter_egg.py")], cwd=os.path.join(os.path.dirname(__file__), "easter_egg"))

    def _handle_key(self, event):
        # Only listen for the SNAIL Easter egg on the profile chooser.
        if isinstance(self.active_screen, LogonScreen):
            char = event.char or ""
    
            if char.isprintable():
                self.snail_code = (self.snail_code or "") + char.upper()
    
                # Only keep the last 5 characters.
                self.snail_code = self.snail_code[-5:]
    
                if self.snail_code == "SNAIL":
                    self.snail_code = ""
                    self.launch_snail_easter_egg()
                    return "break"
    
        if self.active_screen is not None:
            return self.active_screen.handle_key(event)
    
        return ""

    def launch_profile(self, profile: Profile) -> None:
        os.environ["SDBOX_USERNAME"] = str(profile.username)
        os.environ["SDBOX_USER_DIR"] = str(profile.directory)
        os.environ["SDBOX_USER_DISPLAY_NAME"] = str(profile.display_name)
        os.environ["SDBOX_USER_ICON"] = str(profile.icon_path)
        os.environ["SDBOX_USER_APPDATA_DIR"] = str(os.path.join(profile.directory, "AppData"))
        if not DASHBOARD_PATH.is_file():
            self.active_screen.status_label.configure(
                text="dashboard.py has not been added yet. Your profile selection is ready."
            )
            return

        child_environment = os.environ.copy()
        subprocess.Popen(
            [sys.executable, str(DASHBOARD_PATH)],
            cwd=str(PROJECT_ROOT),
            env=child_environment,
        )
        self.close()

    def close(self) -> None:
        self.navigator.stop()
        stop_controller(self.controller)
        self.root.destroy()


def main() -> None:
    root = tk.Tk()
    LogonApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
