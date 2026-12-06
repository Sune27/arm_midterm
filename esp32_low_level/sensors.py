"""
sensors.py - Cac lop OOP doc cam bien sieu am RCWL-1601 va 2 Joystick HW-504.
"""

import time
from machine import ADC, Pin, time_pulse_us

from config import (
    DETECT_MAX_CM,
    DETECT_MIN_CM,
    JOY_CENTER,
    JOY_DEADZONE,
)


class UltrasonicSensor:
    """Cam bien khoang cach sieu am RCWL-1601 co loc trung vi."""

    def __init__(self, trig_pin, echo_pin):
        self.trig = Pin(trig_pin, Pin.OUT)
        self.echo = Pin(echo_pin, Pin.IN)
        self.trig.value(0)
        self._samples = []
        self._last_read_ms = 0

    def _measure_once_cm(self):
        self.trig.value(0)
        time.sleep_us(4)
        self.trig.value(1)
        time.sleep_us(10)
        self.trig.value(0)

        duration = time_pulse_us(self.echo, 1, 30000)
        if duration <= 0:
            return None
        return (duration * 0.0343) / 2.0

    def read_cm(self):
        """Doc khoang cach (cm) voi cua so truot 5 mau loc nhieu."""
        now = time.ticks_ms()
        if time.ticks_diff(now, self._last_read_ms) < 60:
            if self._samples:
                return sorted(self._samples)[len(self._samples) // 2]
            return None

        self._last_read_ms = now
        dist = self._measure_once_cm()
        if dist is not None and 0.5 <= dist <= 400.0:
            self._samples.append(dist)
            if len(self._samples) > 5:
                self._samples.pop(0)

        if not self._samples:
            return None
        return round(sorted(self._samples)[len(self._samples) // 2], 1)

    def is_object_detected(self):
        """Tra ve (detected: bool, distance_cm: float | None)."""
        dist = self.read_cm()
        if dist is None:
            return False, None
        return (DETECT_MIN_CM <= dist <= DETECT_MAX_CM), dist


class JoystickAxis:
    """Doc 1 truc analog cua module HW-504, tra ve huong -1, 0, hoac +1."""

    def __init__(self, adc_pin, center=JOY_CENTER, deadzone=JOY_DEADZONE):
        self.adc = ADC(Pin(adc_pin))
        self.adc.atten(ADC.ATTN_11DB)  # Dai do 0..3.3V (0..4095)
        self.center = center
        self.deadzone = deadzone
        self._last_dir = 0

    def read_direction(self):
        """Tra ve -1 (xuong/giam), 0 (o giua), +1 (len/tang)."""
        raw = self.adc.read()
        diff = raw - self.center
        if diff > self.deadzone:
            return 1
        if diff < -self.deadzone:
            return -1
        return 0

    def read_edge_direction(self):
        """Chi tra ve -1 hoac +1 mot lan khi moi gat qua nguong (dung de chon khop)."""
        direction = self.read_direction()
        if direction != 0 and self._last_dir == 0:
            self._last_dir = direction
            return direction
        if direction == 0:
            self._last_dir = 0
        return 0


class Button:
    """Nut bam SW tren HW-504 co chong doi phim bang phan mem."""

    def __init__(self, pin_num, debounce_ms=200):
        self.pin = Pin(pin_num, Pin.IN, Pin.PULL_UP)
        self.debounce_ms = debounce_ms
        self._last_press_ms = 0
        self._was_pressed = False

    def is_pressed_edge(self):
        """Tra ve True dung 1 lan moi khi nguoi dung nhan nut."""
        pressed = (self.pin.value() == 0)
        now = time.ticks_ms()
        if pressed and not self._was_pressed:
            if time.ticks_diff(now, self._last_press_ms) >= self.debounce_ms:
                self._last_press_ms = now
                self._was_pressed = True
                return True
        elif not pressed:
            self._was_pressed = False
        return False
