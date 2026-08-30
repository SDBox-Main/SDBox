import tkinter as tk
from tkinter import ttk
import subprocess
import sys
import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONTROLLER_TEST_DIR = os.path.join(BASE_DIR, "controller_test")


class ControllerTests(tk.Toplevel):
    def __init__(self, master):
        super().__init__(master)

        self.title("Controller Tests")
        self.geometry("400x400")
        self.resizable(False, False)

        ttk.Label(
            self,
            text="Controller Tests",
            font=("Segoe UI", 16, "bold")
        ).pack(pady=(20, 15))

        container = ttk.Frame(self)
        container.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=10
        )

        self.discover_tests(container)

    def discover_tests(self, container):
        if not os.path.isdir(CONTROLLER_TEST_DIR):
            ttk.Label(
                container,
                text="Controller test directory not found."
            ).pack(pady=20)
            return

        tests = []

        for filename in os.listdir(CONTROLLER_TEST_DIR):
            if not filename.endswith(".py"):
                continue

            if filename.startswith("_"):
                continue

            tests.append(filename)

        tests.sort()

        if not tests:
            ttk.Label(
                container,
                text="No controller tests found."
            ).pack(pady=20)
            return

        for filename in tests:
            display_name = os.path.splitext(filename)[0]

            display_name = display_name.replace("_", " ").title()

            ttk.Button(
                container,
                text=display_name,
                command=lambda f=filename: self.run_test(f)
            ).pack(fill="x", pady=4)

    def run_test(self, filename):
        path = os.path.join(
            CONTROLLER_TEST_DIR,
            filename
        )

        print(f"Starting controller test: {filename}")

        subprocess.Popen([
            sys.executable,
            path
        ])


class SystemConfiguration(tk.Toplevel):
    def __init__(self, master, options):
        super().__init__(master)

        self.title("System Configuration")
        self.geometry("400x300")
        self.resizable(False, False)

        ttk.Label(
            self,
            text="System Configuration",
            font=("Segoe UI", 16, "bold")
        ).pack(pady=(20, 15))

        container = ttk.Frame(self)
        container.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=10
        )

        for display_name, function in options.items():
            ttk.Button(
                container,
                text=display_name,
                command=function
            ).pack(fill="x", pady=4)


def open_controller_tests():
    ControllerTests(root)

def bluetooth_mngr():
    subprocess.Popen([sys.executable, os.path.join(os.path.dirname(os.path.dirname(__file__)), "bluetooth_manager.py")])

def reset_config():
    print("Configuration reset")


def open_logs():
    print("Opening logs")


OPTIONS = {
    "Controller Tests": open_controller_tests,
    "Bluetooth Manager": bluetooth_mngr,
    "Open Logs": open_logs,
}


root = tk.Tk()
root.title("My System")
root.geometry("500x400")

ttk.Button(
    root,
    text="System Configuration",
    command=lambda: SystemConfiguration(root, OPTIONS)
).pack(pady=50)

root.mainloop()