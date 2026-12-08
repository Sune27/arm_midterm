"""Interactive camera ROI and pixel-area percentages for the original RGB frame."""

from time import monotonic
import tkinter as tk

import cv2
import numpy as np
from PIL import Image, ImageTk

from ui_theme import WHITE, PAGE, LINE, INK, MUTED, FONT, label


COLORS = (
    ("Đỏ", "#cc4651"), ("Cam", "#eb873d"), ("Vàng", "#edbf39"),
    ("Xanh lá", "#4aab67"), ("Xanh ngọc", "#33babe"), ("Xanh dương", "#4479cd"),
    ("Tím", "#9562cb"), ("Hồng", "#df7bad"), ("Nâu", "#976746"),
    ("Đen", "#263142"), ("Xám", "#a3adba"), ("Trắng", "#edf1f5"),
)
# OpenCV hue spans [0, 179]. Red wraps around both ends.
HUE_GROUP = np.repeat(np.array([0, 1, 2, 3, 4, 5, 6, 7, 0], dtype=np.uint8),
                      np.diff([0, 10, 22, 35, 85, 99, 133, 154, 172, 180]))


def color_shares(frame, box):
    """Return tenths of a percent, preserving a displayed total of exactly 100%."""
    width, height = frame.size
    x0, y0, x1, y1 = box
    left, top = min(width-1, round(x0 * width)), min(height-1, round(y0 * height))
    right, bottom = max(left+1, round(x1 * width)), max(top+1, round(y1 * height))
    pixels = frame.crop((left, top, right, bottom))
    h, s, v = cv2.split(cv2.cvtColor(np.asarray(pixels), cv2.COLOR_RGB2HSV))
    groups = HUE_GROUP[h]
    groups[(groups == 1) & (v < 155)] = 8  # Dark orange / brown.
    groups[(groups == 0) & (s < 120) & (v > 185)] = 7
    neutral = s <= 40
    groups[neutral] = 10
    groups[neutral & (v >= 205)] = 11
    groups[v <= 44] = 9
    counts = np.bincount(groups.ravel(), minlength=len(COLORS))
    shares, remainder = np.divmod(counts * 1000, groups.size)
    missing = 1000 - int(shares.sum())
    shares[np.argsort(-remainder, kind="stable")[:missing]] += 1
    return tuple(int(value) for value in shares)


def classify_red_blue(shares, min_share=200):
    """Return 'RED', 'BLUE', or None when that color leads chromatic pixels in the ROI."""
    if not shares:
        return None
    red = shares[0]
    blue = shares[5]
    best_chromatic = max(shares[:9])
    if red >= min_share and red == best_chromatic and red > blue:
        return "RED"
    if blue >= min_share and blue == best_chromatic and blue > red:
        return "BLUE"
    return None


class ColorRegionPreview(tk.Frame):
    def __init__(self, parent):
        super().__init__(parent, bg=WHITE)
        self.frame = self.photo = None
        self.box = (0.35, 0.35, 0.65, 0.65)
        self.drag = None
        self.image_rect = None
        self.last_read = 0
        self.shares = None
        results = tk.Frame(self, bg=WHITE)
        results.pack(side="bottom", fill="x", pady=(5, 0))
        label(results, "Tỷ lệ màu trong khung", 11, INK, True).pack(anchor="w")
        self.bar = tk.Canvas(results, height=8, width=1, bg=LINE, highlightthickness=0)
        self.bar.pack(fill="x", pady=(3, 2))
        self.segments = [self.bar.create_rectangle(0, 0, 0, 8, fill=color, outline="")
                         for _, color in COLORS]
        self.bar.bind("<Configure>", lambda _: self._draw_shares())
        self.breakdown = label(results, "—", 10, MUTED, justify="left")
        self.breakdown.pack(fill="x")
        results.bind("<Configure>", lambda e: self.breakdown.configure(wraplength=max(1, e.width - 8),
                                                                      height=3 if e.width < 760 else 2))
        label(results, "Kéo trên ảnh để vẽ · Kéo trong khung để di chuyển · Kéo góc/cạnh để đổi cỡ",
              9, MUTED).pack(anchor="w")

        self.canvas = c = tk.Canvas(self, width=1, height=1, bg=PAGE, highlightthickness=0)
        c.pack(fill="both", expand=True)
        self.video = c.create_image(0, 0, anchor="nw")
        self.message = c.create_text(0, 0, justify="center", font=(FONT, 12), fill=MUTED)
        self.shadow = c.create_rectangle(0, 0, 0, 0, width=4, outline="#172938", tags="roi")
        self.outline = c.create_rectangle(0, 0, 0, 0, width=2, outline="#77f3d0", tags="roi")
        self.handles = [c.create_rectangle(0, 0, 0, 0, fill=WHITE, outline="#144c45", tags="roi")
                        for _ in range(4)]
        c.bind("<Configure>", self._resize)
        c.bind("<Motion>", self._hover)
        c.bind("<ButtonPress-1>", self._press)
        c.bind("<B1-Motion>", self._motion)
        c.bind("<ButtonRelease-1>", self._release)
        self.clear("Mở Iriun trên điện thoại, dùng cùng Wi-Fi với PC rồi bấm Bật camera.")

    def clear(self, text):
        self.frame = self.photo = self.image_rect = self.drag = None
        self.shares = None
        self.last_read = 0
        self.canvas.itemconfigure(self.video, image="")
        self.canvas.itemconfigure("roi", state="hidden")
        self.canvas.itemconfigure(self.message, text=text, state="normal")
        self.canvas.configure(cursor="")
        self.breakdown.configure(text="—")
        self._draw_shares()

    def _resize(self, event):
        self.canvas.coords(self.message, event.width / 2, event.height / 2)
        self.canvas.itemconfigure(self.message, width=max(1, event.width - 24))
        if self.frame is not None:
            self._draw_frame()

    def show_frame(self, frame):
        self.frame = frame
        self.canvas.itemconfigure(self.message, state="hidden")
        self._draw_frame()
        self._measure()

    def _draw_frame(self):
        c = self.canvas
        width, height = c.winfo_width(), c.winfo_height()
        factor = min(1, width / self.frame.width, height / self.frame.height)
        w, h = max(1, round(self.frame.width * factor)), max(1, round(self.frame.height * factor))
        x, y = (width - w) // 2, (height - h) // 2
        shown = self.frame if self.frame.size == (w, h) else self.frame.resize((w, h), Image.Resampling.BILINEAR)
        self.photo = ImageTk.PhotoImage(shown, master=c)
        c.itemconfigure(self.video, image=self.photo)
        if self.image_rect != (x, y, w, h):
            self.image_rect = (x, y, w, h)
            self.drag = None
            c.coords(self.video, x, y)
            self._draw_box()

    def _bounds(self):
        x, y, w, h = self.image_rect
        l, t, r, b = self.box
        return x + l*w, y + t*h, x + r*w, y + b*h

    def _draw_box(self):
        l, t, r, b = self._bounds()
        for item in (self.shadow, self.outline):
            self.canvas.coords(item, l, t, r, b)
        for item, (x, y) in zip(self.handles, ((l, t), (r, t), (r, b), (l, b))):
            self.canvas.coords(item, x-4, y-4, x+4, y+4)
        self.canvas.itemconfigure("roi", state="normal")

    def _hit(self, x, y):
        if self.image_rect is None:
            return ""
        l, t, r, b = self._bounds()
        if not (l-6 <= x <= r+6 and t-6 <= y <= b+6):
            ix, iy, w, h = self.image_rect
            return "draw" if ix <= x < ix+w and iy <= y < iy+h else ""
        vertical = "n" if abs(y-t) <= 6 else "s" if abs(y-b) <= 6 else ""
        horizontal = "w" if abs(x-l) <= 6 else "e" if abs(x-r) <= 6 else ""
        return vertical + horizontal or "move"

    def _hover(self, event):
        cursors = {"move": "fleur", "draw": "crosshair", "n": "size_ns", "s": "size_ns", "w": "size_we", "e": "size_we",
                   "nw": "size_nw_se", "se": "size_nw_se", "ne": "size_ne_sw", "sw": "size_ne_sw"}
        self.canvas.configure(cursor=cursors.get(self._hit(event.x, event.y), ""))

    def _press(self, event):
        action = self._hit(event.x, event.y)
        if action:
            self.drag = action, event.x, event.y, self.box

    def _motion(self, event):
        if self.drag is None:
            return
        action, x, y, (l, t, r, b) = self.drag
        ix, iy, w, h = self.image_rect
        dx, dy = (event.x - x) / w, (event.y - y) / h
        min_w, min_h = min(1, 18 / w), min(1, 18 / h)
        if action == "draw":
            x0, y0 = (x-ix)/w, (y-iy)/h
            x1, y1 = max(0, min(1, x0+dx)), max(0, min(1, y0+dy))
            if abs(x1-x0) < min_w or abs(y1-y0) < min_h:
                return
            self.box = min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1)
        elif action == "move":
            dx, dy = max(-l, min(1-r, dx)), max(-t, min(1-b, dy))
            self.box = max(0, l+dx), max(0, t+dy), min(1, r+dx), min(1, b+dy)
        else:
            if "w" in action:
                l = max(0, min(r-min_w, l+dx))
            if "e" in action:
                r = min(1, max(l+min_w, r+dx))
            if "n" in action:
                t = max(0, min(b-min_h, t+dy))
            if "s" in action:
                b = min(1, max(t+min_h, b+dy))
            self.box = l, t, r, b
        self._draw_box()
        self._measure()

    def _release(self, event):
        if self.drag is not None:
            self._motion(event)
            self.drag = None
            self._measure(force=True)
            self._hover(event)

    def _measure(self, force=False):
        now = monotonic()
        if not force and now - self.last_read < 0.12:
            return
        self.last_read = now
        shares = color_shares(self.frame, self.box)
        if shares != self.shares:
            self.shares = shares
            ranked = self._draw_shares()
            self.breakdown.configure(text="    ·    ".join(
                f"{COLORS[i][0]} {shares[i] // 10},{shares[i] % 10}%" for i in ranked if shares[i]))

    def _draw_shares(self):
        shares = self.shares or (0,) * len(COLORS)
        ranked = sorted(range(len(COLORS)), key=shares.__getitem__, reverse=True)
        x = 0
        for i in ranked:
            end = x + self.bar.winfo_width() * shares[i] / 1000
            self.bar.coords(self.segments[i], round(x), 0, round(end), 8)
            self.bar.itemconfigure(self.segments[i], state="normal" if shares[i] else "hidden")
            x = end
        return ranked

    def detected_target_color(self, min_share=200):
        return classify_red_blue(self.shares, min_share=min_share)
