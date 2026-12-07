"""
oled.py - Driver SSD1306 I2C va lop OOP hien thi khoang cach RCWL-1601 (cm).
"""

import framebuf
import time
from micropython import const

SET_CONTRAST = const(0x81)
SET_ENTIRE_ON = const(0xA4)
SET_NORM_INV = const(0xA6)
SET_DISP = const(0xAE)
SET_MEM_ADDR = const(0x20)
SET_COL_ADDR = const(0x21)
SET_PAGE_ADDR = const(0x22)
SET_DISP_START_LINE = const(0x40)
SET_SEG_REMAP = const(0xA0)
SET_MUX_RATIO = const(0xA8)
SET_COM_OUT_DIR = const(0xC0)
SET_DISP_OFFSET = const(0xD3)
SET_COM_PIN_CFG = const(0xDA)
SET_DISP_CLK_DIV = const(0xD5)
SET_PRECHARGE = const(0xD9)
SET_VCOM_DESEL = const(0xDB)
SET_CHARGE_PUMP = const(0x8D)


class SSD1306_I2C(framebuf.FrameBuffer):
    """Driver nhe cho man hinh OLED 0.96 inch I2C 128x64 (SSD1306)."""

    def __init__(self, width, height, i2c, addr=0x3C, external_vcc=False):
        self.width = width
        self.height = height
        self.i2c = i2c
        self.addr = addr
        self.external_vcc = external_vcc
        self.pages = self.height // 8
        self.buffer = bytearray(self.pages * self.width)
        self.temp = bytearray(2)
        self.write_list = [b"\x40", None]
        super().__init__(self.buffer, self.width, self.height, framebuf.MONO_VLSB)
        self.init_display()

    def init_display(self):
        for cmd in (
            SET_DISP | 0x00,
            SET_MEM_ADDR,
            0x00,
            SET_DISP_START_LINE | 0x00,
            SET_SEG_REMAP | 0x01,
            SET_MUX_RATIO,
            self.height - 1,
            SET_COM_OUT_DIR | 0x08,
            SET_DISP_OFFSET,
            0x00,
            SET_COM_PIN_CFG,
            0x02 if self.width > 2 * self.height else 0x12,
            SET_DISP_CLK_DIV,
            0x80,
            SET_PRECHARGE,
            0x22 if self.external_vcc else 0xF1,
            SET_VCOM_DESEL,
            0x30,
            SET_CONTRAST,
            0xFF,
            SET_ENTIRE_ON,
            SET_NORM_INV,
            SET_CHARGE_PUMP,
            0x10 if self.external_vcc else 0x14,
            SET_DISP | 0x01,
        ):
            self.write_cmd(cmd)
        self.fill(0)
        self.show()

    def write_cmd(self, cmd):
        self.temp[0] = 0x80
        self.temp[1] = cmd
        self.i2c.writeto(self.addr, self.temp)

    def write_data(self, buf):
        self.write_list[1] = buf
        self.i2c.writevto(self.addr, self.write_list)

    def show(self):
        self.write_cmd(SET_COL_ADDR)
        self.write_cmd(0)
        self.write_cmd(self.width - 1)
        self.write_cmd(SET_PAGE_ADDR)
        self.write_cmd(0)
        self.write_cmd(self.pages - 1)
        self.write_data(self.buffer)


class DistanceDisplay:
    """Hien thi khoang cach RCWL-1601 (cm) chu lon len OLED 128x64."""

    def __init__(self, i2c, addr=0x3C, width=128, height=64, update_ms=200):
        self.width = width
        self.height = height
        self.update_ms = update_ms
        self._last_state = None
        self._last_update_ms = 0
        self._char_buf = bytearray(8)
        self._char_fb = framebuf.FrameBuffer(self._char_buf, 8, 8, framebuf.MONO_HLSB)
        self.oled = None

        try:
            self.oled = SSD1306_I2C(width, height, i2c, addr=addr)
        except OSError:
            self.oled = None

    def is_ready(self):
        return self.oled is not None

    def _draw_scaled_text(self, text, x, y, scale=2):
        step = 8 * scale
        for idx, ch in enumerate(text):
            self._char_fb.fill(0)
            self._char_fb.text(ch, 0, 0, 1)
            base_x = x + idx * step
            for row in range(8):
                for col in range(8):
                    if self._char_fb.pixel(col, row):
                        self.oled.fill_rect(
                            base_x + col * scale,
                            y + row * scale,
                            scale,
                            scale,
                            1,
                        )

    def _format_distance(self, dist_cm):
        if dist_cm is None:
            return "--- cm"
        text = "{:.1f} cm".format(dist_cm)
        if len(text) * 16 > self.width:
            text = "{:.0f} cm".format(dist_cm)
        return text

    def show_distance(self, dist_cm, now_ms=None, detected=False, force=False):
        if self.oled is None:
            return

        if now_ms is None:
            now_ms = time.ticks_ms()

        if not force and time.ticks_diff(now_ms, self._last_update_ms) < self.update_ms:
            return

        text = self._format_distance(dist_cm)
        is_detected = bool(detected)
        state = (text, is_detected)
        if not force and state == self._last_state:
            return

        self._last_update_ms = now_ms
        self._last_state = state

        try:
            self.oled.fill(0)
            title = "KHOANG CACH"
            title_x = max(0, (self.width - len(title) * 8) // 2)
            self.oled.text(title, title_x, 4, 1)
            self.oled.hline(0, 15, self.width, 1)

            scale = 2
            text_w = len(text) * 8 * scale
            text_x = max(0, (self.width - text_w) // 2)
            self._draw_scaled_text(text, text_x, 22, scale=scale)

            if is_detected:
                msg = "PHAT HIEN VAT"
                msg_w = len(msg) * 8
                msg_x = max(0, (self.width - msg_w) // 2)
                self.oled.fill_rect(6, 46, self.width - 12, 14, 1)
                self.oled.text(msg, msg_x, 49, 0)

            self.oled.show()
        except OSError:
            pass
