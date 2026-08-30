import sys
import os
print(os.environ["SDBOX_MODULE_IMPORTS_PYTHON"])
sys.path.append(os.environ["SDBOX_MODULE_IMPORTS_PYTHON"])
import tkinter as tk
from tkinter import ttk
import threading
import time
import sdlibs.controller.razer.serval as serval

# ------------------------------
# Initialize controller
# ------------------------------
controller = serval.RazerServalController()
controller.require_controller = False

# ------------------------------
# Globals
# ------------------------------
menu = "main"
selected_index = 0  # for main menu selection
hold_start = None
hold_required = 3  # seconds for LT+RT exit
left_motor = 0.0
right_motor = 0.0
running = True

# Menu options
main_options = ["Buttons Test", "Exit"]

# ------------------------------
# Tkinter setup
# ------------------------------
root = tk.Tk()
root.title("Razer Serval Controller Test Tool")
root.geometry("600x700")

frame = ttk.Frame(root)
frame.pack(expand=True, fill="both")

label = tk.Label(frame, text="", font=("Arial", 18))
label.pack(pady=15)

info_label = tk.Label(frame, text="", font=("Arial", 14))
info_label.pack(pady=5)

buttons_display = tk.Text(frame, font=("Courier", 12), height=20, width=70)
buttons_display.pack(pady=10)
buttons_display.configure(state="disabled")

# ------------------------------
# Helper functions
# ------------------------------
def show_main_menu():
    global menu, selected_index
    menu = "main"
    selected_index = 0
    update_main_menu()

def update_main_menu():
    text = "Main Menu (Use DPAD/W/S or Up/Down, B to Exit)\n\n"
    for i, option in enumerate(main_options):
        prefix = "→ " if i == selected_index else "   "
        text += prefix + option + "\n"
    label.config(text=text)
    info_label.config(text="Press Enter/A to select")

def show_buttons_menu():
    global menu
    menu = "buttons"
    label.config(text="Buttons Test")
    info_label.config(text="Press buttons to test.\nHold LT+RT 3s to return.")

def show_rumble_menu():
    global menu, left_motor, right_motor
    menu = "rumble"
    left_motor = 0.0
    right_motor = 0.0
    label.config(text="Rumble Test")
    info_label.config(
        text="Keyboard or Controller:\nE/RT:+Right D/RB:-Right\nQ/LT:+Left A/LB:-Left\nB: Back"
    )
    buttons_display.configure(state="normal")
    buttons_display.delete("1.0", tk.END)
    buttons_display.insert(tk.END, f"Left Motor: {left_motor:.2f}  Right Motor: {right_motor:.2f}")
    buttons_display.configure(state="disabled")

# ------------------------------
# Keyboard handling
# ------------------------------
keyboard_states = {}

def key_down(event):
    keyboard_states[event.keysym.lower()] = True

def key_up(event):
    keyboard_states[event.keysym.lower()] = False

root.bind("<KeyPress>", key_down)
root.bind("<KeyRelease>", key_up)

# ------------------------------
# Polling thread
# ------------------------------
def poll_inputs():
    global menu, selected_index, hold_start, left_motor, right_motor, running
    while running:
        time.sleep(0.01)

        # -------------------
        # Main Menu navigation
        # -------------------
        if menu == "main":
            up = controller.DPAD_UP or keyboard_states.get("up", False) or keyboard_states.get("up", False)
            down = controller.DPAD_DOWN or keyboard_states.get("down", False) or keyboard_states.get("down", False)
            select = controller.A or keyboard_states.get("return", False) or keyboard_states.get("a", False)
            back = controller.B or keyboard_states.get("b", False)

            if up:
                selected_index = (selected_index + 1) % len(main_options)
                update_main_menu()
                time.sleep(0.15)
            if down:
                selected_index = (selected_index - 1) % len(main_options)
                update_main_menu()
                time.sleep(0.15)
            if select:
                choice = main_options[selected_index]
                if choice == "Buttons Test":
                    show_buttons_menu()
                elif choice == "Rumble Test":
                    show_rumble_menu()
                elif choice == "Exit":
                    running = False
                    root.destroy()
                    break
                time.sleep(0.15)
            if back:
                running = False
                break

        # -------------------
        # Buttons Menu
        # -------------------
        elif menu == "buttons":
            status_lines = []

            # Buttons
            all_buttons = [
                "Y","X","B","A","LB","RB",
                "LS_pressed","RS_pressed","DPAD_UP","DPAD_DOWN","DPAD_LEFT","DPAD_RIGHT",
                "SELECT", "POWER", "START",
                "BACK", "CIRCLE"
            ]
            for btn in all_buttons:
                pressed = getattr(controller, btn)
                status_lines.append(f"{btn:12}: {'PRESSED' if pressed else 'RELEASED'}")

            # Triggers
            status_lines.append(f"{'LT':12}: {controller.LT:.20f}")
            status_lines.append(f"{'RT':12}: {controller.RT:.20f}")

            # Sticks
            status_lines.append(f"{'LS X/Y':12}: {controller.LS.x:.20f}, {controller.LS.y:.20f}")
            status_lines.append(f"{'RS X/Y':12}: {controller.RS.x:.20f}, {controller.RS.y:.20f}")

            # Update display
            buttons_display.configure(state="normal")
            buttons_display.delete("1.0", tk.END)
            buttons_display.insert(tk.END, "\n".join(status_lines))
            buttons_display.configure(state="disabled")

            # Exit only via LT+RT hold
            if controller.LT > 0.5 and controller.RT > 0.5:
                if hold_start is None:
                    hold_start = time.time()
                elif time.time() - hold_start >= 3:
                    show_main_menu()
                    hold_start = None
            else:
                hold_start = None

        # -------------------
        # Rumble Menu
        # -------------------
        elif menu == "rumble":
            # Right motor
            if controller.RT > 0.05 or keyboard_states.get("e", False):
                right_motor = min(1.0, right_motor + 0.02)
            if controller.RB or keyboard_states.get("d", False):
                right_motor = max(0.0, right_motor - 0.02)

            # Left motor
            if controller.LT > 0.05 or keyboard_states.get("q", False):
                left_motor = min(1.0, left_motor + 0.02)
            if controller.LB or keyboard_states.get("a", False):
                left_motor = max(0.0, left_motor - 0.02)

            # Back to main menu via B
            if controller.B or keyboard_states.get("b", False):
                show_main_menu()

            controller.set_vibration(left_motor, right_motor, duration=50)
            buttons_display.configure(state="normal")
            buttons_display.delete("1.0", tk.END)
            buttons_display.insert(tk.END, f"Left Motor: {left_motor * 100}% ({left_motor}) Right Motor: {right_motor * 100}% ({right_motor})")
            buttons_display.configure(state="disabled")

# ------------------------------
# Start
# ------------------------------
show_main_menu()
threading.Thread(target=poll_inputs, daemon=True).start()
root.mainloop()
running = False
controller.stop()
controller.set_vibration(0, 0, 0)
exit()