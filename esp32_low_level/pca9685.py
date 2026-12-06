"""
pca9685.py - Driver OOP dieu khien IC tao xung PWM 12-bit PCA9685 qua I2C.
"""

import time

_REG_MODE1 = 0x00
_REG_PRESCALE = 0xFE
_REG_LED0_ON_L = 0x06
_REG_ALL_LED_OFF_H = 0xFD


class PCA9685:
    """Driver I2C cho mach mo rong 16 kenh PWM PCA9685."""

    def __init__(self, i2c, address=0x40, freq_hz=50):
        self.i2c = i2c
        self.address = address
        self.freq_hz = freq_hz
        self._buf1 = bytearray(1)
        self._buf4 = bytearray(4)
        self.reset()
        self.set_freq(freq_hz)

    def _write_reg(self, reg, value):
        self._buf1[0] = value & 0xFF
        self.i2c.writeto_mem(self.address, reg, self._buf1)

    def _read_reg(self, reg):
        return self.i2c.readfrom_mem(self.address, reg, 1)[0]

    def reset(self):
        """Khoi dong lai PCA9685 (ke ca khi bi ket EXTCLK) voi che do Auto-Increment."""
        try:
            self.i2c.writeto(0x00, b"\x06")  # I2C General Call Software Reset
            time.sleep_ms(5)
        except OSError:
            pass
        self._write_reg(_REG_MODE1, 0x20)
        time.sleep_ms(5)

    def set_freq(self, freq_hz=50):
        """Dat tan so PWM (mac dinh 50 Hz cho servo RC)."""
        self.freq_hz = int(freq_hz)
        prescale = int(round(25000000.0 / (4096.0 * self.freq_hz)) - 1)
        old_mode = self._read_reg(_REG_MODE1)
        self._write_reg(_REG_MODE1, (old_mode & 0x7F) | 0x10)  # SLEEP
        self._write_reg(_REG_PRESCALE, prescale)
        self._write_reg(_REG_MODE1, old_mode)
        time.sleep_ms(5)
        self._write_reg(_REG_MODE1, old_mode | 0xA0)  # RESTART + Auto-Increment

    def set_pwm(self, channel, on_count, off_count):
        """Ghi truc tiep gia tri bat/tat 12-bit cho 1 kenh."""
        reg = _REG_LED0_ON_L + 4 * int(channel)
        self._buf4[0] = on_count & 0xFF
        self._buf4[1] = (on_count >> 8) & 0x1F
        self._buf4[2] = off_count & 0xFF
        self._buf4[3] = (off_count >> 8) & 0x1F
        self.i2c.writeto_mem(self.address, reg, self._buf4)

    def set_pulse_us(self, channel, pulse_us, phase_offset=0):
        """Chuyen doi do rong xung (us) thanh PWM 12-bit, ho tro lech pha giam sut ap."""
        period_us = 1000000.0 / float(self.freq_hz)
        duty = int(round((float(pulse_us) / period_us) * 4096.0))
        if duty <= 0:
            self.set_pwm(channel, 0, 4096)
        elif duty >= 4095:
            self.set_pwm(channel, 4096, 0)
        else:
            on_tick = int(phase_offset) % 4096
            off_tick = (on_tick + duty) % 4096
            self.set_pwm(channel, on_tick, off_tick)

    def all_off(self):
        """Ngat xung toan bo 16 kenh (dung cho E-Stop)."""
        self._write_reg(_REG_ALL_LED_OFF_H, 0x10)
