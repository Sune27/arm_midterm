"""
servo_arm.py - Lop OOP quan ly 6 khop servo va noi suy chuyen dong muot.
"""

import math
import time

from config import (
    BOOT_HOME_ANGLES,
    BOOT_INIT_STEP_DELAY_MS,
    GRIPPER_CLOSE_DEG,
    GRIPPER_OPEN_DEG,
    HOME_ANGLES,
    JOINT_LIMITS,
    NUM_JOINTS,
    SERVO_CHANNELS,
    SERVO_INVERTED,
    SERVO_MAX_US,
    SERVO_MIN_US,
)

HOME_ORDER = (0, 1, 5, 2, 3, 4)          # Thu tu ve Home: J1 -> J2 -> J6 -> J3 -> J4 -> J5
BOOT_TO_HOME_ORDER = (0, 1, 2, 3, 4, 5)  # Thu tu tu Boot Home -> Home: J1 -> J2 -> J3 -> J4 -> J5 -> J6


class Joint:
    """Dai dien cho 1 khop servo voi gioi han an toan va trang thai goc."""

    def __init__(self, index, channel, min_deg, max_deg, home_deg, inverted=False):
        self.index = index
        self.channel = channel
        self.min_deg = float(min_deg)
        self.max_deg = float(max_deg)
        self.home_deg = float(home_deg)
        self.inverted = bool(inverted)

        self.current_deg = self.clamp(home_deg)
        self.start_deg = self.current_deg
        self.target_deg = self.current_deg

    def clamp(self, angle_deg):
        """Gioi han goc nam trong khoang an toan co khi."""
        val = float(angle_deg)
        if val < self.min_deg:
            return self.min_deg
        if val > self.max_deg:
            return self.max_deg
        return val

    def to_pulse_us(self, angle_deg):
        """Quy doi goc (do) sang do rong xung (us)."""
        clamped = self.clamp(angle_deg)
        physical = (180.0 - clamped) if self.inverted else clamped
        return SERVO_MIN_US + (physical / 180.0) * (SERVO_MAX_US - SERVO_MIN_US)


class ServoArm:
    """Dieu khien dong bo 6 khop servo qua PCA9685 voi noi suy tuyen tinh."""

    def __init__(self, pca9685):
        self.pca = pca9685
        self.joints = [
            Joint(
                index=i,
                channel=SERVO_CHANNELS[i],
                min_deg=JOINT_LIMITS[i][0],
                max_deg=JOINT_LIMITS[i][1],
                home_deg=HOME_ANGLES[i],
                inverted=SERVO_INVERTED[i],
            )
            for i in range(NUM_JOINTS)
        ]
        self._moving = False
        self._move_start_ms = 0
        self._move_duration_ms = 0
        self._estopped = False
        self._homing = False
        self._home_queue = []
        self._home_targets = None
        self._home_step_ms = 600
        self._home_pause_ms = 500
        self._home_pausing = False
        self._home_pause_start_ms = 0

    def init_home(self, angles=None, step_delay_ms=BOOT_INIT_STEP_DELAY_MS):
        """Khoi dong tuan tu tung khop (J1 -> J6 -> J5 -> J4 -> J3 -> J2) ve Home 1 (BOOT_HOME_ANGLES)."""
        self._estopped = False
        boot_angles = BOOT_HOME_ANGLES if angles is None else angles
        delay = max(0, int(step_delay_ms))
        for idx in HOME_ORDER:
            joint = self.joints[idx]
            val = self._normalize_gripper(boot_angles[idx]) if idx == NUM_JOINTS - 1 else boot_angles[idx]
            self._write_joint(joint, val)
            joint.start_deg = joint.current_deg
            joint.target_deg = joint.current_deg
            if delay > 0:
                time.sleep_ms(delay)

    def _write_joint(self, joint, angle_deg):
        joint.current_deg = joint.clamp(angle_deg)
        pulse = joint.to_pulse_us(joint.current_deg)
        # Lech pha moi kenh 600 ticks (~3ms) de 6 servo khong hut dong cung luc
        self.pca.set_pulse_us(joint.channel, pulse, phase_offset=joint.index * 600)

    @staticmethod
    def _normalize_gripper(angle_deg):
        """Ep J6 chi nhan 2 trang thai OPEN hoac CLOSE."""
        mid = (GRIPPER_OPEN_DEG + GRIPPER_CLOSE_DEG) / 2.0
        return GRIPPER_OPEN_DEG if float(angle_deg) < mid else GRIPPER_CLOSE_DEG

    def set_single_joint(self, joint_idx, delta_deg):
        """Chinh nhanh 1 khop theo buoc goc (dung cho Joystick)."""
        if self._estopped or self._homing or not (0 <= joint_idx < NUM_JOINTS):
            return
        self._home_queue = []
        self._home_pausing = False
        self._moving = False
        joint = self.joints[joint_idx]
        if joint_idx == NUM_JOINTS - 1:
            new_angle = GRIPPER_OPEN_DEG if delta_deg < 0 else GRIPPER_CLOSE_DEG
        else:
            new_angle = joint.clamp(joint.current_deg + delta_deg)
        if abs(new_angle - joint.current_deg) >= 0.1:
            self._write_joint(joint, new_angle)

    def _start_move_to(self, target_angles, duration_ms):
        """Noi suy noi bo khong xoa hang doi Home."""
        dur = max(0, int(duration_ms))
        for i, joint in enumerate(self.joints):
            joint.start_deg = joint.current_deg
            val = self._normalize_gripper(target_angles[i]) if i == NUM_JOINTS - 1 else target_angles[i]
            joint.target_deg = joint.clamp(val)

        if dur == 0:
            for joint in self.joints:
                self._write_joint(joint, joint.target_deg)
            self._moving = False
        else:
            self._move_start_ms = time.ticks_ms()
            self._move_duration_ms = dur
            self._moving = True

    def move_to(self, target_angles, duration_ms=1000):
        """Bat dau noi suy muot (ease-in-out) toi 6 goc muc tieu trong khoang duration_ms."""
        if self._estopped or self._homing:
            return
        self._home_queue = []
        self._home_pausing = False
        self._start_move_to(target_angles, duration_ms)

    def _start_next_home_step(self):
        """Bat dau buoc ve Home cho khop tiep theo trong hang doi (J1 -> J6 -> J5 -> J4 -> J3 -> J2)."""
        if self._home_queue:
            idx = self._home_queue.pop(0)
            joint = self.joints[idx]
            target = [j.current_deg for j in self.joints]
            target[idx] = self._home_targets[idx] if self._home_targets is not None else joint.home_deg
            self._start_move_to(target, self._home_step_ms)
            return True
        self._home_targets = None
        self._moving = False
        return False

    def _move_sequential_to(self, target_angles, duration_ms=1000, pause_ms=500, order=HOME_ORDER):
        """Dua tay may lan luot ve bo 6 goc muc tieu theo thu tu order chi dinh."""
        if self._estopped or self._homing:
            return False
        self._home_step_ms = max(150, int(duration_ms))
        self._home_pause_ms = max(0, int(pause_ms))
        self._home_pausing = False
        targets = []
        for i, joint in enumerate(self.joints):
            val = self._normalize_gripper(target_angles[i]) if i == NUM_JOINTS - 1 else target_angles[i]
            targets.append(joint.clamp(val))
        self._home_targets = targets
        self._home_queue = [
            i for i in order
            if abs(self.joints[i].current_deg - targets[i]) >= 0.5
        ]
        if not self._home_queue:
            self._home_targets = None
            self._homing = False
            return False
        self._homing = True
        self._start_next_home_step()
        return True

    def move_home(self, duration_ms=1000, pause_ms=500):
        """Dua tay may lan luot ve vi tri Home 2 (HOME_ANGLES) theo thu tu J1 -> J2 -> J6 -> J3 -> J4 -> J5."""
        return self._move_sequential_to([j.home_deg for j in self.joints], duration_ms, pause_ms, order=HOME_ORDER)

    def move_home_from_boot(self, duration_ms=1000, pause_ms=500):
        """Dua tay may tu Boot Home -> Home 2 theo thu tu J1 -> J2 -> J3 -> J4 -> J5 -> J6."""
        return self._move_sequential_to(
            [j.home_deg for j in self.joints], duration_ms, pause_ms, order=BOOT_TO_HOME_ORDER
        )

    def move_boot_home(self, duration_ms=1000, pause_ms=500):
        """Dua tay may lan luot ve vi tri Home 1 (BOOT_HOME_ANGLES) de chuan bi rut dien."""
        return self._move_sequential_to(BOOT_HOME_ANGLES, duration_ms, pause_ms, order=HOME_ORDER)

    def update(self):
        """Cap nhat 1 buoc noi suy tuyen tinh (goi lien tuc trong vong lap chinh)."""
        if self._estopped:
            return False

        if self._home_pausing:
            if time.ticks_diff(time.ticks_ms(), self._home_pause_start_ms) < self._home_pause_ms:
                return True
            self._home_pausing = False
            return self._start_next_home_step()

        if not self._moving:
            return False

        elapsed = time.ticks_diff(time.ticks_ms(), self._move_start_ms)
        if elapsed >= self._move_duration_ms:
            for joint in self.joints:
                self._write_joint(joint, joint.target_deg)
            if self._home_queue:
                if self._home_pause_ms > 0:
                    self._moving = False
                    self._home_pausing = True
                    self._home_pause_start_ms = time.ticks_ms()
                    return True
                return self._start_next_home_step()
            self._moving = False
            self._homing = False
            return False

        t = float(elapsed) / float(self._move_duration_ms)
        # Noi suy Cosine Ease-in-out (S-curve): khoi dong em, ham toc muot de giam giat MG996R
        ratio = 0.5 * (1.0 - math.cos(math.pi * t))
        for joint in self.joints:
            angle = joint.start_deg + (joint.target_deg - joint.start_deg) * ratio
            self._write_joint(joint, angle)
        return True

    def is_moving(self):
        return self._moving or self._home_pausing

    def is_homing(self):
        return self._homing

    def estop(self):
        """Dung khan cap: ngat xung toan bo servo."""
        self._estopped = True
        self._moving = False
        self._homing = False
        self._home_queue = []
        self._home_pausing = False
        self.pca.all_off()

    def reset_estop(self):
        """Giai tru E-Stop va giu nguyen goc hien tai."""
        self._estopped = False
        for joint in self.joints:
            self._write_joint(joint, joint.current_deg)

    def is_estopped(self):
        return self._estopped

    def get_angles(self):
        return [round(j.current_deg, 1) for j in self.joints]
