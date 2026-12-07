"""
cli_app.py - Lop OOP giao dien dieu khien tren CMD / PowerShell.
Ket hop Menu so de chon va cu phap lenh nhanh (move, mode, home, run, estop...).
Ho tro mau sac ANSI va ghi de giao dien tai cho (khong cuon trang).
"""

from collections import deque
import os
import sys
import threading
import time

if os.name == "nt":
    import msvcrt

from config import (
    BOOT_HOME_ANGLES,
    GRIPPER_CLOSE_DEG,
    GRIPPER_OPEN_DEG,
    HOME_ANGLES,
    JOINT_LIMITS,
    JOINT_NAMES,
    NUM_JOINTS,
)
from serial_client import SerialClient
from sequence_manager import SequenceManager


class _Ansi:
    """Ma mau va dieu khien con tro ANSI cho CMD / PowerShell."""

    RESET = "\x1b[0m"
    BOLD = "\x1b[1m"
    DIM = "\x1b[2m"

    RED = "\x1b[91m"
    GREEN = "\x1b[92m"
    YELLOW = "\x1b[93m"
    BLUE = "\x1b[94m"
    MAGENTA = "\x1b[95m"
    CYAN = "\x1b[96m"
    WHITE = "\x1b[97m"
    BG_RED = "\x1b[41m"

    HOME = "\x1b[H"
    CLEAR_ALL = "\x1b[2J\x1b[H"
    CLEAR_LINE = "\x1b[K"
    CLEAR_BELOW = "\x1b[J"


def _enable_windows_ansi():
    """Bat ho tro ANSI escape codes tren Windows CMD / PowerShell."""
    if os.name != "nt":
        return
    try:
        import ctypes

        kernel32 = ctypes.windll.kernel32
        handle = kernel32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = ctypes.c_uint32()
        if kernel32.GetConsoleMode(handle, ctypes.byref(mode)):
            kernel32.SetConsoleMode(handle, mode.value | 0x0004)
    except Exception:
        pass


class RobotCLIApp:
    """Ung dung CLI dieu khien tay may 6-DOF qua CMD/PowerShell."""

    def __init__(self, auto_port=None):
        _enable_windows_ansi()
        self.client = SerialClient(on_event=self._handle_esp32_event)
        self.seq_mgr = SequenceManager()
        self.angles = list(HOME_ANGLES)
        self.mode = "PC_LINK"
        self.selected_joint = 1
        self.estop = False
        self.homing = False
        self.auto_running = False
        self.distance_cm = None
        self.led_on = False
        self.auto_port = auto_port
        self._logs = deque(maxlen=5)
        self._log_lock = threading.Lock()
        self._first_draw = True
        self._dirty = False

    def _log(self, level, message):
        """Ghi thong bao vao vung log hien thi tren giao dien."""
        with self._log_lock:
            self._logs.append((level, message))

    @staticmethod
    def _color_text(text, color):
        return f"{color}{text}{_Ansi.RESET}"

    def _format_mode(self):
        colors = {
            "JOYSTICK": _Ansi.BOLD + _Ansi.CYAN,
            "AUTO": _Ansi.BOLD + _Ansi.YELLOW,
            "PC_LINK": _Ansi.BOLD + _Ansi.MAGENTA,
        }
        return self._color_text(self.mode, colors.get(self.mode, _Ansi.WHITE))

    @staticmethod
    def _angle_bar(angle, lo, hi, width=14):
        span = max(1e-6, hi - lo)
        ratio = max(0.0, min(1.0, (angle - lo) / span))
        filled = int(round(ratio * width))
        return "#" * filled + "-" * (width - filled)

    def _handle_esp32_event(self, data):
        """Callback xu ly su kien JSON gui tu ESP32."""
        ev = data.get("event", "")
        if "angles" in data and isinstance(data["angles"], list):
            self.angles = list(data["angles"])
        if "mode" in data:
            self.mode = data["mode"]
        if "joint" in data and isinstance(data["joint"], int):
            self.selected_joint = data["joint"]
        if "distance_cm" in data:
            self.distance_cm = data["distance_cm"]
        if "led" in data:
            self.led_on = bool(data["led"])
        if "homing" in data:
            self.homing = bool(data["homing"])

        if ev in ("SENSOR", "ANGLES_UPDATED"):
            self._dirty = True
            return
        if ev == "HOMING_START":
            self.homing = True
            src = data.get("source", "ESP32")
            self._log("warn", f"[HOME - {src}] Dang quay ve Home - khoa moi lenh cho toi khi ve du...")
        elif ev == "HOMING_DONE":
            self.homing = False
            self._log("ok", "[HOME] Da ve Home hoan tat - da mo khoa dieu khien.")
        elif ev == "AUTO_START":
            self.auto_running = True
            self._log("warn", "[AUTO] Dang chay chu trinh gap-tha (khoa lenh, chi cho phep ESTOP)...")
        elif ev == "AUTO_DONE":
            self.auto_running = False
            self._log("ok", "[AUTO] Hoan thanh chu trinh gap-tha va ve Home!")
        elif ev == "ESTOP":
            self.estop = True
            self.homing = False
            self.auto_running = False
            self._log("err", "[CANH BAO] ESP32 da kich hoat E-STOP!")
        elif ev == "ESTOP_CLEARED":
            self.estop = False
            self._log("ok", f"[OK] Da giai tru E-STOP (Mode: {self.mode}).")
        elif ev == "MODE_CHANGED":
            self._log("info", f"[ESP32] Chuyen che do -> {self.mode}")
        elif ev == "JOINT_SELECTED":
            j = data.get("joint", 1)
            self._log("info", f"[Joystick] Dang chon khop J{j} ({self.angles[j - 1]} deg)")
        elif ev == "POINT_CONFIRMED":
            self.seq_mgr.add_step("custom", self.angles, 700, "Diem Joystick")
            self._log("ok", f"[Teach] Da luu diem tu Joystick vao 'custom': {self.angles}")
        elif ev == "OBJECT_DETECTED":
            dist = data.get("distance_cm", "?")
            self._log("warn", f"[RCWL-1601] Phat hien vat o {dist} cm -> Auto Pick-and-Place!")
        elif ev in ("READY", "STATUS"):
            self._log("info", f"[ESP32 - {ev}] Mode={self.mode} | Dist={self.distance_cm} cm | Angles={self.angles}")
        elif ev == "ERROR":
            self._log("err", f"[ESP32 ERR] {data.get('message', '')}")
        elif ev == "RAW_ERROR":
            self._log("err", f"[ESP32 ERR] {data.get('text', '')}")
        self._dirty = True

    def connect_interactive(self):
        """Chon cong COM ket noi ESP32 (hoac cho phep chay Offline de test)."""
        if self.auto_port:
            try:
                self.client.connect(self.auto_port)
                self._log("ok", f"[OK] Da ket noi ESP32 tai {self.auto_port}")
                return
            except Exception as exc:
                self._log("err", f"[!] Khong mo duoc {self.auto_port}: {exc}")

        ports = self.client.list_available_ports()
        if not ports:
            self._log("warn", "[!] Khong tim thay cong COM nao. Dang chay OFFLINE (gia lap).")
            return

        print(self._color_text("\n--- CHON CONG COM KET NOI ESP32 ---", _Ansi.BOLD + _Ansi.CYAN))
        for i, (dev, desc) in enumerate(ports, start=1):
            print(f"  {self._color_text(i, _Ansi.YELLOW)}. {self._color_text(dev, _Ansi.BOLD)} - {desc}")
        print(f"  {self._color_text('0', _Ansi.YELLOW)}. Bo qua (chay OFFLINE)")

        choice = input("Nhap so cong COM: ").strip()
        if choice.isdigit() and 1 <= int(choice) <= len(ports):
            port_name = ports[int(choice) - 1][0]
            try:
                self.client.connect(port_name)
                self._log("ok", f"[OK] Da ket noi {port_name}")
            except Exception as exc:
                self._log("err", f"[!] Loi ket noi {port_name}: {exc}")
        else:
            self._log("warn", "[!] Da bo qua cong COM. Dang chay OFFLINE.")

    def print_banner(self, current_input=None):
        lines = []
        if self.client.is_connected():
            status_str = self._color_text(f"ONLINE ({self.client.port})", _Ansi.BOLD + _Ansi.GREEN)
        else:
            status_str = self._color_text("OFFLINE", _Ansi.BOLD + _Ansi.YELLOW)

        estop_str = (
            self._color_text(" E-STOP: ACTIVE ", _Ansi.BOLD + _Ansi.WHITE + _Ansi.BG_RED)
            if self.estop
            else (
                self._color_text(" HOMING (LOCKED) ", _Ansi.BOLD + _Ansi.YELLOW)
                if self.homing
                else (
                    self._color_text(" AUTO RUNNING ", _Ansi.BOLD + _Ansi.CYAN)
                    if self.auto_running
                    else self._color_text("E-STOP: OFF", _Ansi.GREEN)
                )
            )
        )

        sep = self._color_text("=" * 68, _Ansi.CYAN)
        thin_sep = self._color_text("-" * 68, _Ansi.DIM)

        lines.append(sep)
        lines.append(
            f"  {self._color_text('6-DOF ROBOT ARM CLI', _Ansi.BOLD + _Ansi.WHITE)}"
            f"  |  {status_str}  |  Mode: {self._format_mode()}  |  {estop_str}"
        )
        lines.append(sep)

        for i in range(NUM_JOINTS):
            lo, hi = JOINT_LIMITS[i]
            ang = self.angles[i]
            is_selected = (self.mode == "JOYSTICK") and ((i + 1) == self.selected_joint)
            prefix_mark = self._color_text("> ", _Ansi.BOLD + _Ansi.YELLOW) if is_selected else "  "
            name_color = (_Ansi.BOLD + _Ansi.YELLOW) if is_selected else _Ansi.WHITE
            name_cell = self._color_text(f"{JOINT_NAMES[i]:<28}", name_color)
            if i == NUM_JOINTS - 1:
                mid = (GRIPPER_OPEN_DEG + GRIPPER_CLOSE_DEG) / 2.0
                is_open = ang < mid
                state_lbl = self._color_text("OPEN ", _Ansi.BOLD + _Ansi.GREEN) if is_open else self._color_text("CLOSE", _Ansi.BOLD + _Ansi.YELLOW)
                lines.append(
                    f"{prefix_mark}{name_cell}"
                    f" : {state_lbl}"
                    f"      {self._color_text('[OPEN / CLOSE]', _Ansi.DIM)}"
                )
            else:
                at_limit = ang <= lo + 0.5 or ang >= hi - 0.5
                ang_color = _Ansi.BOLD + _Ansi.YELLOW if (at_limit or is_selected) else _Ansi.BOLD + _Ansi.CYAN
                bar_color = _Ansi.YELLOW if is_selected else _Ansi.BLUE
                bar = self._angle_bar(ang, lo, hi)
                lines.append(
                    f"{prefix_mark}{name_cell}"
                    f" : {self._color_text(f'{ang:>5.1f}', ang_color)} deg"
                    f"  [{self._color_text(bar, bar_color)}]"
                    f"  {self._color_text(f'[{lo:.0f}..{hi:.0f}]', _Ansi.DIM)}"
                )

        lines.append(thin_sep)
        if self.distance_cm is None:
            dist_str = self._color_text("--.- cm", _Ansi.DIM)
        else:
            in_led_range = 5.0 <= self.distance_cm <= 12.0
            dist_color = _Ansi.BOLD + _Ansi.GREEN if in_led_range else _Ansi.BOLD + _Ansi.CYAN
            dist_str = self._color_text(f"{self.distance_cm:>5.1f} cm", dist_color)
        led_str = self._color_text("ON ", _Ansi.BOLD + _Ansi.GREEN) if self.led_on else self._color_text("OFF", _Ansi.DIM)
        lines.append(
            f"  {self._color_text('RCWL-1601 (Sieu am)', _Ansi.WHITE):<37}"
            f" : {dist_str}  |  LED (GPIO13): {led_str}"
            f"  {self._color_text('[5..12 cm]', _Ansi.DIM)}"
        )
        lines.append(thin_sep)
        lines.append(self._color_text("MENU SO:", _Ansi.BOLD + _Ansi.YELLOW))
        lines.append(
            f"  {self._color_text('1.', _Ansi.YELLOW)} Chinh 1 khop (J1..J6)       "
            f"{self._color_text('5.', _Ansi.YELLOW)} Luu goc hien tai (Teach)"
        )
        lines.append(
            f"  {self._color_text('2.', _Ansi.YELLOW)} Ve vi tri Home              "
            f"{self._color_text('6.', _Ansi.YELLOW)} Chay kich ban (Playback)"
        )
        lines.append(
            f"  {self._color_text('3.', _Ansi.YELLOW)} Doi che do (JOY/AUTO/PC)    "
            f"{self._color_text('7.', _Ansi.RED)} E-STOP / Giai tru E-STOP"
        )
        lines.append(
            f"  {self._color_text('4.', _Ansi.YELLOW)} Hoi trang thai ESP32        "
            f"{self._color_text('8.', _Ansi.MAGENTA)} Shutdown (Ve Boot Home)"
        )
        lines.append(
            f"  {self._color_text('0.', _Ansi.DIM)} Thoat"
        )
        lines.append(
            f"{self._color_text('LENH NHANH:', _Ansi.BOLD + _Ansi.CYAN)} "
            f"{self._color_text('move', _Ansi.GREEN)} <1..5> <goc> | "
            f"{self._color_text('open', _Ansi.GREEN)} | "
            f"{self._color_text('close', _Ansi.YELLOW)} | "
            f"{self._color_text('mode', _Ansi.GREEN)} <JOYSTICK|AUTO|PC_LINK> | "
            f"{self._color_text('home', _Ansi.GREEN)} | "
            f"{self._color_text('shutdown', _Ansi.MAGENTA)} | "
            f"{self._color_text('run', _Ansi.GREEN)} <ten> | "
            f"{self._color_text('estop', _Ansi.RED)} | "
            f"{self._color_text('reset', _Ansi.GREEN)}"
        )
        lines.append(thin_sep)

        with self._log_lock:
            log_snapshot = list(self._logs)

        level_colors = {
            "ok": _Ansi.GREEN,
            "warn": _Ansi.YELLOW,
            "err": _Ansi.BOLD + _Ansi.RED,
            "info": _Ansi.CYAN,
        }
        if log_snapshot:
            for lvl, msg in log_snapshot:
                lines.append(f"  {self._color_text(msg, level_colors.get(lvl, _Ansi.WHITE))}")
        else:
            lines.append(f"  {self._color_text('San sang nhan lenh...', _Ansi.DIM)}")
        lines.append(thin_sep)

        prefix = _Ansi.CLEAR_ALL if self._first_draw else _Ansi.HOME
        self._first_draw = False
        self._dirty = False
        frame = prefix + "\n".join(line + _Ansi.CLEAR_LINE for line in lines) + "\n" + _Ansi.CLEAR_BELOW
        if current_input is not None:
            frame += self._color_text("arm> ", _Ansi.BOLD + _Ansi.GREEN) + current_input
        sys.stdout.write(frame)
        sys.stdout.flush()

    def _read_command_live(self):
        """Doc lenh tu ban phim va tu dong cap nhat giao dien khi co du lieu moi tu ESP32."""
        if os.name != "nt" or not sys.stdin.isatty():
            self.print_banner()
            return input(self._color_text("arm> ", _Ansi.BOLD + _Ansi.GREEN))

        buf = []
        self.print_banner(current_input="")
        while True:
            if self._dirty:
                self.print_banner(current_input="".join(buf))

            if msvcrt.kbhit():
                ch = msvcrt.getwch()
                if ch in ("\r", "\n"):
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    return "".join(buf)
                if ch == "\x03":
                    raise KeyboardInterrupt
                if ch == "\x08":
                    if buf:
                        buf.pop()
                        sys.stdout.write("\b \b")
                        sys.stdout.flush()
                elif ch in ("\x00", "\xe0"):
                    # Bo qua phim mui ten / phim chuc nang 2 byte
                    if msvcrt.kbhit():
                        msvcrt.getwch()
                elif ch >= " ":
                    buf.append(ch)
                    sys.stdout.write(ch)
                    sys.stdout.flush()
            else:
                time.sleep(0.05)

    def _clamp_joint(self, idx, angle):
        lo, hi = JOINT_LIMITS[idx]
        return max(lo, min(hi, float(angle)))

    def _require_pc_link(self):
        """Chan lenh dieu khien tu PC khi dang o JOYSTICK hoac AUTO."""
        if self.mode != "PC_LINK":
            self._log("err", f"[!] Dang o che do {self.mode}: tu may tinh chi duoc phep ESTOP (chuyen ve PC_LINK de dieu khien).")
            return False
        return True

    def set_gripper(self, action, duration_ms=400):
        """Dieu khien kep J6 chi theo 2 che do OPEN / CLOSE."""
        if not self._require_pc_link():
            return
        key = str(action).strip().lower()
        if key == "open":
            target = GRIPPER_OPEN_DEG
            label = "OPEN"
        elif key == "close":
            target = GRIPPER_CLOSE_DEG
            label = "CLOSE"
        else:
            self._log("err", "[!] J6 chi nhan 'open' hoac 'close'.")
            return

        self.angles[NUM_JOINTS - 1] = target
        if self.client.is_connected():
            self.client.send_command("MOVE", angles=self.angles, duration_ms=duration_ms)
        self._log("ok", f"[OK] J6 -> {label}")

    def move_joint(self, joint_num, angle_deg, duration_ms=1000):
        if not self._require_pc_link():
            return
        idx = int(joint_num) - 1
        if idx == NUM_JOINTS - 1:
            self._log("err", "[!] J6 chi nhan che do open/close (dung: open | close | move 6 open | move 6 close).")
            return
        if not (0 <= idx < NUM_JOINTS - 1):
            self._log("err", "[!] Khop khong hop le (chi nhap 1..6).")
            return
        self.angles[idx] = self._clamp_joint(idx, angle_deg)
        if self.client.is_connected():
            self.client.send_command("MOVE", angles=self.angles, duration_ms=duration_ms)
        self._log("ok", f"[OK] J{joint_num} -> {self.angles[idx]} deg")

    def handle_input(self, raw):
        """Xu ly ca lua chon menu so lan cu phap lenh nhanh."""
        cmd = raw.strip()
        if not cmd:
            return True

        parts = cmd.split()
        head = parts[0].lower()

        if head in ("0", "exit", "quit"):
            return False

        if self.homing:
            self._log("warn", "[!] Robot dang quay ve Home - khoa moi lenh cho den khi ve Home du!")
            return True

        if self.auto_running and head not in ("7", "estop"):
            self._log("warn", "[!] Robot dang chay AUTO - chi cho phep lenh ESTOP (7 / estop)!")
            return True

        if head == "1":
            if not self._require_pc_link():
                return True
            try:
                j = int(input("  Chon khop (1..6): ").strip())
                if j == NUM_JOINTS:
                    state = input("  Nhap trang thai J6 (open / close): ").strip()
                    self.set_gripper(state)
                else:
                    ang = float(input("  Nhap goc (deg): ").strip())
                    self.move_joint(j, ang)
            except ValueError:
                self._log("err", "[!] Gia tri nhap khong hop le.")
        elif head == "2" or head == "home":
            if not self._require_pc_link():
                return True
            if self.client.is_connected():
                self.client.send_command("HOME", duration_ms=1000, pause_ms=500)
                self._log("ok", "[OK] Da gui lenh ve Home (J1 -> J2 -> J6 -> J3 -> J4 -> J5).")
            else:
                self.angles = list(HOME_ANGLES)
                self._log("ok", "[OFFLINE] Da dua tay may ve Home.")
        elif head == "3":
            m = input("  Nhap Mode (JOYSTICK / AUTO / PC_LINK): ").strip().upper()
            if m in ("JOYSTICK", "AUTO", "PC_LINK"):
                self.mode = m
                self.client.send_command("MODE", value=m)
                self._log("ok", f"[OK] Mode -> {m}")
            else:
                self._log("err", "[!] Mode khong hop le.")
        elif head == "4" or head == "status":
            if self.client.is_connected():
                self.client.send_command("STATUS")
                self._log("info", "[*] Da gui yeu cau STATUS toi ESP32...")
            else:
                self._log("info", f"[OFFLINE] Angles = {self.angles}")
        elif head == "5":
            if not self._require_pc_link():
                return True
            name = input("  Ten kich ban (Enter = custom): ").strip() or "custom"
            note = input("  Mo ta buoc: ").strip() or "Buoc CLI"
            self.seq_mgr.add_step(name, self.angles, 700, note)
            self._log("ok", f"[OK] Da luu vao '{name}'.")
        elif head == "6":
            if not self._require_pc_link():
                return True
            names = self.seq_mgr.list_names()
            print(f"  Cac kich ban hien co: {names}")
            name = input("  Nhap ten kich ban muon chay (Enter = pick_and_place): ").strip() or "pick_and_place"
            ok = self.seq_mgr.run_sequence(name, self.client, stop_flag=lambda: self.estop)
            self._log("ok" if ok else "warn", f"[{'OK' if ok else '!'}] Ket thuc kich ban '{name}'.")
        elif head == "7":
            if self.estop:
                self.estop = False
                self.client.send_command("RESET_ESTOP")
                self._log("ok", "[OK] Da gui lenh giai tru E-Stop.")
            else:
                self.estop = True
                self.client.send_command("ESTOP")
                self._log("err", "[!] Da gui lenh E-STOP.")
        elif head == "8" or head == "shutdown":
            if not self._require_pc_link():
                return True
            if self.client.is_connected():
                self.client.send_command("SHUTDOWN", duration_ms=1000, pause_ms=500)
                self._log("warn", "[SHUTDOWN] Dang dua tay may ve Boot Home (co the rut dien khi hoan tat)...")
            else:
                self.angles = list(BOOT_HOME_ANGLES)
                self._log("ok", "[OFFLINE] Da dua tay may ve Boot Home (san sang rut dien).")
        elif head in ("open", "close"):
            self.set_gripper(head)
        elif head == "move" and len(parts) >= 3:
            try:
                j = int(parts[1])
                if j == NUM_JOINTS:
                    self.set_gripper(parts[2])
                else:
                    self.move_joint(j, float(parts[2]))
            except ValueError:
                self._log("err", "[!] Cu phap dung: move <1..5> <goc> hoac move 6 <open|close>")
        elif head == "mode" and len(parts) >= 2:
            m = parts[1].upper()
            if m in ("JOYSTICK", "AUTO", "PC_LINK"):
                self.mode = m
                self.client.send_command("MODE", value=m)
                self._log("ok", f"[OK] Mode -> {m}")
            else:
                self._log("err", "[!] Mode khong hop le (JOYSTICK / AUTO / PC_LINK).")
        elif head == "run":
            if not self._require_pc_link():
                return True
            seq = parts[1] if len(parts) >= 2 else "pick_and_place"
            ok = self.seq_mgr.run_sequence(seq, self.client, stop_flag=lambda: self.estop)
            self._log("ok" if ok else "warn", f"[{'OK' if ok else '!'}] Ket thuc kich ban '{seq}'.")
        elif head == "estop":
            self.estop = True
            self.client.send_command("ESTOP")
            self._log("err", "[!] E-STOP!")
        elif head == "reset":
            self.estop = False
            self.client.send_command("RESET_ESTOP")
            self._log("ok", "[OK] RESET E-STOP!")
        else:
            self._log("err", "[!] Lenh khong hop le. Hay nhap so 0..8 hoac lenh nhanh.")
        return True

    def run(self):
        """Vong lap giao dien CMD/PowerShell."""
        self.connect_interactive()
        try:
            running = True
            while running:
                user_input = self._read_command_live()
                running = self.handle_input(user_input)
        except KeyboardInterrupt:
            print(self._color_text("\n[*] Da thoat chuong trinh.", _Ansi.YELLOW))
        finally:
            self.client.disconnect()
