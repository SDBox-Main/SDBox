import os, sys, subprocess, time, threading
import numpy as np
import hashlib

# --------------------------
# install modules if missing
# --------------------------
try:
    import cv2
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "opencv-python", "--break-system-packages"])
    import cv2
try:
    import pygame
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pygame", "--break-system-packages"])
    import pygame
try:
    from PIL import Image, ImageTk
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "pillow", "--break-system-packages"])
    from PIL import Image, ImageTk
try:
    from moviepy.video.io.VideoFileClip import VideoFileClip
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "moviepy", "--break-system-packages"])
    from moviepy.video.io.VideoFileClip import VideoFileClip

import tkinter as tk

def file_to_hash(file_path, algorithm="sha256"):
    """
    Convert a file to a hash string.

    :param file_path: Path to the file
    :param algorithm: Hash algorithm (e.g., 'md5', 'sha1', 'sha256', 'sha512')
    :return: Hexadecimal hash string
    """
    # Create a hash object
    hash_func = hashlib.new(algorithm)
    
    # Read the file in chunks to avoid memory issues with large files
    chunk_size = 8192
    with open(file_path, "rb") as f:
        while chunk := f.read(chunk_size):
            hash_func.update(chunk)
    
    return hash_func.hexdigest()

# --------------------------
# paths
# --------------------------
sdbox_dir = os.environ.get("SDBOX_DIR")
if not sdbox_dir:
    sys.exit("SDBOX_DIR not set")

video_path = os.path.join(os.path.dirname(__file__), "bootscreen.mp4")
audio_path = os.path.join(os.path.dirname(__file__),  "bootscreen_audio.mp3")
video_hash = file_to_hash(video_path)
current_video_hash = ""
try:
    with open(os.path.join(os.path.dirname(__file__), "video_hash.txt"), "r") as f:
        current_video_hash = f.read().strip()
except FileNotFoundError:
    pass

if video_hash != current_video_hash:
    print("Video file has changed, removing extra video-specific content and updating hash...")
    os.remove(audio_path)
    with open(os.path.join(os.path.dirname(__file__), "video_hash.txt"), "w") as f:
        f.write(video_hash)

if not os.path.exists(video_path):
    print(video_path)
    sys.exit("Video not found")
if not os.path.exists(audio_path):
    print(audio_path)
    print("Extracting audio...")
    clip = VideoFileClip(video_path)
    clip.audio.write_audiofile(audio_path)

# --------------------------
# Tkinter fullscreen
# --------------------------
root = tk.Tk()
root.attributes("-fullscreen", True)
root.configure(bg="black")
screen_w = root.winfo_screenwidth()
screen_h = root.winfo_screenheight()
label = tk.Label(root, bg="black")
label.pack(expand=True)

# --------------------------
# video setup
# --------------------------
cap = cv2.VideoCapture(video_path)
fps = cap.get(cv2.CAP_PROP_FPS)
frame_count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
video_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
video_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
scale = min(screen_w / video_w, screen_h / video_h)
new_w = int(video_w * scale)
new_h = int(video_h * scale)

frame_buffer = [None] * frame_count
buffer_lock = threading.Lock()

# --------------------------
# preload first few frames as NumPy arrays
# --------------------------
initial_frames = int(fps * 2)  # first 2 seconds
for i in range(initial_frames):
    ret, frame = cap.read()
    if not ret:
        break
    frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    frame = cv2.resize(frame, (new_w, new_h))
    frame_buffer[i] = frame

# --------------------------
# background thread to load remaining frames
# --------------------------
def load_frames():
    for i in range(initial_frames, frame_count):
        ret, frame = cap.read()
        if not ret:
            break
        frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        frame = cv2.resize(frame, (new_w, new_h))
        with buffer_lock:
            frame_buffer[i] = frame

threading.Thread(target=load_frames, daemon=True).start()

# --------------------------
# start audio
# --------------------------
pygame.mixer.init()
pygame.mixer.music.load(audio_path)
pygame.mixer.music.play()
time.sleep(0.05)
start_time = time.time()
last_frame_index = -1

# --------------------------
# frame update function
# --------------------------
def update():
    global last_frame_index
    elapsed = time.time() - start_time
    frame_index = int(elapsed * fps)

    if frame_index >= frame_count:
        cap.release()
        root.destroy()
        return

    with buffer_lock:
        frame = frame_buffer[frame_index] if frame_index < len(frame_buffer) else None

    if frame is not None and frame_index != last_frame_index:
        img = ImageTk.PhotoImage(Image.fromarray(frame))
        label.config(image=img)
        label.image = img
        last_frame_index = frame_index

    root.after(1, update)  # minimal delay

update()
root.mainloop()