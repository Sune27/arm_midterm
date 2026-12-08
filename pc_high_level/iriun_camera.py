"""Read the named Windows virtual webcam, keeping only its newest RGB frame."""

import os
from pathlib import Path
import subprocess
import threading
from time import monotonic

from PIL import Image


def start_iriun_client():
    """Use the installer's Start Menu shortcut, including custom install locations."""
    for location in ("APPDATA", "PROGRAMDATA"):
        programs = Path(os.environ[location]) / "Microsoft/Windows/Start Menu/Programs"
        shortcut = programs / "Iriun Webcam/Iriun Webcam.lnk"
        if shortcut.is_file():
            processes = subprocess.run(
                ["tasklist", "/FI", "IMAGENAME eq IriunWebcam.exe", "/FO", "CSV", "/NH"],
                capture_output=True, creationflags=subprocess.CREATE_NO_WINDOW, timeout=3)
            if b'"iriunwebcam.exe"' not in processes.stdout.lower():
                os.startfile(str(shortcut), show_cmd=7)
            return


class IriunCamera:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._process = None
        self._latest = None
        self.error = ""
        self.last_frame_time = monotonic()
        self.worker = threading.Thread(target=self._capture, name="Iriun capture", daemon=False)

    def start(self):
        self.worker.start()

    def stop(self):
        self._stop.set()
        with self._lock:
            self._latest = None
            if self._process is not None:
                self._process.terminate()  # Also unblocks a pipe read if the driver stalls.

    def take_frame(self):
        with self._lock:
            frame, self._latest = self._latest, None
        return frame

    def _capture(self):
        process = None
        try:
            from imageio_ffmpeg import get_ffmpeg_exe

            try:
                start_iriun_client()
            except (OSError, subprocess.TimeoutExpired):
                pass  # The virtual device can also be used with a manually opened client.
            command = [
                get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-nostdin",
                "-f", "dshow", "-i", "video=Iriun Webcam", "-an",
                "-filter_threads", "1", "-vf",
                "fps=20,scale=w='min(960,iw)':h='min(720,ih)':force_original_aspect_ratio=decrease",
                "-c:v", "ppm", "-threads:v", "1", "-f", "image2pipe", "pipe:1",
            ]
            if self._stop.is_set():
                return
            process = subprocess.Popen(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                       stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
            with self._lock:
                self._process = process
            stream = process.stdout
            # FFmpeg's binary PPM encoder emits P6, dimensions, 255, then packed RGB.
            while not self._stop.is_set() and stream.readline() == b"P6\n":
                width, height = map(int, stream.readline().split())
                if not (0 < width <= 960 and 0 < height <= 720 and stream.readline() == b"255\n"):
                    break
                pixels = stream.read(width * height * 3)
                if len(pixels) != width * height * 3:
                    break
                frame = Image.frombytes("RGB", (width, height), pixels)
                with self._lock:
                    self._latest = frame
                    self.last_frame_time = monotonic()
            if not self._stop.is_set():
                self.error = "Không đọc được Iriun Webcam. Kiểm tra hình trong Iriun trên PC rồi bật lại."
        except ImportError:
            self.error = "Thiếu imageio-ffmpeg. Hãy cài pc_high_level/requirements.txt."
        except (OSError, ValueError, RuntimeError) as exc:
            self.error = f"Lỗi Iriun Webcam: {exc}"
        finally:
            if process is not None:
                process.kill()
                process.stdout.close()
                process.wait()
            with self._lock:
                self._process = None
