import sys
import os

print(os.environ["SDBOX_MODULE_IMPORTS_PYTHON"])

sys.path.append(
    os.environ["SDBOX_MODULE_IMPORTS_PYTHON"]
)

import tkinter as tk
from tkinter import ttk
import threading
import time

import sdlibs.controller.playstation.dualsense_ps5 as dualsense_ps5


# ============================================================
# Controller
# ============================================================

controller = dualsense_ps5.DualSenseController(deadzone=0)

controller.require_controller = False


# ============================================================
# Globals
# ============================================================

menu = "main"

selected_index = 0

hold_start = None
hold_required = 3

left_motor = 0.0
right_motor = 0.0

# LED color
led_r = 0
led_g = 0
led_b = 0

running = True


main_options = [
    "Buttons Test",
    "Rumble Test",
    #"LED Test",
    "Exit"
]

def update_led_color():

    global led_r
    global led_g
    global led_b

    led_r = int(led_r_scale.get())
    led_g = int(led_g_scale.get())
    led_b = int(led_b_scale.get())

    # Send RGB to the controller immediately
    try:
        controller.light.set_color(
            led_r,
            led_g,
            led_b
        )
    except Exception as e:
        print(
            f"LED update failed: {type(e).__name__}: {e}"
        )

    # Update the Tkinter preview
    hex_color = (
        f"#{led_r:02X}"
        f"{led_g:02X}"
        f"{led_b:02X}"
    )

    led_preview.configure(
        text=(
            f"RGB: ({led_r}, {led_g}, {led_b})\n"
            f"{hex_color}"
        ),
        bg=hex_color,
        fg="white"
    )

    set_display(
        f"RGB: ({led_r}, {led_g}, {led_b})\n"
        f"HEX: {hex_color}"
    )

# ============================================================
# Tkinter
# ============================================================

root = tk.Tk()

root.title("DualSense PS5 Controller Test Tool")

# Taller than the old one
root.geometry("700x1200")

root.minsize(700, 650)


frame = ttk.Frame(root)

frame.pack(
    expand=True,
    fill="both"
)


label = tk.Label(
    frame,
    text="",
    font=("Arial", 18)
)

label.pack(
    pady=15
)


info_label = tk.Label(
    frame,
    text="",
    font=("Arial", 14)
)

info_label.pack(
    pady=5
)


buttons_display = tk.Text(
    frame,
    font=("Courier", 12),
    height=28,
    width=80
)

buttons_display.pack(
    pady=10,
    padx=10,
    expand=True,
    fill="both"
)

buttons_display.configure(
    state="disabled"
)

# ============================================================
# LED Color Controls
# ============================================================

led_controls = ttk.Frame(root)

led_r_scale = tk.Scale(
    led_controls,
    from_=0,
    to=255,
    orient="horizontal",
    label="Red",
    length=500,
    command=lambda value: update_led_color()
)

led_g_scale = tk.Scale(
    led_controls,
    from_=0,
    to=255,
    orient="horizontal",
    label="Green",
    length=500,
    command=lambda value: update_led_color()
)

led_b_scale = tk.Scale(
    led_controls,
    from_=0,
    to=255,
    orient="horizontal",
    label="Blue",
    length=500,
    command=lambda value: update_led_color()
)

led_preview = tk.Label(
    led_controls,
    text="",
    width=30,
    height=3,
    relief="solid"
)

led_r_scale.pack(
    fill="x",
    padx=20
)

led_g_scale.pack(
    fill="x",
    padx=20
)

led_b_scale.pack(
    fill="x",
    padx=20
)

led_preview.pack(
    pady=15
)

# Hide LED controls until LED Test is selected
led_controls.pack_forget()

# ============================================================
# UI helpers
# ============================================================

def safe_ui(function):

    try:
        root.after(
            0,
            function
        )
    except tk.TclError:
        pass


def set_display(text):

    def update():

        try:
            buttons_display.configure(
                state="normal"
            )

            buttons_display.delete(
                "1.0",
                tk.END
            )

            buttons_display.insert(
                tk.END,
                text
            )

            buttons_display.configure(
                state="disabled"
            )

        except tk.TclError:
            pass

    safe_ui(update)


def set_label(text):

    safe_ui(
        lambda: label.config(
            text=text
        )
    )


def set_info(text):

    safe_ui(
        lambda: info_label.config(
            text=text
        )
    )


# ============================================================
# Menus
# ============================================================

def show_main_menu():

    global menu
    global selected_index
    global hold_start

    menu = "main"
    selected_index = 0
    hold_start = None

    update_main_menu()


def update_main_menu():

    text = (
        "DualSense PS5 Test Tool\n\n"
        "Use D-Pad / W / S / Up / Down\n"
        "Cross / A / Enter = Select\n"
        "Circle / B = Exit\n\n"
    )

    for i, option in enumerate(main_options):

        prefix = (
            "→ "
            if i == selected_index
            else "   "
        )

        text += prefix + option + "\n"

    set_label(text)

    set_info(
        "Press Cross / A / Enter to select"
    )


def show_buttons_menu():

    global menu

    menu = "buttons"

    set_label(
        "DualSense Buttons Test"
    )

    set_info(
        "Press buttons to test.\n"
        "Hold L2 + R2 for 3 seconds to return."
    )


def show_rumble_menu():

    global menu
    global left_motor
    global right_motor

    menu = "rumble"

    left_motor = 0.0
    right_motor = 0.0

    set_label(
        "DualSense Rumble Test"
    )

    set_info(
        "Keyboard or Controller:\n"
        "E / R2: +Right\n"
        "D / R1: -Right\n"
        "Q / L2: +Left\n"
        "A / L1: -Left\n"
        "Circle / B: Back"
    )

    set_display(
        f"Left Motor:  {left_motor:.2f}\n"
        f"Right Motor: {right_motor:.2f}"
    )

def show_led_menu():

    global menu
    global led_r
    global led_g
    global led_b

    menu = "led"

    led_r = 0
    led_g = 0
    led_b = 0

    set_label(
        "DualSense LED Test"
    )

    set_info(
        "Use the sliders to change the controller LED color.\n"
        "RGB values are sent to the controller in real time.\n"
        "Circle / B = Back"
    )

    set_display(
        "RGB: (0, 0, 0)\n"
        "HEX: #000000"
    )
    controller.led.set_brightness(2)
    led_controls.pack()

# ============================================================
# Keyboard
# ============================================================

keyboard_states = {}


def key_down(event):

    keyboard_states[
        event.keysym.lower()
    ] = True


def key_up(event):

    keyboard_states[
        event.keysym.lower()
    ] = False


root.bind(
    "<KeyPress>",
    key_down
)

root.bind(
    "<KeyRelease>",
    key_up
)


# ============================================================
# Polling
# ============================================================

def poll_inputs():

    global menu
    global selected_index
    global hold_start
    global left_motor
    global right_motor
    global running

    previous_up = False
    previous_down = False
    previous_select = False
    previous_back = False

    while running:

        time.sleep(0.01)

        # ====================================================
        # Main menu
        # ====================================================

        if menu == "main":

            up = (
                controller.DPAD_UP
                or keyboard_states.get("up", False)
                or keyboard_states.get("w", False)
            )

            down = (
                controller.DPAD_DOWN
                or keyboard_states.get("down", False)
                or keyboard_states.get("s", False)
            )

            select = (
                controller.A
                or keyboard_states.get("return", False)
                or keyboard_states.get("a", False)
            )

            back = (
                controller.B
                or keyboard_states.get("escape", False)
                or keyboard_states.get("b", False)
            )

            # Edge-trigger navigation so holding the D-pad
            # doesn't instantly scroll through everything.

            if up and not previous_up:

                selected_index = (
                    selected_index + 1
                ) % len(main_options)

                update_main_menu()

            if down and not previous_down:

                selected_index = (
                    selected_index - 1
                ) % len(main_options)

                update_main_menu()

            if select and not previous_select:

                choice = main_options[
                    selected_index
                ]

                if choice == "Buttons Test":

                    show_buttons_menu()

                elif choice == "Rumble Test":

                    show_rumble_menu()

                elif choice == "LED Test":

                    show_led_menu()

                elif choice == "Exit":

                    running = False

                    try:
                        root.after(
                            0,
                            root.destroy
                        )
                    except Exception:
                        pass

                    break

            if back and not previous_back:

                running = False

                try:
                    root.after(
                        0,
                        root.destroy
                    )
                except Exception:
                    pass

                break

            previous_up = up
            previous_down = down
            previous_select = select
            previous_back = back

        # ====================================================
        # Buttons
        # ====================================================

        elif menu == "buttons":

            status_lines = []

            # ------------------------------------------------
            # Face buttons
            # ------------------------------------------------

            status_lines.append(
                "FACE BUTTONS"
            )

            status_lines.append(
                f"{'CROSS':16}: "
                f"{'PRESSED' if controller.CROSS else 'RELEASED'}"
            )

            status_lines.append(
                f"{'CIRCLE':16}: "
                f"{'PRESSED' if controller.CIRCLE else 'RELEASED'}"
            )

            status_lines.append(
                f"{'SQUARE':16}: "
                f"{'PRESSED' if controller.SQUARE else 'RELEASED'}"
            )

            status_lines.append(
                f"{'TRIANGLE':16}: "
                f"{'PRESSED' if controller.TRIANGLE else 'RELEASED'}"
            )

            status_lines.append("")

            # ------------------------------------------------
            # Shoulders
            # ------------------------------------------------

            status_lines.append(
                "SHOULDER BUTTONS"
            )

            status_lines.append(
                f"{'L1':16}: "
                f"{'PRESSED' if controller.L1 else 'RELEASED'}"
            )

            status_lines.append(
                f"{'R1':16}: "
                f"{'PRESSED' if controller.R1 else 'RELEASED'}"
            )

            status_lines.append(
                f"{'L2 analog':16}: "
                f"{controller.L2:.20f}"
            )

            status_lines.append(
                f"{'R2 analog':16}: "
                f"{controller.R2:.20f}"
            )

            status_lines.append(
                f"{'L2 click':16}: "
                f"{'PRESSED' if controller.L2_pressed else 'RELEASED'}"
            )

            status_lines.append(
                f"{'R2 click':16}: "
                f"{'PRESSED' if controller.R2_pressed else 'RELEASED'}"
            )

            status_lines.append("")

            # ------------------------------------------------
            # Stick buttons
            # ------------------------------------------------

            status_lines.append(
                "STICK BUTTONS"
            )

            status_lines.append(
                f"{'L3':16}: "
                f"{'PRESSED' if controller.L3 else 'RELEASED'}"
            )

            status_lines.append(
                f"{'R3':16}: "
                f"{'PRESSED' if controller.R3 else 'RELEASED'}"
            )

            status_lines.append("")

            # ------------------------------------------------
            # D-pad
            # ------------------------------------------------

            status_lines.append(
                "D-PAD"
            )

            status_lines.append(
                f"{'UP':16}: "
                f"{'PRESSED' if controller.DPAD_UP else 'RELEASED'}"
            )

            status_lines.append(
                f"{'DOWN':16}: "
                f"{'PRESSED' if controller.DPAD_DOWN else 'RELEASED'}"
            )

            status_lines.append(
                f"{'LEFT':16}: "
                f"{'PRESSED' if controller.DPAD_LEFT else 'RELEASED'}"
            )

            status_lines.append(
                f"{'RIGHT':16}: "
                f"{'PRESSED' if controller.DPAD_RIGHT else 'RELEASED'}"
            )

            status_lines.append("")

            # ------------------------------------------------
            # System
            # ------------------------------------------------

            status_lines.append(
                "SYSTEM BUTTONS"
            )

            status_lines.append(
                f"{'CREATE':16}: "
                f"{'PRESSED' if controller.CREATE else 'RELEASED'}"
            )

            status_lines.append(
                f"{'OPTIONS':16}: "
                f"{'PRESSED' if controller.OPTIONS else 'RELEASED'}"
            )

            status_lines.append(
                f"{'PS':16}: "
                f"{'PRESSED' if controller.PS else 'RELEASED'}"
            )

            status_lines.append(
                f"{'TOUCHPAD':16}: "
                f"{'PRESSED' if controller.TOUCHPAD else 'RELEASED'}"
            )

            status_lines.append(
                f"{'MIC':16}: "
                f"{'PRESSED' if controller.MIC else 'RELEASED'}"
            )

            status_lines.append("")

            # ------------------------------------------------
            # Sticks
            # ------------------------------------------------

            status_lines.append(
                "ANALOG STICKS (lower than 0.1 will not count in most games)"
            )

            status_lines.append(
                f"{'LS X/Y':16}: "
                f"{controller.LS.x:+.20f}, "
                f"{controller.LS.y:+.20f}"
            )

            status_lines.append(
                f"{'RS X/Y':16}: "
                f"{controller.RS.x:+.20f}, "
                f"{controller.RS.y:+.20f}"
            )

            status_lines.append("")

            status_lines.append(
                "BATTERY"
            )

            status_lines.append(
                f"{'LEVEL':16}: "
                f"{str(int(controller.battery.level * 100))}% ({str(controller.battery.level)})"
            )

            status_lines.append(
                f"{'CHARGING':16}: "
                f"{str(controller.battery.charging)}"
            )

            status_lines.append(
                f"{'FULL':16}: "
                f"{str(controller.battery.full)}"
            )

            status_lines.append("")

            status_lines.append(
                "TOUCHPAD"
            )

            status_lines.append(
                f"{'TOUCHED':16}: "
                f"{str(controller.touchpad.touched)}"
            )

            status_lines.append(
                f"{'COORDINATES (X/Y)':16}: "
                f"{str(controller.touchpad.raw_x)}, {str(controller.touchpad.raw_y)} ({controller.touchpad.x:+.20f}, {controller.touchpad.y:+.20f}"
            )

            status_lines.append("")

            status_lines.append(
                f"Connected: {controller.connected}"
            )

            set_display(
                "\n".join(status_lines)
            )

            # ------------------------------------------------
            # Exit: hold BOTH analog triggers
            # ------------------------------------------------

            if (
                controller.L2 > 0.5
                and controller.R2 > 0.5
            ):

                if hold_start is None:

                    hold_start = time.time()

                elif (
                    time.time() - hold_start
                    >= hold_required
                ):

                    show_main_menu()

                    hold_start = None

            else:

                hold_start = None

        # ====================================================
        # Rumble
        # ====================================================

        elif menu == "rumble":

            # ------------------------------------------------
            # Right motor
            # ------------------------------------------------

            if (
                controller.R2 > 0.05
                or keyboard_states.get("e", False)
            ):

                right_motor = min(
                    1.0,
                    right_motor + 0.02
                )

            if (
                controller.R1
                or keyboard_states.get("d", False)
            ):

                right_motor = max(
                    0.0,
                    right_motor - 0.02
                )

            # ------------------------------------------------
            # Left motor
            # ------------------------------------------------

            if (
                controller.L2 > 0.05
                or keyboard_states.get("q", False)
            ):

                left_motor = min(
                    1.0,
                    left_motor + 0.02
                )

            if (
                controller.L1
                or keyboard_states.get("a", False)
            ):

                left_motor = max(
                    0.0,
                    left_motor - 0.02
                )

            # ------------------------------------------------
            # Back
            # ------------------------------------------------

            if (
                controller.B
                or keyboard_states.get("b", False)
            ):

                show_main_menu()

                continue

            # ------------------------------------------------
            # Rumble
            # ------------------------------------------------

            controller.set_vibration(
                left_motor,
                right_motor,
                duration=50
            )

            set_display(
                f"Left Motor:  "
                f"{left_motor * 100:.20f}% ({left_motor})\n"
                f"Right Motor: "
                f"{right_motor * 100:.20f}% ({right_motor})\n\n"
                f"USB DualSense rumble active"
            )

        elif menu == "led":

            if (
                controller.B
                or keyboard_states.get("b", False)
            ):
        
                controller.light.set_color(
                    0,
                    0,
                    0
                )
                led_controls.pack_forget()
        
                show_main_menu()
        
                continue


# ============================================================
# Start
# ============================================================

show_main_menu()

threading.Thread(
    target=poll_inputs,
    daemon=True
).start()


try:

    root.mainloop()

finally:

    running = False

    try:
        controller.stop()
    except Exception:
        pass

    try:
        controller.set_vibration(
            0,
            0,
            0
        )
    except Exception:
        pass