print("BOOTSCREEN RUNNING")
import subprocess
import os
import json
import sys
import time

def safe_check_call(command, timeout=120, check_interval=0.1):
    """
    Runs a command with a timeout and emergency stop if the loop is lagging.
    
    Args:
        command (list or str): Command to run.
        timeout (float | None): Timeout in seconds. None = no timeout.
        check_interval (float): Time to sleep between checks (seconds).
    
    Raises:
        subprocess.CalledProcessError: If the process exits with non-zero.
        TimeoutError: If the timeout is reached or emergency stop triggers.
    """
    start_time = time.time()
    last_loop_time = start_time

    # Start the subprocess
    if isinstance(command, str):
        process = subprocess.Popen(command, shell=True)
    else:
        process = subprocess.Popen(command)

    while True:
        time.sleep(check_interval)

        current_time = time.time()
        loop_duration = current_time - last_loop_time
        last_loop_time = current_time

        # Check for emergency stop (loop is lagging > check_interval + 0.3s)
        if loop_duration > check_interval + 0.3:
            try:
                print(f"[EMERGENCY] Loop lag detected ({loop_duration:.2f}s). Killing process...")
                process.kill()
            except Exception:
                pass
            raise TimeoutError("Process killed due to emergency stop (loop lag).")

        # Check if process finished
        retcode = process.poll()
        if retcode is not None:
            if retcode != 0:
                raise subprocess.CalledProcessError(retcode, command)
            return  # Process ended normally

        # Check timeout
        if timeout is not None and (current_time - start_time) >= timeout:
            try:
                print(f"[TIMEOUT] Timeout of {timeout}s reached. Killing process...")
                process.kill()
            except Exception:
                pass
            raise TimeoutError("Process killed due to timeout.")

config_str = ""
print("Reading bootscreen config.json file.")
try:
    config_str = ""
    with open(os.path.join(os.path.dirname(__file__), "config.json"), "r") as f:
        config_str = f.read()
except Exception as e:
    print(e)
    exit(0)

config = {}
print("Parsing bootscreen config.json file.")
try:
    config = json.loads(config_str)
except Exception as e:
    print(e)
    exit(0)

if not config.get("enabled", False):
    print("Bootscreen disabled in config.json. Exiting.")
    exit(0)

supported_all = ["dynamic_thread", "preload_all", "during_playback"]
supported_linux = ["mpv", "vlc", "mplayer"]
supported_windows = []

supported = supported_all
if os.name == "nt":
    supported.extend(supported_windows)
elif os.name == "posix":
    supported.extend(supported_linux)

preload_mode = config.get("preload_mode", "dynamic_thread")
if preload_mode not in supported:
    print(f"Invalid or unsupported preload_mode '{preload_mode}' in config.json.")
    exit(0)

print("Starting Bootscreen...")
try:
    if preload_mode == "dynamic_thread":
        safe_check_call([sys.executable, os.path.join(os.path.dirname(__file__), "bootscreen_dynamic_thread.py")])
    elif preload_mode == "preload_all":
        safe_check_call([sys.executable, os.path.join(os.path.dirname(__file__), "bootscreen_preload_all.py")])
    elif preload_mode == "during_playback":
        safe_check_call([sys.executable, os.path.join(os.path.dirname(__file__), "bootscreen_during_playback.py")])
    elif preload_mode == "mpv":
        subprocess.check_call(["apt", "install", "-y", "mpv"])
        safe_check_call(["mpv", "--fullscreen", "--hwdec=auto", os.path.join(os.path.dirname(__file__), "bootscreen.mp4")])
    elif preload_mode == "vlc":
        subprocess.check_call(["apt", "install", "-y", "vlc"])
        safe_check_call(["vlc", "--fullscreen", os.path.join(os.path.dirname(__file__), "bootscreen.mp4")])
    elif preload_mode == "mplayer":
        subprocess.check_call(["apt", "install", "-y", "mplayer"])
        safe_check_call(["mplayer", "-vo", "gl", "-fs", os.path.join(os.path.dirname(__file__), "bootscreen.mp4")])

except Exception as e:
    print(e)
    exit(0)