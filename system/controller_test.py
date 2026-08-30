"""Fullscreen controller button, stick, trigger, and rumble diagnostics."""

import tkinter as tk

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


def controller_value(controller, name, default=False):
    try:
        return getattr(controller, name)
    except Exception:
        return default


class ControllerTestScreen(tk.Frame):
    BUTTONS = [
        ("A", "A"),
        ("B", "B"),
        ("X", "X"),
        ("Y", "Y"),
        ("LB", "LB"),
        ("RB", "RB"),
        ("L Stick", "LS_pressed"),
        ("R Stick", "RS_pressed"),
        ("Start", "START"),
        ("Select", "SELECT"),
        ("Guide", "GUIDE"),
        ("D-pad ↑", "DPAD_UP"),
        ("D-pad ↓", "DPAD_DOWN"),
        ("D-pad ←", "DPAD_LEFT"),
        ("D-pad →", "DPAD_RIGHT"),
    ]

    def __init__(self, master, controller, on_exit):
        super().__init__(master, bg=BACKGROUND)
        self.controller = controller
        self.on_exit = on_exit
        self.mode = "menu"
        self.selected_index = 0
        self.menu_cards = []
        self.button_indicators = {}
        self.update_after_id = None
        self.left_motor = 0.0
        self.right_motor = 0.0
        self.rumble_enabled = False
        self._show_menu()

    def _clear(self):
        if self.update_after_id is not None:
            try:
                self.after_cancel(self.update_after_id)
            except tk.TclError:
                pass
            self.update_after_id = None
        for child in self.winfo_children():
            child.destroy()

    def _header(self, title, subtitle):
        header = tk.Frame(self, bg=BACKGROUND)
        header.pack(fill="x", padx=64, pady=(40, 12))
        tk.Label(
            header,
            text="CONTROLLER LAB",
            bg=BACKGROUND,
            fg=ACCENT,
            font=("Segoe UI", 17, "bold"),
        ).pack(side="left")
        self.connection_label = tk.Label(
            header,
            bg=BACKGROUND,
            fg=ACCENT if controller_value(self.controller, "connected") else WARNING,
            font=("Segoe UI", 12, "bold"),
        )
        self.connection_label.pack(side="right")
        tk.Label(
            self,
            text=title,
            bg=BACKGROUND,
            fg=TEXT,
            font=("Segoe UI", 34, "bold"),
        ).pack(pady=(4, 2))
        tk.Label(
            self,
            text=subtitle,
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 13),
        ).pack(pady=(0, 20))
        self._update_connection_label()

    def _update_connection_label(self):
        if not hasattr(self, "connection_label"):
            return
        connected = bool(controller_value(self.controller, "connected"))
        self.connection_label.configure(
            text="● Controller connected" if connected else "○ Waiting for controller",
            fg=ACCENT if connected else WARNING,
        )

    def _show_menu(self):
        self._stop_rumble()
        self._clear()
        self.mode = "menu"
        self.selected_index = 0
        self.menu_cards = []
        self._header(
            "Test your controller",
            "Check every input, then verify both vibration motors.",
        )
        area = tk.Frame(self, bg=BACKGROUND)
        area.pack(expand=True)
        options = [
            ("Button test", "Buttons, triggers, D-pad, and sticks"),
            ("Rumble test", "Adjust and pulse the left and right motors"),
            ("Back", "Return to Settings"),
        ]
        for index, (title, subtitle) in enumerate(options):
            selected = index == self.selected_index
            card = tk.Frame(
                area,
                width=270,
                height=190,
                bg=PANEL_ALT if selected else PANEL,
                highlightbackground=ACCENT if selected else PANEL,
                highlightthickness=4 if selected else 2,
                cursor="hand2",
            )
            card.grid(row=0, column=index, padx=14)
            card.grid_propagate(False)
            title_label = tk.Label(
                card,
                text=title,
                bg=PANEL_ALT if selected else PANEL,
                fg=TEXT,
                font=("Segoe UI", 18, "bold"),
            )
            title_label.pack(expand=True, pady=(34, 5))
            subtitle_label = tk.Label(
                card,
                text=subtitle,
                bg=PANEL_ALT if selected else PANEL,
                fg=MUTED,
                font=("Segoe UI", 10),
                wraplength=225,
            )
            subtitle_label.pack(pady=(0, 30))
            for widget in (card, title_label, subtitle_label):
                widget.bind("<Button-1>", lambda _event, i=index: self._menu_click(i))
            self.menu_cards.append(card)
        tk.Label(
            self,
            text="Left/Right: choose    A: open    B: back",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(pady=(0, 34))
        self._schedule_update()

    def _menu_click(self, index):
        if index == self.selected_index:
            self._activate_menu()
        else:
            self._select_menu(index)

    def _select_menu(self, index):
        old = self.selected_index
        self.selected_index = index % len(self.menu_cards)
        for card_index in {old, self.selected_index}:
            selected = card_index == self.selected_index
            background = PANEL_ALT if selected else PANEL
            card = self.menu_cards[card_index]
            card.configure(
                bg=background,
                highlightbackground=ACCENT if selected else PANEL,
                highlightthickness=4 if selected else 2,
            )
            for child in card.winfo_children():
                child.configure(bg=background)

    def _activate_menu(self):
        if self.selected_index == 0:
            self._show_button_test()
        elif self.selected_index == 1:
            self._show_rumble_test()
        else:
            self.on_exit()

    def _show_button_test(self):
        self._clear()
        self.mode = "buttons"
        self.button_indicators = {}
        self._header(
            "Button test",
            "Pressed inputs glow green. Press Start + Select or Escape to return.",
        )

        body = tk.Frame(self, bg=BACKGROUND)
        body.pack(expand=True, fill="both", padx=58, pady=(0, 22))
        button_panel = tk.Frame(body, bg=BACKGROUND)
        button_panel.pack(side="left", expand=True, fill="both")
        for index, (label, attribute) in enumerate(self.BUTTONS):
            indicator = tk.Label(
                button_panel,
                text=label,
                width=13,
                height=2,
                bg=PANEL,
                fg=TEXT,
                font=("Segoe UI", 11, "bold"),
                highlightthickness=2,
                highlightbackground=PANEL_ALT,
            )
            indicator.grid(row=index // 3, column=index % 3, padx=5, pady=5, sticky="nsew")
            self.button_indicators[attribute] = indicator
        for column in range(3):
            button_panel.grid_columnconfigure(column, weight=1)

        analog_panel = tk.Frame(
            body,
            width=440,
            bg=PANEL,
            highlightbackground=PANEL_ALT,
            highlightthickness=2,
        )
        analog_panel.pack(side="right", fill="both", padx=(20, 0))
        analog_panel.pack_propagate(False)
        self.analog_text = tk.Label(
            analog_panel,
            bg=PANEL,
            fg=TEXT,
            justify="left",
            font=("Consolas", 13),
        )
        self.analog_text.pack(pady=(20, 8))
        self.stick_canvas = tk.Canvas(
            analog_panel,
            width=400,
            height=250,
            bg=PANEL,
            highlightthickness=0,
        )
        self.stick_canvas.pack(expand=True)
        self._schedule_update()

    @staticmethod
    def _stick_value(controller, stick_name, axis):
        try:
            return max(-1.0, min(1.0, float(getattr(getattr(controller, stick_name), axis))))
        except Exception:
            return 0.0

    def _draw_sticks(self, ls_x, ls_y, rs_x, rs_y):
        canvas = self.stick_canvas
        canvas.delete("all")
        for center_x, center_y, title, x, y in (
            (110, 125, "LEFT STICK", ls_x, ls_y),
            (290, 125, "RIGHT STICK", rs_x, rs_y),
        ):
            radius = 68
            canvas.create_oval(
                center_x - radius,
                center_y - radius,
                center_x + radius,
                center_y + radius,
                outline=PANEL_ALT,
                width=3,
            )
            canvas.create_line(center_x - radius, center_y, center_x + radius, center_y, fill=MUTED)
            canvas.create_line(center_x, center_y - radius, center_x, center_y + radius, fill=MUTED)
            dot_x = center_x + x * (radius - 8)
            dot_y = center_y - y * (radius - 8)
            canvas.create_oval(dot_x - 8, dot_y - 8, dot_x + 8, dot_y + 8, fill=ACCENT, outline="")
            canvas.create_text(center_x, 24, text=title, fill=MUTED, font=("Segoe UI", 10, "bold"))

    def _show_rumble_test(self):
        self._clear()
        self.mode = "rumble"
        self.left_motor = 0.0
        self.right_motor = 0.0
        self.rumble_enabled = False
        self._stop_rumble()
        self._header(
            "Rumble test",
            "Triggers increase motor strength; bumpers decrease it.",
        )
        body = tk.Frame(self, bg=BACKGROUND)
        body.pack(expand=True)
        self.motor_panels = []
        self.motor_bars = []
        self.motor_values = []
        motor_info = (
            ("Left motor", "LT increase  ·  LB decrease"),
            ("Right motor", "RT increase  ·  RB decrease"),
        )
        for index, (title, controls) in enumerate(motor_info):
            panel = tk.Frame(
                body,
                width=360,
                height=260,
                bg=PANEL,
                highlightbackground=PANEL_ALT,
                highlightthickness=2,
            )
            panel.grid(row=0, column=index, padx=18)
            panel.grid_propagate(False)
            tk.Label(
                panel,
                text=title,
                bg=PANEL,
                fg=TEXT,
                font=("Segoe UI", 21, "bold"),
            ).pack(pady=(38, 18))
            bar = tk.Canvas(panel, width=280, height=28, bg=BACKGROUND, highlightthickness=0)
            bar.pack()
            value = tk.Label(
                panel,
                bg=PANEL,
                fg=ACCENT,
                font=("Segoe UI", 20, "bold"),
            )
            value.pack(pady=(15, 5))
            tk.Label(
                panel,
                text=controls,
                bg=PANEL,
                fg=MUTED,
                font=("Segoe UI", 10, "bold"),
            ).pack()
            self.motor_panels.append(panel)
            self.motor_bars.append(bar)
            self.motor_values.append(value)
        self.rumble_status = tk.Label(
            self,
            text="Rumble output is off. Press A to turn it on.",
            bg=BACKGROUND,
            fg=WARNING,
            font=("Segoe UI", 12, "bold"),
        )
        self.rumble_status.pack(pady=12)
        tk.Label(
            self,
            text="LT/RT: increase    LB/RB: decrease    A: toggle rumble    X: stop    B/Start: back",
            bg=BACKGROUND,
            fg=MUTED,
            font=("Segoe UI", 11),
        ).pack(pady=(0, 34))
        self._render_rumble()
        self._schedule_update()

    def _render_rumble(self):
        values = (self.left_motor, self.right_motor)
        for index, value in enumerate(values):
            panel = self.motor_panels[index]
            panel.configure(
                bg=PANEL,
                highlightbackground=PANEL_ALT,
                highlightthickness=2,
            )
            for child in panel.winfo_children():
                if child is not self.motor_bars[index]:
                    child.configure(bg=PANEL)
            bar = self.motor_bars[index]
            bar.delete("all")
            bar.create_rectangle(0, 0, 280, 28, fill=BACKGROUND, outline="")
            bar.create_rectangle(0, 0, 280 * value, 28, fill=ACCENT, outline="")
            self.motor_values[index].configure(text=f"{round(value * 100)}%")

    def _update_rumble_controls(self):
        """Apply the classic trigger-up / bumper-down motor mapping."""
        left_trigger = float(controller_value(self.controller, "LT", 0.0) or 0.0)
        right_trigger = float(controller_value(self.controller, "RT", 0.0) or 0.0)
        left_bumper = bool(controller_value(self.controller, "LB"))
        right_bumper = bool(controller_value(self.controller, "RB"))

        old_left = self.left_motor
        old_right = self.right_motor
        if left_trigger > 0.05:
            self.left_motor = min(1.0, self.left_motor + 0.025 * left_trigger)
        if right_trigger > 0.05:
            self.right_motor = min(1.0, self.right_motor + 0.025 * right_trigger)
        if left_bumper:
            self.left_motor = max(0.0, self.left_motor - 0.025)
        if right_bumper:
            self.right_motor = max(0.0, self.right_motor - 0.025)

        if self.left_motor == old_left and self.right_motor == old_right:
            return
        self._render_rumble()
        if not self.rumble_enabled:
            self.rumble_status.configure(text="Rumble output is off. Press A to turn it on.")
            return
        if not bool(controller_value(self.controller, "connected")):
            self.rumble_status.configure(text="Connect a controller to test vibration.")
            return
        try:
            self.controller.set_vibration(
                self.left_motor,
                self.right_motor,
                duration=0,
            )
            self.rumble_status.configure(text="Rumble output is on. Press A to turn it off.")
        except Exception as exc:
            self.rumble_status.configure(text="Rumble failed: " + str(exc))

    def _toggle_rumble(self):
        if self.rumble_enabled:
            self._stop_rumble()
            self.rumble_status.configure(text="Rumble output is off. Press A to turn it on.")
            return
        if not bool(controller_value(self.controller, "connected")):
            self.rumble_status.configure(text="Connect a controller to test vibration.")
            return
        self.rumble_enabled = True
        try:
            self.controller.set_vibration(self.left_motor, self.right_motor, duration=0)
            self.rumble_status.configure(text="Rumble output is on. Press A to turn it off.")
        except Exception as exc:
            self.rumble_enabled = False
            self.rumble_status.configure(text="Rumble failed: " + str(exc))

    def _stop_rumble(self):
        self.rumble_enabled = False
        try:
            self.controller.set_vibration(0.0, 0.0, duration=0)
        except Exception:
            pass

    def _schedule_update(self):
        self.update_after_id = self.after(40, self._update_live)

    def _update_live(self):
        self.update_after_id = None
        self._update_connection_label()
        if self.mode == "buttons":
            for attribute, indicator in self.button_indicators.items():
                pressed = bool(controller_value(self.controller, attribute))
                indicator.configure(
                    bg=ACCENT_DARK if pressed else PANEL,
                    highlightbackground=ACCENT if pressed else PANEL_ALT,
                )
            left_trigger = float(controller_value(self.controller, "LT", 0.0) or 0.0)
            right_trigger = float(controller_value(self.controller, "RT", 0.0) or 0.0)
            ls_x = self._stick_value(self.controller, "LS", "x")
            ls_y = self._stick_value(self.controller, "LS", "y")
            rs_x = self._stick_value(self.controller, "RS", "x")
            rs_y = self._stick_value(self.controller, "RS", "y")
            self.analog_text.configure(
                text=(
                    f"LT  {left_trigger: .3f}     RT  {right_trigger: .3f}\n"
                    f"LS  {ls_x: .3f}, {ls_y: .3f}\n"
                    f"RS  {rs_x: .3f}, {rs_y: .3f}"
                )
            )
            self._draw_sticks(ls_x, ls_y, rs_x, rs_y)
        elif self.mode == "rumble":
            self._update_rumble_controls()
        self._schedule_update()

    def handle_action(self, action):
        if self.mode == "menu":
            if action in {"left", "up"}:
                self._select_menu(self.selected_index - 1)
            elif action in {"right", "down"}:
                self._select_menu(self.selected_index + 1)
            elif action == "accept":
                self._activate_menu()
            elif action in {"back", "menu"}:
                self.on_exit()
        elif self.mode == "buttons":
            if action == "menu_combo":
                self._show_menu()
        elif self.mode == "rumble":
            if action == "accept":
                self._toggle_rumble()
            elif action == "erase":
                self._stop_rumble()
                self.rumble_status.configure(text="Rumble output stopped.")
            elif action in {"back", "menu"}:
                self._show_menu()

    def handle_key(self, event):
        mapping = {
            "Left": "left",
            "Right": "right",
            "Up": "up",
            "Down": "down",
            "Return": "accept",
            "KP_Enter": "accept",
            "BackSpace": "back",
            "Escape": "menu",
            "x": "erase",
            "X": "erase",
        }
        action = mapping.get(event.keysym)
        if action:
            self.handle_action(action)
            return "break"
        return ""

    def destroy(self):
        self._stop_rumble()
        self._clear()
        super().destroy()


def main():
    root = tk.Tk()
    root.title("SDBOX · Controller test")
    root.configure(bg=BACKGROUND)
    root.attributes("-fullscreen", True)
    controller = create_controller()

    def close():
        navigator.stop()
        stop_controller(controller)
        root.destroy()

    screen = ControllerTestScreen(root, controller, close)
    screen.pack(expand=True, fill="both")
    root.bind("<KeyPress>", screen.handle_key)
    root.protocol("WM_DELETE_WINDOW", close)
    navigator = ControllerNavigator(root, controller, screen.handle_action)
    navigator.start()
    root.mainloop()


if __name__ == "__main__":
    main()
