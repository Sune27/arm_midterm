@echo off
chcp 65001 >nul
title Nap Code MicroPython vao ESP32 (arm_midterm)
powershell -NoProfile -ExecutionPolicy Bypass -Command "$lines = Get-Content -LiteralPath '%~f0' -Encoding UTF8; $idx = $lines.IndexOf('#---PYTHON-START---'); ($lines[($idx+1)..($lines.Count-1)] -join \"`n\") | python -"
echo.
pause
exit /b

#---PYTHON-START---
import os
import sys
import time
import serial
from serial.tools import list_ports

FILES = [
    "boot.py",
    "config.py",
    "oled.py",
    "pca9685.py",
    "servo_arm.py",
    "sensors.py",
    "serial_link.py",
    "main.py",
]

BASE_DIR = os.path.join(os.getcwd(), "esp32_low_level")


def find_esp32_port():
    ports = list(list_ports.comports())
    if not ports:
        return None, ""
    for p in ports:
        desc = (p.description or "").upper()
        if any(k in desc for k in ("CP210", "CH340", "CH910", "USB", "UART", "SILICON")):
            return p.device, p.description
    return ports[0].device, ports[0].description


def wait_for(ser, token: bytes, timeout: float = 3.0) -> bytes:
    buf = bytearray()
    t0 = time.time()
    while time.time() - t0 < timeout:
        chunk = ser.read(ser.in_waiting or 1)
        if chunk:
            buf.extend(chunk)
            if token in buf:
                return bytes(buf)
    raise TimeoutError(f"Timeout waiting for {token!r}")


def exec_raw(ser, code: str, timeout: float = 5.0) -> str:
    data = code.encode("utf-8")
    for i in range(0, len(data), 256):
        ser.write(data[i : i + 256])
        ser.flush()
        time.sleep(0.01)
    ser.write(b"\x04")
    ser.flush()
    out = wait_for(ser, b"\x04>", timeout=timeout)
    if b"Traceback" in out or b"Error:" in out:
        raise RuntimeError(out.decode("utf-8", errors="ignore"))
    return out.decode("utf-8", errors="ignore")


def main():
    print("==============================================================")
    print("  TU DONG NAP CODE MICROPYTHON VAO ESP32 (arm_midterm)")
    print("==============================================================")
    port, desc = find_esp32_port()
    if not port:
        print("[LOI] Khong tim thay cong COM nao! Hay cam cap USB ESP32 roi thu lai.")
        return 1

    print(f"[1/4] Phat hien ESP32 tai {port} ({desc})")
    if not os.path.isdir(BASE_DIR):
        print(f"[LOI] Khong tim thay thu muc: {BASE_DIR}")
        return 1

    try:
        ser = serial.Serial(port, 115200, timeout=0.2, write_timeout=1.0)
    except Exception as exc:
        print(f"[LOI] Khong mo duoc {port}: {exc}")
        return 1

    try:
        print("[2/4] Dang vao MicroPython Raw REPL...")
        time.sleep(2.0)
        ser.read_all()
        for _ in range(8):
            ser.write(b"\x03\r\n")
            ser.flush()
            time.sleep(0.25)
            if b">>>" in ser.read_all():
                break
        time.sleep(0.1)
        ser.read_all()
        ser.write(b"\x01")
        ser.flush()
        wait_for(ser, b"raw REPL; CTRL-B to exit\r\n>", timeout=4.0)

        print(f"[3/4] Dang nap {len(FILES)} tep MicroPython...")
        for fname in FILES:
            fpath = os.path.join(BASE_DIR, fname)
            with open(fpath, "rb") as f:
                raw_bytes = f.read()
            print(f"  - {fname} ({len(raw_bytes)} bytes)...", end="", flush=True)
            exec_raw(ser, f"_f = open({fname!r}, 'wb')")
            for i in range(0, len(raw_bytes), 512):
                chunk = raw_bytes[i : i + 512]
                exec_raw(ser, f"_f.write({chunk!r})")
            exec_raw(ser, "_f.close()")
            print(" OK")

        print("[4/4] Khoi dong lai ESP32...")
        ser.write(b"\x02")
        ser.flush()
        time.sleep(0.1)
        ser.write(b"import machine; machine.reset()\r\n")
        ser.flush()
        time.sleep(2.0)
        print(f"\n[THANH CONG] Da nap xong {len(FILES)} tep vao ESP32 ({port}).")
        return 0
    except Exception as exc:
        print(f"\n[THAT BAI] Loi khi nap code: {exc}")
        return 1
    finally:
        ser.close()


if __name__ == "__main__":
    sys.exit(main())
