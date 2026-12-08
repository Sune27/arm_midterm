"""
serial_client.py - Lop OOP ket noi UART JSON Lines giua PC va ESP32.
"""

import json
import threading
import time
import serial
from serial.tools import list_ports

from config import BAUDRATE


class SerialClient:
    """Quan ly ket noi Serial da luong voi ESP32."""

    def __init__(self, on_event=None):
        self._serial = None
        self._running = False
        self._thread = None
        self._lock = threading.Lock()
        self.on_event = on_event
        self.port = None

    @staticmethod
    def list_available_ports():
        """Tra ve danh sach (device, description) cac cong COM hien co."""
        return [(p.device, p.description or "") for p in list_ports.comports()]

    def is_connected(self):
        return self._serial is not None and self._serial.is_open

    def connect(self, port):
        """Mo cong COM va bat dau luong doc su kien tu ESP32."""
        self.disconnect()
        self._serial = serial.Serial(port, BAUDRATE, timeout=0.1, write_timeout=1.0)
        self.port = port
        self._running = True
        self._thread = threading.Thread(target=self._read_loop, daemon=True)
        self._thread.start()
        time.sleep(0.3)

    def disconnect(self):
        """Dong cong COM an toan."""
        self._running = False
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=0.5)
        if self._serial and self._serial.is_open:
            self._serial.close()
        self._serial = None
        self.port = None

    def send_command(self, cmd_name, **kwargs):
        """Gui 1 lenh JSON Lines xuong ESP32."""
        if not self.is_connected():
            return False
        payload = {"cmd": cmd_name}
        payload.update(kwargs)
        line = (json.dumps(payload) + "\n").encode("utf-8")
        with self._lock:
            self._serial.write(line)
            self._serial.flush()
        return True

    def _read_loop(self):
        while self._running and self.is_connected():
            try:
                raw = self._serial.readline()
                if not raw:
                    continue
                text = raw.decode("utf-8", errors="ignore").strip()
                if not text:
                    continue
                if text.startswith("{"):
                    data = json.loads(text)
                    if self.on_event:
                        self.on_event(data)
                elif self.on_event and any(k in text for k in ("Traceback", "Error", "Exception")):
                    self.on_event({"event": "RAW_ERROR", "text": text})
            except (serial.SerialException, OSError) as exc:
                if self._running:
                    self._running = False
                    self._serial.close()
                    if self.on_event:
                        self.on_event({"event": "DISCONNECTED", "message": str(exc)})
                return
            except Exception:
                time.sleep(0.05)
