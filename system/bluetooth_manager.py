"""Fullscreen SDBOX Bluetooth manager with generic-controller navigation."""

import os
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path


SYSTEM_DIR = Path(__file__).resolve().parent
PROJECT_ROOT = SYSTEM_DIR.parent

module_imports = os.environ.get("SDBOX_MODULE_IMPORTS_PYTHON")
if not module_imports:
    candidate = PROJECT_ROOT.parent / "SDPython" / "module_imports" / "python"
    if candidate.is_dir():
        module_imports = str(candidate)
        os.environ["SDBOX_MODULE_IMPORTS_PYTHON"] = module_imports
if module_imports and module_imports not in sys.path:
    sys.path.insert(0, module_imports)

from sdlibs.bluetooth.generic import BluetoothManager

try:
    from .controller_ui import ControllerNavigator, create_controller, stop_controller
except ImportError:
    from controller_ui import ControllerNavigator, create_controller, stop_controller


BACKGROUND = "#08131f"
PANEL = "#102439"
PANEL_ALT = "#17324b"
TEXT = "#f4f8fb"
MUTED = "#9eb1c3"
ACCENT = "#22d3a6"
ACCENT_DARK = "#0d8f73"
WARNING = "#ffcc66"
ERROR = "#ff7b72"


class MenuItem:
    def __init__(self, title, subtitle, badge, callback, danger=False):
        self.title = title
        self.subtitle = subtitle
        self.badge = badge
        self.callback = callback
        self.danger = danger


class BluetoothUI:
    """Console-style Bluetooth UI backed by sdlibs.bluetooth.generic."""

    def __init__(self, root, bluetooth=None, controller=None, on_close=None):
        self.root = root
        self.on_close = on_close
        self.events = queue.Queue()
        self.bluetooth = bluetooth
        self.backend_error = None

        self.owns_controller = controller is None
        self.controller = controller if controller is not None else create_controller()
        self.navigator = ControllerNavigator(root, self.controller, self.handle_action)
        self.closed = False
        self.busy = False
        self.section = "paired"
        self.screen = "library"
        self.devices = []
        self.selected_device = None
        self.items = []
        self.rows = []
        self.selected_index = 0

        root.title("SDBOX · Bluetooth")
        root.configure(bg=BACKGROUND)
        root.attributes("-fullscreen", True)
        root.bind("<KeyPress>", self.handle_key)
        root.protocol("WM_DELETE_WINDOW", self.close)

        self._build_shell()
        self._render_library()
        self.navigator.start()
        self.root.after(50, self._process_events)
        self.root.after(250, self._update_controller_status)
        if self.bluetooth is None:
            self.initialize_backend()
        else:
            self.load_paired_devices()

    def _build_shell(self):
        header = tk.Frame(self.root, bg=BACKGROUND)
        header.pack(fill="x", padx=58, pady=(34, 6))
        tk.Label(
            header,
            text="SDBOX DEVICES",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 18, "bold"),
        ).pack(side="left")
        self.controller_label = tk.Label(
            header,
            text="",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11, "bold"),
        )
        self.controller_label.pack(side="right")

        tk.Label(
            self.root,
            text="Bluetooth",
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 35, "bold"),
        ).pack(pady=(4, 3))
        self.subtitle_label = tk.Label(
            self.root,
            text="Pair and manage wireless controllers, headsets, and accessories.",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 13),
        )
        self.subtitle_label.pack(pady=(0, 12))

        self.tab_bar = tk.Frame(self.root, bg=BACKGROUND)
        self.tab_bar.pack(fill="x", padx=58, pady=(2, 10))
        self.tab_labels = []
        for index, title in enumerate(("Paired devices", "Add a device")):
            label = tk.Label(
                self.tab_bar,
                text=title,
                bg=BACKGROUND,
                fg=MUTED,
                font=("Segoe UI", 14, "bold"),
                padx=20,
                pady=9,
                cursor="hand2",
            )
            label.pack(side="left")
            label.bind("<Button-1>", lambda _event, i=index: self.switch_section(i))
            self.tab_labels.append(label)

        self.page_title = tk.Label(
            self.root,
            text="",
            bg=BACKGROUND,
            fg=TEXT,
            anchor="w",
            font=("Segoe UI", 22, "bold"),
        )
        self.page_title.pack(fill="x", padx=66, pady=(0, 7))

        list_panel = tk.Frame(
            self.root,
            bg=PANEL,
            highlightbackground=PANEL_ALT,
            highlightthickness=2,
        )
        list_panel.pack(expand=True, fill="both", padx=58, pady=(0, 8))
        self.canvas = tk.Canvas(
            list_panel,
            bg=PANEL,
            highlightthickness=0,
            borderwidth=0,
        )
        self.canvas.pack(expand=True, fill="both")
        self.row_frame = tk.Frame(self.canvas, bg=PANEL)
        self.row_window = self.canvas.create_window(
            (0, 0), window=self.row_frame, anchor="nw"
        )
        self.canvas.bind(
            "<Configure>",
            lambda event: self.canvas.itemconfigure(self.row_window, width=event.width),
        )
        self.row_frame.bind(
            "<Configure>",
            lambda _event: self.canvas.configure(scrollregion=self.canvas.bbox("all")),
        )

        self.status_label = tk.Label(
            self.root,
            text="",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11, "bold"),
        )
        self.status_label.pack(pady=(3, 3))
        tk.Label(
            self.root,
            text="Up/Down: choose    A: open    LB/RB: sections    X: refresh    B: back",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 10),
        ).pack(pady=(0, 26))

    def _update_controller_status(self):
        if self.closed:
            return
        try:
            connected = bool(self.controller.connected)
        except Exception:
            connected = False
        self.controller_label.configure(
            text="● Controller connected" if connected else "Keyboard / mouse mode",
            fg=ACCENT if connected else MUTED,
        )
        self.root.after(500, self._update_controller_status)

    def _show_status(self, message, color=MUTED):
        self.status_label.configure(text=message, fg=color)

    def _set_busy(self, busy, message=""):
        self.busy = busy
        if message:
            self._show_status(message, WARNING if busy else MUTED)

    def _set_tabs(self):
        paired_selected = self.section == "paired"
        for index, label in enumerate(self.tab_labels):
            selected = (index == 0 and paired_selected) or (index == 1 and not paired_selected)
            label.configure(
                bg=PANEL_ALT if selected else BACKGROUND,
                fg=TEXT if selected else MUTED,
            )
        if self.screen == "library":
            self.tab_bar.pack(fill="x", padx=58, pady=(2, 10), before=self.page_title)
        else:
            self.tab_bar.pack_forget()

    def switch_section(self, index):
        if self.busy:
            return
        self.section = "paired" if index % 2 == 0 else "scan"
        self.screen = "library"
        self.selected_device = None
        self.devices = []
        self._render_library()
        if self.backend_error:
            self._show_status("Bluetooth unavailable: " + self.backend_error, ERROR)
        elif self.section == "paired":
            self.load_paired_devices()
        else:
            self.scan_for_devices()

    def _render_library(self):
        self.screen = "library"
        self._set_tabs()
        if self.section == "paired":
            self.page_title.configure(text="Your devices")
            self.subtitle_label.configure(
                text="Connect, disconnect, or remove paired Bluetooth devices."
            )
            if self.devices:
                self.items = [
                    MenuItem(
                        device.name,
                        str(device.address),
                        "Connected" if device.connected else "Paired",
                        lambda item=device: self.show_device_actions(item),
                    )
                    for device in self.devices
                ]
            else:
                self.items = [
                    MenuItem(
                        "No paired devices",
                        "Choose Add a device to begin pairing.",
                        "",
                        None,
                    )
                ]
        else:
            self.page_title.configure(text="Nearby devices")
            self.subtitle_label.configure(
                text="Keep the accessory in pairing mode while SDBOX scans nearby."
            )
            if self.devices:
                self.items = [
                    MenuItem(
                        device.name,
                        str(device.address),
                        "Ready to pair",
                        lambda item=device: self.pair_device(item),
                    )
                    for device in self.devices
                ]
            else:
                self.items = [
                    MenuItem(
                        "No new devices found",
                        "Press X to scan again.",
                        "",
                        None,
                    )
                ]
        self.selected_index = 0
        self._rebuild_rows()

    def show_device_actions(self, device):
        if self.busy:
            return
        self.screen = "device"
        self.selected_device = device
        self._set_tabs()
        self.page_title.configure(text=device.name)
        self.subtitle_label.configure(text=str(device.address))
        if device.connected:
            connection_item = MenuItem(
                "Disconnect",
                "Stop the active Bluetooth connection.",
                "Connected",
                lambda: self.run_device_operation("disconnect", device),
            )
        else:
            connection_item = MenuItem(
                "Connect",
                "Start a Bluetooth connection to this device.",
                "Paired",
                lambda: self.run_device_operation("connect", device),
            )
        self.items = [
            connection_item,
            MenuItem(
                "Unpair device",
                "Remove it from this SDBOX console.",
                "",
                lambda: self.show_unpair_confirmation(device),
                danger=True,
            ),
            MenuItem("Back", "Return to paired devices.", "", self.back),
        ]
        self.selected_index = 0
        self._rebuild_rows()

    def show_unpair_confirmation(self, device):
        self.screen = "confirm"
        self.selected_device = device
        self._set_tabs()
        self.page_title.configure(text="Unpair " + device.name + "?")
        self.subtitle_label.configure(
            text="The device must be paired again before SDBOX can reconnect to it."
        )
        self.items = [
            MenuItem("Cancel", "Keep this device paired.", "", self.back),
            MenuItem(
                "Unpair",
                "Permanently remove this Bluetooth pairing.",
                "",
                lambda: self.run_device_operation("unpair", device),
                danger=True,
            ),
        ]
        self.selected_index = 0
        self._rebuild_rows()

    def _rebuild_rows(self):
        for row in self.rows:
            row.destroy()
        self.rows = []
        for index, item in enumerate(self.items):
            selected = index == self.selected_index
            background = ACCENT_DARK if selected else PANEL
            row = tk.Frame(
                self.row_frame,
                height=82,
                bg=background,
                highlightbackground=ACCENT if selected else PANEL_ALT,
                highlightthickness=2 if selected else 1,
                cursor="hand2" if item.callback else "arrow",
            )
            row.pack(fill="x", padx=8, pady=5)
            row.pack_propagate(False)
            text_area = tk.Frame(row, bg=background)
            text_area.pack(side="left", expand=True, fill="both", padx=18, pady=10)
            title = tk.Label(
                text_area,
                text=item.title,
                bg=background,
                fg=ERROR if item.danger else TEXT,
                anchor="w",
                font=("Segoe UI", 14, "bold"),
            )
            title.pack(fill="x")
            subtitle = tk.Label(
                text_area,
                text=item.subtitle,
                bg=background,
                fg=MUTED,
                anchor="w",
                font=("Segoe UI", 10),
            )
            subtitle.pack(fill="x")
            badge = tk.Label(
                row,
                text=item.badge,
                bg=background,
                fg=ACCENT if item.badge == "Connected" else MUTED,
                font=("Segoe UI", 10, "bold"),
                padx=18,
            )
            badge.pack(side="right")
            for widget in (row, text_area, title, subtitle, badge):
                widget.bind("<Button-1>", lambda _event, i=index: self._row_clicked(i))
            row._colored_children = (text_area, title, subtitle, badge)
            self.rows.append(row)
        self.row_frame.update_idletasks()
        self.canvas.configure(scrollregion=self.canvas.bbox("all"))

    def _row_clicked(self, index):
        if index == self.selected_index:
            self.activate_selected()
        else:
            self.select_index(index)

    def _style_row(self, index, selected):
        if index < 0 or index >= len(self.rows):
            return
        background = ACCENT_DARK if selected else PANEL
        row = self.rows[index]
        row.configure(
            bg=background,
            highlightbackground=ACCENT if selected else PANEL_ALT,
            highlightthickness=2 if selected else 1,
        )
        for child in row._colored_children:
            child.configure(bg=background)

    def select_index(self, index):
        if not self.items:
            return
        old_index = self.selected_index
        self.selected_index = index % len(self.items)
        self._style_row(old_index, False)
        self._style_row(self.selected_index, True)
        self._scroll_selected_into_view()

    def _scroll_selected_into_view(self):
        if not self.rows:
            return
        row = self.rows[self.selected_index]
        self.row_frame.update_idletasks()
        top = row.winfo_y()
        bottom = top + row.winfo_height()
        viewport = max(1, self.canvas.winfo_height())
        current_top = self.canvas.canvasy(0)
        content_height = max(1, self.row_frame.winfo_reqheight())
        if top < current_top:
            target = top
        elif bottom > current_top + viewport:
            target = bottom - viewport
        else:
            return
        self.canvas.yview_moveto(max(0.0, target / content_height))

    def activate_selected(self):
        if self.busy or not self.items:
            return
        callback = self.items[self.selected_index].callback
        if callback is not None:
            callback()

    def _start_worker(self, event_name, status, function):
        if self.busy or self.bluetooth is None:
            return
        self._set_busy(True, status)

        def worker():
            try:
                result = function()
                self.events.put((event_name, result))
            except Exception as exc:
                self.events.put(("error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def initialize_backend(self):
        """Construct the platform backend without blocking Tkinter startup."""
        if self.busy:
            return
        self._set_busy(True, "Starting the Bluetooth service…")

        def worker():
            try:
                self.events.put(("backend_ready", BluetoothManager()))
            except Exception as exc:
                self.events.put(("backend_error", str(exc)))

        threading.Thread(target=worker, daemon=True).start()

    def load_paired_devices(self):
        self._start_worker(
            "paired_loaded",
            "Loading paired devices…",
            self.bluetooth.paired_devices,
        )

    def scan_for_devices(self):
        self._start_worker(
            "scan_complete",
            "Scanning for nearby Bluetooth devices…",
            lambda: self.bluetooth.scan(timeout=8),
        )

    def pair_device(self, device):
        self.selected_device = device
        self._start_worker(
            "pair_complete",
            "Pairing with " + device.name + "…",
            lambda: self.bluetooth.pair(device),
        )

    def run_device_operation(self, operation, device):
        action = getattr(self.bluetooth, operation)
        present = operation[:-1] + "ing" if operation.endswith("e") else operation + "ing"
        self._start_worker(
            "operation_complete",
            present.capitalize() + " " + device.name + "…",
            lambda: action(device),
        )

    def refresh(self):
        if self.busy or self.screen != "library":
            return
        if self.section == "paired":
            self.load_paired_devices()
        else:
            self.scan_for_devices()

    def back(self):
        if self.busy:
            return
        if self.screen == "confirm":
            self.show_device_actions(self.selected_device)
        elif self.screen == "device":
            self.screen = "library"
            self.selected_device = None
            self._render_library()
        else:
            self.close()

    def _process_events(self):
        if self.closed:
            return
        try:
            while True:
                event, payload = self.events.get_nowait()
                self.busy = False
                if event == "backend_ready":
                    self.bluetooth = payload
                    self.backend_error = None
                    self._show_status("Bluetooth service ready.", ACCENT)
                    self.load_paired_devices()
                elif event == "backend_error":
                    self.bluetooth = None
                    self.backend_error = payload
                    self._render_library()
                    self._show_status("Bluetooth unavailable: " + payload, ERROR)
                elif event == "paired_loaded":
                    self.section = "paired"
                    self.screen = "library"
                    self.devices = list(payload or [])
                    self._render_library()
                    count = len(self.devices)
                    self._show_status(
                        f"{count} paired device{'' if count == 1 else 's'}.",
                        ACCENT,
                    )
                elif event == "scan_complete":
                    self.section = "scan"
                    self.screen = "library"
                    self.devices = [device for device in (payload or []) if not device.paired]
                    self._render_library()
                    count = len(self.devices)
                    self._show_status(
                        f"Found {count} new device{'' if count == 1 else 's'}.",
                        ACCENT if count else WARNING,
                    )
                elif event == "pair_complete":
                    name = self.selected_device.name if self.selected_device else "device"
                    self.section = "paired"
                    self.screen = "library"
                    self.devices = []
                    self._render_library()
                    self._show_status("Paired with " + name + ".", ACCENT)
                    self.load_paired_devices()
                elif event == "operation_complete":
                    self.section = "paired"
                    self.screen = "library"
                    self.devices = []
                    self._render_library()
                    self._show_status("Bluetooth device updated.", ACCENT)
                    self.load_paired_devices()
                elif event == "error":
                    self._show_status("Bluetooth error: " + payload, ERROR)
        except queue.Empty:
            pass
        self.root.after(50, self._process_events)

    def handle_action(self, action):
        if self.busy:
            return
        if action == "up":
            self.select_index(self.selected_index - 1)
        elif action == "down":
            self.select_index(self.selected_index + 1)
        elif action == "accept":
            self.activate_selected()
        elif action == "back":
            self.back()
        elif action == "erase":
            self.refresh()
        elif action == "tab_left" and self.screen == "library":
            self.switch_section(0)
        elif action == "tab_right" and self.screen == "library":
            self.switch_section(1)
        elif action == "left" and self.screen == "library":
            self.switch_section(0)
        elif action == "right" and self.screen == "library":
            self.switch_section(1)

    def handle_key(self, event):
        mapping = {
            "Up": "up",
            "Down": "down",
            "Left": "left",
            "Right": "right",
            "Return": "accept",
            "KP_Enter": "accept",
            "Escape": "back",
            "BackSpace": "back",
            "r": "erase",
            "R": "erase",
        }
        if event.keysym == "Tab":
            self.switch_section(0 if event.state & 1 else 1)
            return "break"
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
            return "break"
        return ""

    def close(self):
        if self.closed:
            return
        self.closed = True
        self.navigator.stop()
        if self.owns_controller:
            stop_controller(self.controller)
        self.root.destroy()
        if self.on_close is not None:
            self.on_close()


def main():
    root = tk.Tk()
    BluetoothUI(root)
    root.mainloop()


if __name__ == "__main__":
    main()
