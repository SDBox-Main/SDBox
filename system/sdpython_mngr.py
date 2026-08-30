import os
import urllib.request
import zipfile
import cfg

def _progress_bar(current, total, width=40):
    if total <= 0:
        print(f"\r[{('=' * width)}] {current} bytes", end="", flush=True)
        return

    progress = min(current / total, 1.0)
    filled = int(width * progress)
    bar = "=" * filled + "-" * (width - filled)

    percent = progress * 100
    print(f"\r[{bar}] {percent:6.2f}%", end="", flush=True)


def download_file(url, destination):
    """
    Download a file from `url` to `destination`.
    """

    os.makedirs(os.path.dirname(os.path.abspath(destination)), exist_ok=True)

    def report(block_num, block_size, total_size):
        downloaded = block_num * block_size
        downloaded = min(downloaded, total_size) if total_size > 0 else downloaded

        _progress_bar(downloaded, total_size)

    print(f"Downloading: {url}")
    urllib.request.urlretrieve(url, destination, reporthook=report)

    print("\nDownload complete!")
    return destination


def extract_zip(zip_path, destination):
    """
    Extract a ZIP archive to `destination`.
    """

    os.makedirs(destination, exist_ok=True)

    with zipfile.ZipFile(zip_path, "r") as z:
        files = z.infolist()
        total = len(files)

        print(f"Extracting {total} files...")

        for i, file in enumerate(files, 1):
            z.extract(file, destination)
            _progress_bar(i, total)

    print("\nExtraction complete!")
    return destination

def update_sdpython():
    sdpython_zip_path = os.path.join(os.environ["SDBOX_DIR"], "SDPython.zip")
    download_file(cfg.SDPYTHON_DOWNLOAD, sdpython_zip_path)
    os.makedirs(os.environ["SDPYTHON_DIR"], exist_ok=True)
    extract_zip(sdpython_zip_path, os.environ["SDPYTHON_DIR"])