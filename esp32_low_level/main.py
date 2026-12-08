"""
main.py - Chuong trinh chinh tren ESP32 (viet theo huong thu tuc, goi cac lop OOP).
"""

import time
from machine import I2C, Pin

import config as cfg
from oled import DistanceDisplay
from pca9685 import PCA9685
from sensors import Button, JoystickAxis, UltrasonicSensor
from serial_link import SerialLink
from servo_arm import ServoArm


def _drain_auto_inputs(arm, link, btn_mode, btn_home, joy_select, joy_angle):
    """Xa nut bam/joystick va chi cho phep lenh ESTOP tu PC trong luc chay AUTO."""
    btn_mode.is_pressed_edge()
    btn_home.is_pressed_edge()
    joy_select.read_edge_direction()
    joy_angle.read_edge_direction()
    while True:
        cmd = link.read_command()
        if cmd is None:
            return False
        if cmd.get("cmd") == "ESTOP":
            arm.estop()
            link.send_event("ESTOP")
            return True


def _format_auto_detail(current_angles, target_angles):
    """Tao chuoi hien thi cho tung buoc AUTO: 'HOME' hoac 'J2 125->78'."""
    if tuple(target_angles) == cfg.HOME_ANGLES:
        return "HOME"
    changed = [
        i for i in range(len(target_angles))
        if abs(target_angles[i] - current_angles[i]) >= 0.5
    ]
    if not changed:
        return "HOLD"
    idx = changed[0]
    return "J{} {}->{}".format(
        idx + 1,
        int(round(current_angles[idx])),
        int(round(target_angles[idx])),
    )


def run_auto_sequence(
    arm,
    link,
    oled,
    state,
    btn_mode,
    btn_home,
    joy_select,
    joy_angle,
    steps=None,
    title="AUTO RUNNING",
    color=None,
):
    """Chay kich ban gap-tha, cap nhat tien trinh len OLED cho toi khi ve Home xong."""
    seq = cfg.AUTO_PICK_PLACE_STEPS if steps is None else steps
    state["detected"] = True
    start_payload = {
        "mode": state["mode"],
        "angles": arm.get_angles(),
        "distance_cm": state.get("distance_cm"),
        "detected": True,
    }
    if color is not None:
        start_payload["color"] = color
    link.send_event("AUTO_START", **start_payload)
    last_sync_ms = time.ticks_ms()
    total_steps = len(seq)
    total_units = total_steps + 1  # +1 cho buoc ve Home cuoi

    for step_idx, (angles, dur_ms) in enumerate(seq, 1):
        if arm.is_estopped():
            return
        detail = _format_auto_detail(arm.get_angles(), angles)
        oled.show_auto(
            "STEP {}/{}".format(step_idx, total_steps),
            detail,
            float(step_idx) / float(total_units),
            title=title,
        )
        arm.move_to(angles, dur_ms)
        while arm.update():
            if _drain_auto_inputs(arm, link, btn_mode, btn_home, joy_select, joy_angle):
                return
            now_ms = time.ticks_ms()
            if time.ticks_diff(now_ms, last_sync_ms) >= 150:
                link.send_event("ANGLES_UPDATED", angles=arm.get_angles())
                last_sync_ms = now_ms
            time.sleep_ms(20)

        link.send_event("ANGLES_UPDATED", angles=arm.get_angles())
        last_sync_ms = time.ticks_ms()

        # Dung nghi giua cac buoc de MG996R on dinh & kep chac vat
        pause_start = time.ticks_ms()
        while time.ticks_diff(time.ticks_ms(), pause_start) < cfg.AUTO_STEP_PAUSE_MS:
            if _drain_auto_inputs(arm, link, btn_mode, btn_home, joy_select, joy_angle):
                return
            time.sleep_ms(20)

    # Ket thuc buoc tha cuoi -> tu dong ve Home tuan tu (J1 -> J2 -> J6 -> J3 -> J4 -> J5)
    if arm.move_home():
        oled.show_auto("FINISH", "HOME", 1.0, title=title)
        while arm.is_homing():
            if _drain_auto_inputs(arm, link, btn_mode, btn_home, joy_select, joy_angle):
                return
            arm.update()
            now_ms = time.ticks_ms()
            if time.ticks_diff(now_ms, last_sync_ms) >= 150:
                link.send_event("ANGLES_UPDATED", angles=arm.get_angles())
                last_sync_ms = now_ms
            time.sleep_ms(20)

    if not arm.is_estopped():
        done_payload = {"mode": state["mode"], "angles": arm.get_angles()}
        if color is not None:
            done_payload["color"] = color
        link.send_event("AUTO_DONE", **done_payload)


def handle_pc_command(cmd, arm, link, state):
    """Xu ly lenh JSON gui tu PC CMD/PowerShell."""
    if arm.is_homing():
        return

    action = cmd.get("cmd", "")

    if action == "ESTOP":
        arm.estop()
        link.send_event("ESTOP")
        return

    if action == "RESET_ESTOP":
        arm.reset_estop()
        link.send_event("ESTOP_CLEARED", mode=state["mode"], angles=arm.get_angles())
        return

    if action == "MODE":
        new_mode = cmd.get("value", "")
        if new_mode in cfg.MODES:
            state["mode"] = new_mode
            if new_mode != "VISION":
                state["pending_vision_color"] = None
            link.send_event("MODE_CHANGED", mode=new_mode)
        return

    if action == "AUTO":
        if state["mode"] == "VISION" and not arm.is_estopped():
            color = str(cmd.get("color", "")).upper()
            if color in cfg.AUTO_PLACE_STEPS:
                state["pending_vision_color"] = color
        return

    if action == "HOME":
        if state["mode"] == "PC_LINK":
            if arm.move_home(cmd.get("duration_ms", 1000), cmd.get("pause_ms", 500)):
                link.send_event("HOMING_START", source="PC", mode=state["mode"], angles=arm.get_angles())
            elif not arm.is_estopped():
                link.send_event("HOMING_DONE", mode=state["mode"], angles=arm.get_angles())
        return

    if action == "MOVE":
        if state["mode"] == "PC_LINK":
            angles = cmd.get("angles")
            dur = cmd.get("duration_ms", 1000)
            if isinstance(angles, list) and len(angles) == cfg.NUM_JOINTS:
                arm.move_to(angles, dur)
        return

    if action == "STATUS":
        link.send_event(
            "STATUS",
            mode=state["mode"],
            joint=state["selected_joint"] + 1,
            angles=arm.get_angles(),
            estop=arm.is_estopped(),
            homing=arm.is_homing(),
            distance_cm=state.get("distance_cm"),
            detected=state.get("detected", False),
        )


class _DummyPCA9685:
    """Fallback khi chua cam/cap nguon PCA9685 de RCWL-1601 va CLI van hoat dong."""

    def set_pulse_us(self, channel, pulse_us, phase_offset=0):
        pass

    def all_off(self):
        pass


def main():
    i2c = I2C(0, sda=Pin(cfg.I2C_SDA_PIN), scl=Pin(cfg.I2C_SCL_PIN), freq=cfg.I2C_FREQ_HZ)
    pca_ok = True
    try:
        pca = PCA9685(i2c, address=cfg.PCA9685_ADDR, freq_hz=cfg.PWM_FREQ_HZ)
    except OSError:
        pca_ok = False
        pca = _DummyPCA9685()
    arm = ServoArm(pca)
    oled = DistanceDisplay(
        i2c,
        addr=cfg.OLED_ADDR,
        width=cfg.OLED_WIDTH,
        height=cfg.OLED_HEIGHT,
        update_ms=cfg.OLED_UPDATE_MS,
    )

    rcwl = UltrasonicSensor(cfg.RCWL_TRIG_PIN, cfg.RCWL_ECHO_PIN)
    joy_select = JoystickAxis(cfg.JOY1_X_PIN)
    joy_angle = JoystickAxis(cfg.JOY2_X_PIN)
    btn_mode = Button(cfg.BTN1_SW_PIN)
    btn_home = Button(cfg.BTN2_SW_PIN)
    link = SerialLink()
    if not pca_ok:
        link.send_event("ERROR", message="Khong tim thay PCA9685 (I2C ENODEV) - Kiem tra day SDA(21)/SCL(22) hoac nguon")

    arm.init_home()

    init_dist = rcwl.read_cm()
    init_detected = init_dist is not None and cfg.DETECT_MIN_CM <= init_dist <= cfg.DETECT_MAX_CM
    oled.show_distance(init_dist, detected=init_detected, title="PC_LINK", force=True)

    state = {
        "mode": "PC_LINK",
        "selected_joint": 0,
        "last_auto_ms": 0,
        "distance_cm": init_dist,
        "detected": init_detected,
        "pending_vision_color": None,
    }
    last_sensor_ms = 0
    last_sent_dist = init_dist
    last_sent_detected = init_detected
    last_joy_sync_ms = 0

    link.send_event(
        "READY",
        mode=state["mode"],
        joint=state["selected_joint"] + 1,
        angles=arm.get_angles(),
        distance_cm=init_dist,
        detected=init_detected,
    )

    while True:
        now_ms = time.ticks_ms()

        # 0. Doc cam bien RCWL-1601 & kiem tra vat trong nguong 13..18 cm
        dist_cm = rcwl.read_cm()
        detected = dist_cm is not None and cfg.DETECT_MIN_CM <= dist_cm <= cfg.DETECT_MAX_CM
        state["distance_cm"] = dist_cm
        state["detected"] = detected
        if state["mode"] == "JOYSTICK":
            sel_idx = state["selected_joint"]
            oled.show_joystick(
                sel_idx + 1,
                arm.joints[sel_idx].current_deg,
                num_joints=cfg.NUM_JOINTS,
                now_ms=now_ms,
            )
        else:
            mode_titles = {"AUTO": "AUTO MODE", "VISION": "VISION MODE"}
            oled_title = mode_titles.get(state["mode"], state["mode"])
            oled.show_distance(dist_cm, now_ms, detected=detected, title=oled_title)

        dist_changed = (dist_cm != last_sent_dist) and (
            dist_cm is None or last_sent_dist is None or abs(dist_cm - last_sent_dist) >= 0.5
        )
        if (detected != last_sent_detected or dist_changed) and time.ticks_diff(now_ms, last_sensor_ms) >= 300:
            link.send_event("SENSOR", distance_cm=dist_cm, detected=detected)
            last_sensor_ms = now_ms
            last_sent_dist = dist_cm
            last_sent_detected = detected

        # 1. Khoa hoan toan moi lenh khi robot dang quay ve Home cho toi khi ve du
        if arm.is_homing():
            while link.read_command() is not None:
                pass
            btn_mode.is_pressed_edge()
            btn_home.is_pressed_edge()
            joy_select.read_edge_direction()
            arm.update()
            if not arm.is_homing():
                link.send_event("HOMING_DONE", mode=state["mode"], angles=arm.get_angles())
            elif time.ticks_diff(now_ms, last_joy_sync_ms) >= 150:
                link.send_event("ANGLES_UPDATED", angles=arm.get_angles())
                last_joy_sync_ms = now_ms
            time.sleep_ms(20)
            continue

        # 2. Luon kiem tra lenh tu PC (du o che do nao)
        cmd = link.read_command()
        if cmd:
            handle_pc_command(cmd, arm, link, state)

        # 3. Nut SW1: Doi che do JOYSTICK -> AUTO -> PC_LINK -> VISION
        if not arm.is_homing() and btn_mode.is_pressed_edge():
            idx = (cfg.MODES.index(state["mode"]) + 1) % len(cfg.MODES)
            state["mode"] = cfg.MODES[idx]
            if state["mode"] != "VISION":
                state["pending_vision_color"] = None
            link.send_event("MODE_CHANGED", mode=state["mode"], joint=state["selected_joint"] + 1)

        # 4. Nut SW2: Ve Home (khoa moi lenh cho toi khi robot ve Home du)
        if not arm.is_homing() and btn_home.is_pressed_edge():
            if not arm.is_estopped():
                if arm.move_home():
                    link.send_event("HOMING_START", source="SW2", mode=state["mode"], angles=arm.get_angles())
                else:
                    link.send_event("HOMING_DONE", mode=state["mode"], angles=arm.get_angles())

        # 5. Xu ly theo che do hien tai
        if not arm.is_estopped() and not arm.is_homing():
            if state["mode"] == "JOYSTICK":
                # Truc X1 (GPIO 32) chon khop J1 <-> J6
                j_dir = joy_select.read_edge_direction()
                if j_dir != 0:
                    state["selected_joint"] = (state["selected_joint"] + j_dir) % cfg.NUM_JOINTS
                    link.send_event(
                        "JOINT_SELECTED",
                        joint=state["selected_joint"] + 1,
                        angles=arm.get_angles(),
                    )

                # Truc X2 (GPIO 25) tang/giam goc khop dang chon
                a_dir = joy_angle.read_direction()
                if a_dir != 0:
                    arm.set_single_joint(state["selected_joint"], a_dir * cfg.JOY_STEP_DEG)
                    if time.ticks_diff(now_ms, last_joy_sync_ms) >= 150:
                        link.send_event("ANGLES_UPDATED", angles=arm.get_angles())
                        last_joy_sync_ms = now_ms

            elif state["mode"] == "AUTO":
                # Trong AUTO: khi RCWL phat hien vat trong 13..18 cm, gat het bien Joystick 2 de chay gap-tha
                if joy_angle.read_edge_direction() != 0 and state["detected"]:
                    run_auto_sequence(arm, link, oled, state, btn_mode, btn_home, joy_select, joy_angle)
                    # Ep cap nhat lai RCWL ngay sau khi gap xong
                    last_sensor_ms = time.ticks_add(time.ticks_ms(), -500)
                    last_sent_dist = None
                    last_sent_detected = None

            elif state["mode"] == "VISION":
                color = state.get("pending_vision_color")
                if color in cfg.AUTO_PLACE_STEPS:
                    state["pending_vision_color"] = None
                    steps = cfg.AUTO_PICK_STEPS + cfg.AUTO_PLACE_STEPS[color]
                    run_auto_sequence(
                        arm,
                        link,
                        oled,
                        state,
                        btn_mode,
                        btn_home,
                        joy_select,
                        joy_angle,
                        steps=steps,
                        title="VISION: " + color,
                        color=color,
                    )
                    last_sensor_ms = time.ticks_add(time.ticks_ms(), -500)
                    last_sent_dist = None
                    last_sent_detected = None

            arm.update()

        time.sleep_ms(20)


main()
