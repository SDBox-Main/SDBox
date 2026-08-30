import os
import sys 
import subprocess 
import platform
import time
import threading
import sdpython_mngr

import cfg

print("Installing os-specific requirements...")
if platform.system() == "Linux":
    subprocess.check_call(["apt", "install", "-y", "python3-pip"])
    subprocess.check_call(["apt", "install", "-y", "python3-tk"])

print("Continuing importing modules...")
try:
    import keyboard
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "keyboard", "--break-system-packages"])
    import keyboard

print("Setting environment variables...")
os.environ["SDBOX_DIR"] = os.path.dirname(os.path.dirname(__file__))
if "SDPYTHON_DIR" not in os.environ:
    os.environ["SDPYTHON_DIR"] = os.path.join(os.environ["SDBOX_DIR"], "SDPython", cfg.SDPYTHON_DIR_NAME)
    sdpython_download_thread = threading.Thread(target=sdpython_mngr.update_sdpython)
    sdpython_download_thread.start()
    if not os.path.exists(os.environ["SDPYTHON_DIR"]):
        cant_exit = True
        while cant_exit:
            if os.path.exists(os.environ["SDPYTHON_DIR"]):
                cant_exit = False
            time.sleep(1)
        time.sleep(5)

os.environ["SDBOX_MODULE_IMPORTS"] = os.path.join(os.environ["SDPYTHON_DIR"], "module_imports")
os.environ["SDBOX_MODULE_IMPORTS_PYTHON"] = os.path.join(os.environ["SDBOX_MODULE_IMPORTS"], "python")

print(os.environ["SDBOX_MODULE_IMPORTS_PYTHON"])

if "--no-bootscreen" not in sys.argv:
    print("Running bootscreen...")
    bootscreen_path = os.path.join(os.path.dirname(__file__), "bootscreen", "bootscreen.py")
    subprocess.check_call([sys.executable, bootscreen_path])

print("Press S to enter system configuration mode.")
start = time.time()
pressed = False

while time.time() - start < 3:  # 3-second window
    if keyboard.is_pressed('s'):
        print("S key detected!")
        pressed = True
        break
    time.sleep(0.01)  # small delay to reduce CPU usage

if pressed:
    print("S key was pressed.")
    print("Launching system configuration mode...")
    subprocess.check_call([sys.executable, os.path.join(os.environ["SDBOX_DIR"], "system", "configuration", "system_configuration.py")])

print("Launching login screen...")
subprocess.check_call([
    sys.executable,
    os.path.join(os.environ["SDBOX_DIR"], "system", "logonui.py"),
])
