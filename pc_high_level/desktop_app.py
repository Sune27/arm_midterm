"""Desktop control panel for the 6-DOF arm."""
from pathlib import Path
import queue
import tkinter as tk
from time import monotonic
from tkinter import simpledialog, ttk

from PIL import Image, ImageTk

from cli_app import RobotCLIApp
from color_region import ColorRegionPreview
from iriun_camera import IriunCamera
from config import GRIPPER_CLOSE_DEG, GRIPPER_OPEN_DEG, HOME_ANGLES, JOINT_LIMITS
from ui_theme import (
    DesktopTheme, WHITE, PAGE, INK, MUTED, LINE, PRIMARY, TEAL, MINT, SOFT, RED,
    button, label,
)


class ScrollableBody(tk.Frame):
    """Clip native child windows directly and let Tk's placer follow the viewport width."""
    def __init__(self, root):
        self.offset = 0
        self.scroll = ttk.Scrollbar(root, command=self._scroll)
        self.scroll.pack(side="right", fill="y")
        self.viewport = tk.Frame(root, bg=PAGE)
        self.viewport.pack(fill="both", expand=True)
        super().__init__(self.viewport, bg=PAGE, padx=20, pady=10)
        self.place(x=0, y=0, relwidth=1)
        self.last_heights = None
        self.bind("<Configure>", self._resize)
        self.viewport.bind("<Configure>", self._resize)
        root.winfo_toplevel().bind("<MouseWheel>", self._wheel, add="+")

    def _wheel(self, event):
        if self.winfo_ismapped():
            self._scroll("scroll", -int(event.delta / 120), "units")

    def _resize(self, _event):
        heights = (self.winfo_height(), self.viewport.winfo_height())
        if heights != self.last_heights:
            self.last_heights = heights
            self._position(self.offset)

    def _scroll(self, action, amount, units=None):
        if action == "moveto":
            self._position(float(amount) * self.winfo_height())
        else:
            step = self.viewport.winfo_height() * 0.9 if units == "pages" else 36
            self._position(self.offset + int(amount) * step)

    def _position(self, target):
        height, visible = max(1, self.winfo_height()), self.viewport.winfo_height()
        offset = max(0, min(round(target), height - visible))
        if self.offset != offset:
            self.offset = offset
            self.place_configure(y=-offset)
        self.scroll.set(offset / height, min(1, (offset + visible) / height))


class JointControl:
    """A release commits one target angle. Telemetry can still update during a drag."""
    def __init__(self, parent, index, name, commit):
        self.index = index
        self.lo, self.hi = JOINT_LIMITS[index]
        self.commit = commit
        self.angle = HOME_ANGLES[index]
        self.preview = None
        self.enabled = True
        self.hovered = False
        self.last_controls = None
        self.last_display = None
        row = tk.Frame(parent, bg=WHITE)
        row.pack(fill="x", pady=(5, 6))
        heading = tk.Frame(row, bg=WHITE)
        heading.pack(fill="x")
        label(heading, f"J{index + 1}", 9, PRIMARY, True, padx=4).pack(side="left")
        self.caption = label(heading, name, 11, bold=True)
        self.caption.pack(side="left", padx=(6, 0))
        label(heading, f"{self.lo:g}° – {self.hi:g}°", 9, MUTED).pack(side="right")
        controls = tk.Frame(row, bg=WHITE)
        controls.pack(fill="x")
        self.minus = button(controls, "−", lambda: self.step(-1), compact=True)
        self.minus.pack(side="left")
        self.plus = button(controls, "+", lambda: self.step(1), compact=True)
        self.plus.pack(side="right")
        self.value = label(controls, size=12, color=PRIMARY, bold=True, width=6)
        self.value.configure(anchor="center")
        self.value.pack(side="right")
        self.track = tk.Canvas(controls, height=24, width=60, bg=WHITE, cursor="hand2", highlightthickness=0)
        self.track.pack(side="left", fill="x", expand=True, padx=(8, 1))
        self.rail = self.track.create_line(0, 0, 0, 0, width=4, fill=LINE, capstyle="round")
        self.fill = self.track.create_line(0, 0, 0, 0, width=4, fill=PRIMARY, capstyle="round")
        self.halo = self.track.create_oval(0, 0, 0, 0, outline="", fill="#dce5ff", state="hidden")
        self.thumb = self.track.create_oval(0, 0, 0, 0, outline=PRIMARY, width=2, fill=WHITE)
        self.track.bind("<Configure>", lambda _: self.draw())
        self.track.bind("<Enter>", lambda _: self._hover(True))
        self.track.bind("<Leave>", lambda _: self._hover(False))
        self.track.bind("<Button-1>", self._drag)
        self.track.bind("<B1-Motion>", self._drag)
        self.track.bind("<ButtonRelease-1>", self._release)

    def _hover(self, active):
        self.hovered = active
        self.draw()

    def step(self, delta):
        if self.enabled:
            self.commit(self.index, max(self.lo, min(self.hi, self.angle + delta)))

    def _drag(self, event):
        if self.enabled:
            ratio = (event.x - 9) / max(1, self.track.winfo_width() - 18)
            self.preview = round(self.lo + max(0, min(1, ratio)) * (self.hi - self.lo))
            self.draw()

    def _release(self, event):
        if self.enabled and self.preview is not None:
            self._drag(event)
            target, self.preview = self.preview, None
            self.commit(self.index, target)
            self.draw()

    def update(self, angle, enabled, selected):
        controls = (angle, enabled, selected)
        if self.last_controls == controls:
            return
        self.last_controls = controls
        self.angle, self.enabled = angle, enabled
        if not enabled:
            self.preview = None
        self.minus.configure(state="normal" if enabled and angle > self.lo else "disabled")
        self.plus.configure(state="normal" if enabled and angle < self.hi else "disabled")
        self.track.configure(cursor="hand2" if enabled else "arrow")
        self.caption.configure(fg=TEAL if selected else INK)
        self.draw()

    def draw(self):
        angle = self.angle if self.preview is None else self.preview
        if self.last_display != angle:
            self.value.configure(text=f"{angle:g}°")
            self.last_display = angle
        right = max(10, self.track.winfo_width() - 9)
        ratio = max(0, min(1, (angle - self.lo) / (self.hi - self.lo)))
        x = 9 + (right - 9) * ratio
        color = PRIMARY if self.enabled else "#8499a4"
        self.track.coords(self.rail, 9, 12, right, 12)
        self.track.coords(self.fill, 9, 12, x, 12)
        self.track.coords(self.halo, x-10, 2, x+10, 22)
        self.track.coords(self.thumb, x-6, 6, x+6, 18)
        self.track.itemconfigure(self.fill, fill=color)
        self.track.itemconfigure(self.thumb, outline=color)
        show_halo = self.enabled and (self.hovered or self.preview is not None)
        self.track.itemconfigure(self.halo, state="normal" if show_halo else "hidden")


class RobotDesktopApp(RobotCLIApp):
    def __init__(self, root):
        super().__init__()
        self.root = root
        self.events = queue.Queue()
        self.client.on_event = self.events.put
        self.play_job = None
        self.poll_job = None
        self.awaiting_status = False
        self.last_logs = None
        self.last_controls = None
        self.last_sensor = None
        self.last_names = ()
        self.stacked = None
        self.theme = DesktopTheme(root)
        root.title("6-DOF Robot Arm")
        root.iconbitmap(str(Path(__file__).with_name("robot_arm.ico")))
        root.configure(bg=WHITE)
        width = min(1080, root.winfo_screenwidth() - 40)
        height = min(845, root.winfo_screenheight() - 85)
        root.geometry(f"{width}x{height}")
        root.minsize(min(width, 610), min(height, 430))
        root.protocol("WM_DELETE_WINDOW", self.close)
        self._build_header()
        self.tabs = ttk.Notebook(root, style="Workspace.TNotebook")
        self.tabs.pack(fill="both", expand=True)
        controls = tk.Frame(self.tabs, bg=WHITE)
        camera = tk.Frame(self.tabs, bg=PAGE)
        for page, title, symbol in ((controls, "Điều khiển", "controls"),
                                    (camera, "Camera & phân loại", "camera")):
            icons = (self.theme.icon(symbol, MUTED), "selected", self.theme.icon(symbol, WHITE),
                     "active", self.theme.icon(symbol, PRIMARY))
            self.tabs.add(page, text=title, image=icons, compound="left")
        self.tabs.enable_traversal()
        self._build_controls(controls)
        self._build_camera(camera)
        for widget, glyph, color in (
            (self.estop_btn, "stop", RED), (self.connect_btn, "plug", WHITE),
            (self.status_btn, "status", MUTED), (self.home_btn, "home", PRIMARY),
            (self.teach_btn, "save", MUTED), (self.play_btn, "play", WHITE),
        ):
            widget.configure(compound="left", image=(self.theme.icon(glyph, color),
                             "disabled", self.theme.icon(glyph, "#78869a")))
        self._list_ports()
        self.refresh()
        self._poll()

    def _build_header(self):
        header = tk.Frame(self.root, bg=WHITE, padx=22, pady=12)
        header.pack(fill="x")
        with Image.open(Path(__file__).with_name("robot_arm.ico")) as icon:
            self.brand_icon = ImageTk.PhotoImage(icon.resize((42, 42), Image.Resampling.LANCZOS))
        tk.Label(header, image=self.brand_icon, bg=WHITE).pack(side="left", padx=(0, 10))
        label(header, "Tay máy 6-DOF", 21, bold=True).pack(side="left")
        self.online = label(header, size=9, bold=True, padx=9, pady=3)
        self.online.pack(side="left", padx=12)
        self.estop_btn = button(header, "Dừng khẩn cấp", self.toggle_estop, "Danger")
        self.estop_btn.pack(side="right")
        tk.Frame(self.root, bg=LINE, height=1).pack(fill="x")
        strip = tk.Frame(self.root, bg=WHITE, padx=22, pady=9)
        strip.pack(fill="x")
        label(strip, "Cổng COM", color=MUTED).pack(side="left", padx=(0, 6))
        self.port_box = ttk.Combobox(strip, state="readonly", width=10, postcommand=self._list_ports)
        self.port_box.pack(side="left")
        self.connect_btn = button(strip, "Kết nối", self.toggle_connection, "Primary")
        self.connect_btn.pack(side="left", padx=6)
        self.status_btn = button(strip, "Đọc trạng thái", lambda: self.dispatch("status"))
        self.status_btn.pack(side="left")
        self.lock_label = label(strip, size=10, color=MUTED)
        self.lock_label.pack(side="right")

    def _build_controls(self, page):
        modebar = tk.Frame(page, bg=WHITE, padx=22)
        modebar.pack(fill="x", pady=(8, 10))
        label(modebar, "Chế độ", color=MUTED).pack(side="left", padx=(0, 12))
        self.mode_buttons = {}
        for mode, title in (
            ("PC_LINK", "Máy tính"),
            ("JOYSTICK", "Joystick"),
            ("AUTO", "Tự động"),
            ("VISION", "Phân loại"),
        ):
            control = button(modebar, title, lambda m=mode: self.dispatch(f"mode {m}"))
            control.pack(side="left", padx=(0, 4))
            self.mode_buttons[mode] = control
        tk.Frame(page, bg=LINE, height=1).pack(fill="x")

        body = ScrollableBody(page)
        columns = tk.Frame(body, bg=PAGE)
        columns.pack(fill="x")
        self.joint_panel = joints = self.theme.card(columns)
        self.side = tk.Frame(columns, bg=PAGE)
        columns.bind("<Configure>", self._layout_columns)
        title = tk.Frame(joints, bg=WHITE)
        title.pack(fill="x", pady=(0, 3))
        label(title, "Điều khiển khớp", 15, bold=True).pack(side="left")
        self.home_btn = button(title, "Về Home", lambda: self.dispatch("home"), "Accent")
        self.home_btn.pack(side="right")
        self.joints = [JointControl(joints, i, name, self.move_target) for i, name in
                       enumerate(("Xoay đế", "Vai", "Khuỷu tay", "Gập cổ tay", "Xoay cổ tay"))]
        tk.Frame(joints, bg=LINE, height=1).pack(fill="x", pady=(5, 6))
        grip = tk.Frame(joints, bg=WHITE)
        grip.pack(fill="x")
        self.grip_label = label(grip, "J6   Kẹp", 11, bold=True)
        self.grip_label.pack(side="left")
        self.close_btn = button(grip, "Đóng kẹp", lambda: self.dispatch("close"))
        self.close_btn.pack(side="right", padx=(4, 0))
        self.open_btn = button(grip, "Mở kẹp", lambda: self.dispatch("open"))
        self.open_btn.pack(side="right")
        self._build_side()

        log_panel = self.theme.card(body)
        log_panel.pack(fill="x", pady=(12, 8))
        label(log_panel, "Nhật ký", 13, bold=True).pack(anchor="w")
        self.log_view = tk.Text(log_panel, height=5, width=1, wrap="word", font=("Consolas", 10),
                                bg=WHITE, fg=INK, relief="flat", highlightthickness=0,
                                state="disabled", takefocus=False)
        self.log_view.pack(fill="x", pady=(5, 0))
        for level, color in {"ok": TEAL, "info": MUTED, "warn": "#885509", "err": RED}.items():
            self.log_view.tag_configure(level, foreground=color)

    def _build_camera(self, page):
        self.camera = None
        self.camera_job = None
        self.camera_stopping = False
        self.vision_enabled = False
        self.vision_state = "IDLE"
        self.vision_candidate = None
        self.vision_since = 0.0
        self.vision_active_color = None
        self.vision_cooldown_until = 0.0
        self.vision_counts = {"RED": 0, "BLUE": 0}
        self.vision_confirm_sec = 2.0
        self.vision_cooldown_sec = 1.5
        self._last_vision_ui = None

        panel = self.theme.card(page)
        panel.pack(fill="both", expand=True, padx=20, pady=12)
        header = tk.Frame(panel, bg=WHITE)
        header.pack(fill="x", pady=(0, 6))
        label(header, "Iriun Webcam · Phân loại RED / BLUE", 15, bold=True).pack(side="left")
        self.camera_button = button(header, "Bật camera", self.toggle_camera, "Primary")
        self.camera_button.pack(side="right")
        self.vision_button = button(header, "Bật tự động phân loại", self.toggle_vision, "Accent")
        self.vision_button.pack(side="right", padx=(0, 6))

        vision_bar = tk.Frame(panel, bg=WHITE)
        vision_bar.pack(fill="x", pady=(0, 6))
        self.vision_status_label = label(vision_bar, "Tự động phân loại: Tắt", 10, MUTED, True)
        self.vision_status_label.pack(side="left")
        self.vision_count_label = label(vision_bar, "Đã gắp: Đỏ 0 · Xanh dương 0", 10, MUTED)
        self.vision_count_label.pack(side="right")
        self.vision_progress = tk.Canvas(panel, height=6, width=1, bg=LINE, highlightthickness=0)
        self.vision_progress.pack(fill="x", pady=(0, 8))
        self.vision_progress_fill = self.vision_progress.create_rectangle(0, 0, 0, 6, fill=TEAL, outline="")

        self.camera_preview = ColorRegionPreview(panel)
        self.camera_preview.pack(fill="both", expand=True)

    def toggle_vision(self):
        if self.vision_enabled:
            self.vision_enabled = False
            if self.vision_state != "PICKING":
                self.vision_state = "IDLE"
            self.vision_candidate = None
            self.vision_button.configure(text="Bật tự động phân loại", style="Accent.TButton")
            self._log("info", "[VISION] Đã tắt tự động phân loại.")
        else:
            self.vision_enabled = True
            self.vision_state = "IDLE"
            self.vision_candidate = None
            self.vision_button.configure(text="Tắt tự động phân loại", style="Neutral.TButton")
            if self.camera is None:
                self.toggle_camera()
            if (self.client.is_connected() and self.mode != "VISION"
                    and not self.homing and not self.auto_running and not self.estop):
                self.dispatch("mode VISION")
            self._log("ok", "[VISION] Đã bật tự động phân loại (Đỏ -> J1=30°, Xanh dương -> J1=140°).")
        self._step_vision()

    def _reset_vision_runtime(self):
        self.vision_state = "IDLE"
        self.vision_candidate = None
        self.vision_active_color = None
        self.vision_cooldown_until = 0.0

    def _update_vision_ui(self, text, color, ratio=0.0, bar_color=TEAL):
        counts_text = f"Đã gắp: Đỏ {self.vision_counts['RED']} · Xanh dương {self.vision_counts['BLUE']}"
        width = max(1, self.vision_progress.winfo_width())
        fill_w = round(width * max(0.0, min(1.0, ratio)))
        ui_key = (text, color, counts_text, fill_w, bar_color)
        if ui_key == self._last_vision_ui:
            return
        self._last_vision_ui = ui_key
        self.vision_status_label.configure(text=text, fg=color)
        self.vision_count_label.configure(text=counts_text)
        self.vision_progress.coords(self.vision_progress_fill, 0, 0, fill_w, 6)
        self.vision_progress.itemconfigure(self.vision_progress_fill, fill=bar_color)

    def _step_vision(self):
        now = monotonic()
        color_vn = {"RED": "ĐỎ", "BLUE": "XANH DƯƠNG"}
        color_hex = {"RED": "#cc4651", "BLUE": "#4479cd"}

        if not self.vision_enabled:
            if self.vision_state == "PICKING" and not self.auto_running:
                self._reset_vision_runtime()
            self._update_vision_ui("Tự động phân loại: Tắt", MUTED, 0.0)
            return

        if not self.client.is_connected():
            self._reset_vision_runtime()
            self._update_vision_ui("Chờ kết nối ESP32 (cổng COM)…", MUTED, 0.0)
            return

        if self.estop:
            self._reset_vision_runtime()
            self._update_vision_ui("Tạm dừng do E-STOP đang bật", RED, 0.0)
            return

        if self.homing:
            self._update_vision_ui("Robot đang về Home…", MUTED, 0.0)
            return

        if self.mode != "VISION":
            self._reset_vision_runtime()
            self._update_vision_ui(f"Đang ở chế độ {self.mode} — chuyển sang Phân loại (VISION) để chạy", "#885509", 0.0)
            return

        if self.camera is None or self.camera_stopping:
            self._reset_vision_runtime()
            self._update_vision_ui("Chờ bật camera Iriun…", MUTED, 0.0)
            return

        if self.vision_state == "PICKING":
            active = self.vision_active_color or "RED"
            j1_target = 30 if active == "RED" else 140
            if not self.auto_running and (now - self.vision_since) > 2.5:
                self._reset_vision_runtime()
            else:
                self._update_vision_ui(
                    f"Đang gắp màu {color_vn.get(active, active)} (J1={j1_target}°)…",
                    color_hex.get(active, PRIMARY),
                    1.0,
                    color_hex.get(active, PRIMARY),
                )
                return

        if self.vision_state == "COOLDOWN":
            remaining = self.vision_cooldown_until - now
            if remaining > 0:
                ratio = 1.0 - (remaining / self.vision_cooldown_sec)
                self._update_vision_ui(
                    f"Hoàn tất · Nghỉ {remaining:.1f}s trước vật tiếp theo…",
                    TEAL,
                    ratio,
                    TEAL,
                )
                return
            self.vision_state = "IDLE"

        if self.auto_running:
            self._update_vision_ui("Tay máy đang bận chạy AUTO…", MUTED, 0.0)
            return

        detected_color = self.camera_preview.detected_target_color()
        if not self.object_detected:
            self.vision_state = "IDLE"
            self.vision_candidate = None
            dist_txt = "— cm" if self.distance_cm is None else f"{self.distance_cm:.1f} cm"
            self._update_vision_ui(f"Đang chờ vật vào vùng 13–18 cm (hiện tại: {dist_txt})", MUTED, 0.0)
            return

        if detected_color not in ("RED", "BLUE"):
            self.vision_state = "IDLE"
            self.vision_candidate = None
            self._update_vision_ui("Có vật (13–18 cm) · Chưa nhận rõ màu ĐỎ hoặc XANH DƯƠNG", "#885509", 0.0)
            return

        if self.vision_state != "CONFIRMING" or self.vision_candidate != detected_color:
            self.vision_state = "CONFIRMING"
            self.vision_candidate = detected_color
            self.vision_since = now

        elapsed = now - self.vision_since
        if elapsed < self.vision_confirm_sec:
            self._update_vision_ui(
                f"Phát hiện {color_vn[detected_color]} · Giữ ổn định {elapsed:.1f} / {self.vision_confirm_sec:.1f}s",
                color_hex[detected_color],
                elapsed / self.vision_confirm_sec,
                color_hex[detected_color],
            )
            return

        try:
            self.client.send_command("AUTO", color=detected_color)
        except OSError as exc:
            self._log("err", str(exc))
            self._reset_vision_runtime()
            return

        self.vision_state = "PICKING"
        self.vision_active_color = detected_color
        self.vision_candidate = None
        self.vision_since = now
        self._log("ok", f"[VISION] Xác nhận {color_vn[detected_color]} đủ {self.vision_confirm_sec:.0f}s -> gửi lệnh gắp!")
        j1_target = 30 if detected_color == "RED" else 140
        self._update_vision_ui(
            f"Đang gắp màu {color_vn[detected_color]} (J1={j1_target}°)…",
            color_hex[detected_color],
            1.0,
            color_hex[detected_color],
        )

    def toggle_camera(self):
        if self.camera is None:
            self.camera = IriunCamera()
            self.camera_waiting = False
            self.camera_stopping = False
            self.camera_button.configure(text="Tắt camera", style="Neutral.TButton")
            self.camera_preview.clear("Đang mở Iriun Webcam…")
            self.camera.start()
            self._update_camera()
        else:
            self.camera_stopping = True
            self.camera.stop()
            self.camera_button.configure(text="Đang tắt…", state="disabled")
            self.camera_preview.clear("Camera đang tắt")

    def _update_camera(self):
        self.camera_job = None
        if not self.camera.worker.is_alive():
            message = "Camera đang tắt" if self.camera_stopping else self.camera.error
            self.camera_preview.clear(message or "Iriun Webcam đã dừng.")
            self.camera = None
            self.camera_button.configure(text="Bật camera", style="Primary.TButton", state="normal")
            return
        if not self.camera_stopping and self.camera_preview.winfo_ismapped():
            frame = self.camera.take_frame()
            if frame is not None:
                self.camera_waiting = False
                self.camera_preview.show_frame(frame)
            elif monotonic() - self.camera.last_frame_time > 4:
                if not self.camera_waiting:
                    self.camera_preview.clear("Đang chờ hình. Mở Iriun trên điện thoại và kết nối cùng Wi-Fi với PC.")
                    self.camera_waiting = True
        self.camera_job = self.root.after(50, self._update_camera)

    def _layout_columns(self, event):
        stacked = event.width < 785
        if stacked == self.stacked:
            return
        self.stacked = stacked
        host = self.side.master
        host.columnconfigure(0, weight=3, uniform="panels")
        host.columnconfigure(1, weight=0 if stacked else 2, uniform="" if stacked else "panels")
        self.joint_panel.grid(row=0, column=0, sticky="nsew", padx=(0, 0 if stacked else 6))
        self.side.grid(row=int(stacked), column=0 if stacked else 1, sticky="new",
                       padx=(0 if stacked else 6, 0), pady=(10 if stacked else 0, 0))

    def _build_side(self):
        sensor = self.theme.card(self.side, sensor=True)
        sensor.pack(fill="x")
        label(sensor, "Cảm biến siêu âm", 14, bold=True).pack(anchor="w")
        reading = tk.Frame(sensor, bg=sensor.surface)
        reading.pack(fill="x", pady=(2, 0))
        self.distance_label = label(reading, size=26, color=TEAL, bold=True)
        self.distance_label.pack(side="left")
        self.object_label = label(reading, size=10, color=MUTED)
        self.object_label.pack(side="right")
        self.sensor_scale = tk.Canvas(sensor, bg=sensor.surface, height=32, highlightthickness=0, width=50)
        self.sensor_scale.pack(fill="x", pady=(0, 4))
        scale = self.sensor_scale
        self.sensor_rail = scale.create_line(0, 0, 0, 0, fill="#cbded8", width=5, capstyle="round")
        self.sensor_band = scale.create_line(0, 0, 0, 0, fill="#44ac86", width=5)
        self.sensor_marker = scale.create_oval(0, 0, 0, 0, fill=TEAL, outline=WHITE, width=2)
        scale.create_text(8, 24, text="0", anchor="w", fill=MUTED, font=("Segoe UI", 8))
        self.sensor_max_label = scale.create_text(0, 24, anchor="e", fill=MUTED, font=("Segoe UI", 8))
        self.sensor_scale.bind("<Configure>", lambda _: self._draw_sensor_scale())
        label(sensor, "RCWL-1601   ·   Vùng phát hiện 13–18 cm", 9, MUTED).pack(anchor="w")
        panel = self.theme.card(self.side)
        panel.pack(fill="x", pady=(12, 0))
        label(panel, "Kịch bản", 14, bold=True).pack(anchor="w")
        choice = tk.Frame(panel, bg=WHITE)
        choice.pack(fill="x", pady=(7, 0))
        self.sequence = ttk.Combobox(choice, state="readonly", width=12)
        self.sequence.pack(side="left", expand=True, fill="x")
        self.sequence.bind("<<ComboboxSelected>>", lambda _: self.refresh())
        self.new_btn = button(choice, "+ Tạo mới", self.new_sequence)
        self.new_btn.pack(side="left", padx=(6, 0))
        self._list_sequences()
        self.step_count = label(panel, size=9, color=MUTED)
        self.step_count.pack(anchor="w", pady=(2, 6))
        label(panel, "Tên bước (tùy chọn)", 9, MUTED).pack(anchor="w")
        self.note = ttk.Entry(panel)
        self.note.pack(fill="x", pady=(2, 6))
        actions = tk.Frame(panel, bg=WHITE)
        actions.pack(fill="x")
        self.teach_btn = button(actions, "Lưu bước", self.teach)
        self.teach_btn.pack(side="left", fill="x", expand=True, padx=(0, 3))
        self.play_btn = button(actions, "Chạy kịch bản", self.play_selected, "Primary")
        self.play_btn.pack(side="left", fill="x", expand=True, padx=(3, 0))

    def _draw_sensor_scale(self):
        scale = self.sensor_scale
        # The axis expands for distant readings so the marker always stays on scale.
        distance = self.distance_cm
        maximum = max(30, (int(distance or 0) // 10 + 1) * 10)
        left, right = 8, max(9, scale.winfo_width() - 8)
        def position(cm):
            return left + (right - left) * cm / maximum
        scale.coords(self.sensor_rail, left, 10, right, 10)
        scale.coords(self.sensor_band, position(13), 10, position(18), 10)
        if distance is not None:
            x = position(max(0, distance))
            scale.coords(self.sensor_marker, x-5, 5, x+5, 15)
        scale.itemconfigure(self.sensor_marker, state="hidden" if distance is None else "normal")
        scale.coords(self.sensor_max_label, right, 24)
        scale.itemconfigure(self.sensor_max_label, text=f"{maximum} cm")

    def _list_sequences(self, selected=None):
        names = self.seq_mgr.list_names()
        if tuple(names) != self.last_names:
            self.sequence.configure(values=names)
            self.last_names = tuple(names)
        if selected is not None or self.sequence.get() not in names:
            self.sequence.set(selected if selected in names else next(iter(names), ""))

    def new_sequence(self):
        names = self.seq_mgr.list_names()
        number = 1
        while f"Kịch bản {number}" in names:
            number += 1
        name = simpledialog.askstring("Tạo kịch bản", "Tên kịch bản", parent=self.root,
                                      initialvalue=f"Kịch bản {number}")
        if not name or not name.strip():
            return
        name = name.strip()
        if name in self.seq_mgr.list_names():
            self._log("warn", f"Kịch bản '{name}' đã tồn tại.")
        else:
            try:
                self.seq_mgr.clear_sequence(name)
            except OSError as exc:
                self._log("err", str(exc))
            else:
                self._list_sequences(name)
        self.refresh()

    def teach(self):
        name = self.sequence.get()
        if not name or not self.can_move():
            return
        note = self.note.get().strip() or f"Bước {len(self.seq_mgr.get_steps(name)) + 1}"
        try:
            self.seq_mgr.add_step(name, self.angles, 700, note)
        except OSError as exc:
            self._log("err", str(exc))
        else:
            self.note.delete(0, "end")
            self._log("ok", f"Đã lưu '{note}' vào '{name}'.")
        self.refresh()

    def play_selected(self):
        if self.can_move():
            self.play_sequence(self.sequence.get())

    def can_move(self):
        return (self.mode == "PC_LINK" and not self.awaiting_status and not self.homing
                and not self.auto_running and not self.estop and self.play_job is None)

    def move_target(self, index, target):
        if self.can_move():
            self.dispatch(f"move {index + 1} {target}")

    def toggle_estop(self):
        self.dispatch("reset" if self.estop and not self.awaiting_status else "estop")

    def refresh(self):
        online = self.client.is_connected()
        self._list_sequences()
        name = self.sequence.get()
        count = len(self.seq_mgr.get_steps(name))
        controls = (online, self.client.port, self.port_box.get(), self.mode, self.estop,
                    self.awaiting_status, self.homing, self.auto_running, self.play_job is not None,
                    self.selected_joint, self.angles[5], name, count)
        if controls != self.last_controls:
            self._refresh_controls(online, count)
            self.last_controls = controls
        for i, joint in enumerate(self.joints):
            joint.update(self.angles[i], self.can_move(), self.mode == "JOYSTICK" and self.selected_joint == i + 1)
        sensor = (self.distance_cm, self.object_detected)
        if sensor != self.last_sensor:
            self._refresh_sensor()
            self.last_sensor = sensor
        self._refresh_log()

    def _refresh_controls(self, online, count):
        self.online.configure(text=f"ONLINE · {self.client.port}" if online else "OFFLINE",
                              bg=MINT if online else SOFT, fg=TEAL if online else MUTED)
        self.connect_btn.configure(text="Ngắt kết nối" if online else "Kết nối",
                                   state="normal" if online or self.port_box.get() else "disabled")
        self.port_box.configure(state="disabled" if online else "readonly")
        lock = "Sẵn sàng"
        if self.awaiting_status:
            lock = "Đang đọc trạng thái…"
        elif self.estop:
            lock = "Đã dừng khẩn cấp"
        elif self.homing or self.auto_running or self.play_job is not None:
            lock = "Đang về Home" if self.homing else ("Đang chạy tự động" if self.auto_running else "Đang chạy kịch bản")
        self.lock_label.configure(text=lock, fg=RED if self.estop else MUTED)
        self.estop_btn.configure(text="Giải trừ E-STOP" if self.estop else "Dừng khẩn cấp",
                                 state="disabled" if self.homing else "normal")
        busy = self.homing or self.awaiting_status or self.auto_running or self.play_job is not None
        for mode, widget in self.mode_buttons.items():
            widget.configure(style="Primary.TButton" if self.mode == mode else "Neutral.TButton",
                             state="disabled" if busy or self.estop else "normal")
        enabled = self.can_move()
        state = "normal" if enabled else "disabled"
        self.home_btn.configure(state=state)
        opened = self.angles[5] < (GRIPPER_OPEN_DEG + GRIPPER_CLOSE_DEG) / 2
        for widget, active in ((self.open_btn, opened), (self.close_btn, not opened)):
            widget.configure(style="Selected.TButton" if active else "Neutral.TButton", state=state)
        self.grip_label.configure(fg=TEAL if self.mode == "JOYSTICK" and self.selected_joint == 6 else INK)
        self.step_count.configure(text=f"{count} bước đã lưu")
        self.new_btn.configure(state="disabled" if busy else "normal")
        self.sequence.configure(state="disabled" if self.play_job is not None else "readonly")
        self.teach_btn.configure(state=state if self.sequence.get() else "disabled")
        self.play_btn.configure(state=state if count else "disabled")

    def _refresh_sensor(self):
        self._draw_sensor_scale()
        self.distance_label.configure(text="— cm" if self.distance_cm is None else f"{self.distance_cm:.1f} cm")
        self.object_label.configure(text="Chưa có dữ liệu" if self.distance_cm is None else
                                    ("Có vật" if self.object_detected else "Không có vật"),
                                    fg=TEAL if self.object_detected else MUTED)

    def _refresh_log(self):
        with self._log_lock:
            logs = list(self._logs)
        if logs != self.last_logs:
            self.last_logs = logs
            self.log_view.configure(state="normal")
            self.log_view.delete("1.0", "end")
            for i, (level, msg) in enumerate(logs or [("info", "Sẵn sàng nhận lệnh.")]):
                self.log_view.insert("end", ("\n" if i else "") + msg, level)
            self.log_view.see("end")
            self.log_view.configure(state="disabled")

    def _list_ports(self):
        ports = [port for port, _ in self.client.list_available_ports()]
        self.port_box.configure(values=ports)
        if self.port_box.get() not in ports:
            self.port_box.set("COM3" if "COM3" in ports else next(iter(ports), ""))
        self.connect_btn.configure(state="normal" if ports or self.client.is_connected() else "disabled")

    def toggle_connection(self):
        if self.client.is_connected():
            self._disconnect()
        elif self.port_box.get().strip():
            selected = self.port_box.get()
            self._list_ports()
            if selected not in self.port_box["values"]:
                self._log("warn", f"Cổng {selected} không còn khả dụng.")
                self.refresh()
                return
            self._stop_playback()
            try:
                self.client.connect(selected)
                self.awaiting_status = True
                self.client.send_command("STATUS")
                self._log("ok", f"Đã kết nối {self.client.port}.")
            except OSError as exc:
                self._disconnect()
                self._log("err", str(exc))
        else:
            self._log("warn", "Chọn cổng COM của ESP32 để kết nối.")
        self.refresh()

    def _disconnect(self):
        self._stop_playback()
        self.client.disconnect()
        self.events = queue.Queue()
        self.client.on_event = self.events.put
        self.angles = list(HOME_ANGLES)
        self.mode, self.selected_joint = "PC_LINK", 1
        self.estop = self.homing = self.auto_running = self.object_detected = False
        self.awaiting_status = False
        self.distance_cm = None
        self._reset_vision_runtime()
        self._list_ports()
        self._log("warn", "Đã ngắt kết nối. Đang ở chế độ OFFLINE.")

    def _poll(self):
        changed = False
        while not self.events.empty():
            event = self.events.get_nowait()
            if event.get("event") == "DISCONNECTED":
                self._disconnect()
                self._log("err", event.get("message", "Mất kết nối ESP32."))
            else:
                self._handle_esp32_event(event)
                kind = event.get("event")
                if kind == "READY" or (self.awaiting_status and kind == "HOMING_DONE"):
                    self.awaiting_status = True
                    self._stop_playback()
                    try:
                        self.client.send_command("STATUS")
                    except OSError as exc:
                        self._log("err", str(exc))
                elif kind == "STATUS":
                    self.awaiting_status = False
                elif kind == "AUTO_DONE":
                    if self.vision_state == "PICKING" or event.get("color") in self.vision_counts:
                        done_color = event.get("color") or self.vision_active_color
                        if done_color in self.vision_counts:
                            self.vision_counts[done_color] += 1
                        self.vision_state = "COOLDOWN"
                        self.vision_cooldown_until = monotonic() + self.vision_cooldown_sec
                        self.vision_active_color = None
                        self.vision_candidate = None
                elif kind == "ESTOP":
                    self._reset_vision_runtime()
                if self.homing or self.estop or self.auto_running or self.mode != "PC_LINK":
                    self._stop_playback()
            changed = True
        self._step_vision()
        if changed:
            self.refresh()
        self.poll_job = self.root.after(60, self._poll)

    def dispatch(self, command):
        if command == "estop":
            self._stop_playback()
        try:
            self.handle_input(command)
        except OSError as exc:
            self._log("err", str(exc))
        self.refresh()

    def _stop_playback(self):
        if self.play_job is not None:
            self.root.after_cancel(self.play_job)
            self.play_job = None
            self._log("warn", "Đã dừng Playback.")

    def play_sequence(self, name):
        steps = list(self.seq_mgr.get_steps(name))
        if not steps or self.estop:
            self._log("warn", "E-STOP đang bật." if self.estop else f"Kịch bản '{name}' trống hoặc chưa tồn tại.")
            return
        online = self.client.is_connected()

        def advance(index):
            self.play_job = None
            if online and not self.client.is_connected():
                self._log("warn", "Playback đã dừng do mất kết nối.")
            elif index == len(steps):
                self._log("ok", f"Đã chạy xong '{name}'.")
            else:
                step = steps[index]
                duration = step.get("duration_ms", 700)
                try:
                    if online:
                        self.client.send_command("MOVE", angles=step["angles"], duration_ms=duration)
                    else:
                        self.angles = [self._clamp_joint(i, a) for i, a in enumerate(step["angles"])]
                except OSError as exc:
                    self._log("err", str(exc))
                else:
                    self._log("info", f"[{index + 1}/{len(steps)}] {step.get('name', name)}")
                    self.play_job = self.root.after(int(duration) + 150, advance, index + 1)
            self.refresh()

        advance(0)

    def close(self):
        self._stop_playback()
        if self.camera_job is not None:
            self.root.after_cancel(self.camera_job)
        if self.camera is not None:
            self.camera.stop()
        if self.poll_job is not None:
            self.root.after_cancel(self.poll_job)
        self.client.disconnect()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    RobotDesktopApp(root)
    root.mainloop()
