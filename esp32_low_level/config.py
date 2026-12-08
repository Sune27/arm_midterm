"""
config.py - Cau hinh phan cung va gioi han an toan (viet theo huong thu tuc).
"""

# --- Bus I2C (PCA9685 + OLED SSD1306) ---
I2C_SDA_PIN = 21
I2C_SCL_PIN = 22
I2C_FREQ_HZ = 400000
PCA9685_ADDR = 0x40
PWM_FREQ_HZ = 50

# --- Man hinh OLED 0.96 inch I2C 128x64 (SSD1306) ---
OLED_ADDR = 0x3C
OLED_WIDTH = 128
OLED_HEIGHT = 64
OLED_UPDATE_MS = 200

# --- Do rong xung servo (microseconds) ---
SERVO_MIN_US = 500
SERVO_MAX_US = 2500

# --- 6 khop servo (J1 -> J6) ---
NUM_JOINTS = 6
SERVO_CHANNELS = (0, 3, 4, 7, 8, 11)
SERVO_INVERTED = (False, True, True, False, False, False)

# Gioi han goc an toan [min_deg, max_deg] cho tung khop
JOINT_LIMITS = (
    (0.0, 180.0),    # J1: Base (Xoay de)
    (50.0, 130.0),   # J2: Shoulder (Vai)
    (25.0, 130.0),   # J3: Elbow (Khuyu)
    (10.0, 120.0),   # J4: Wrist Pitch (Co tay len/xuong)
    (0.0, 180.0),    # J5: Wrist Roll (Xoay co tay)
    (20.0, 70.0),    # J6: Gripper (Kep: 20 mo -> 70 max)
)

# Che do dong/mo kep J6
GRIPPER_OPEN_DEG = 20.0
GRIPPER_CLOSE_DEG = 50.0

# --- Cau hinh Home khi khoi dong ---
BOOT_INIT_STEP_DELAY_MS = 1000  # Gian cach cap xung tung khop luc moi bat nguon (ms)

# Vi tri Home chuan cua he thong (dung khi khoi dong, nut SW2, lenh HOME va sau chu trinh AUTO)
HOME_ANGLES = (100.0, 125.0, 125.0, 85.0, 180.0, GRIPPER_OPEN_DEG)

# --- Cam bien sieu am RCWL-1601 ---
RCWL_TRIG_PIN = 27
RCWL_ECHO_PIN = 14
DETECT_MIN_CM = 13.0
DETECT_MAX_CM = 18.0

# --- 2 Module Joystick HW-504 ---
# Joystick 1: Truc X1 (32) chon khop (J1 <-> J6), nut SW1 (33) doi che do
JOY1_X_PIN = 32
BTN1_SW_PIN = 33

# Joystick 2: Truc X2 (25) chinh goc khop dang chon, nut SW2 (26) ve Home (khoa lenh toi khi ve du)
JOY2_X_PIN = 25
BTN2_SW_PIN = 26

# Nguong ADC 12-bit (0..4095): chi nhan khi gat toi da (raw < 248 hoac raw > 3848)
JOY_CENTER = 2048
JOY_DEADZONE = 1800
JOY_STEP_DEG = 1.0

# --- Kich ban Auto Pick-and-Place (AUTO gat Joystick 2 & VISION phan loai mau RED/BLUE) ---
# Moi buoc: (danh sach 6 goc [J1..J6], thoi gian di chuyen ms) - CHI THAY DOI 1 KHOP MOI BUOC
# Sau buoc cuoi cung, tay may se tu dong ve Home tuan tu (J1 -> J2 -> J6 -> J3 -> J4 -> J5)
AUTO_STEP_PAUSE_MS = 500
AUTO_PICK_STEPS = (
    (HOME_ANGLES, 1000),                                            # 1. [HOME] Ve vi tri Home
    ((100.0, 125.0, 125.0, 63.0, 180.0, GRIPPER_OPEN_DEG), 1000),   # 2. [J4] Ha co tay xuong 63
    ((100.0, 75.0, 125.0, 63.0, 180.0, GRIPPER_OPEN_DEG), 1000),    # 3. [J2] Ha vai xuong 75
    ((100.0, 75.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),   # 4. [J6] Dong kep gap vat
    ((100.0, 110.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),  # 5. [J2] Nhac vai len 110
)

AUTO_PLACE_STEPS = {
    "RED": (
        ((30.0, 110.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),   # 6. [J1] Xoay de sang 30 (RED)
        ((30.0, 95.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),    # 7. [J2] Ha vai xuong 95 (diem tha)
        ((30.0, 95.0, 125.0, 70.0, 180.0, GRIPPER_CLOSE_DEG), 1000),    # 8. [J4] Chinh co tay len 70
        ((30.0, 95.0, 125.0, 70.0, 180.0, GRIPPER_OPEN_DEG), 1000),     # 9. [J6] Mo kep tha vat
    ),
    "BLUE": (
        ((140.0, 110.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),  # 6. [J1] Xoay de sang 140 (BLUE)
        ((140.0, 95.0, 125.0, 63.0, 180.0, GRIPPER_CLOSE_DEG), 1000),   # 7. [J2] Ha vai xuong 95 (diem tha)
        ((140.0, 95.0, 125.0, 70.0, 180.0, GRIPPER_CLOSE_DEG), 1000),   # 8. [J4] Chinh co tay len 70
        ((140.0, 95.0, 125.0, 70.0, 180.0, GRIPPER_OPEN_DEG), 1000),    # 9. [J6] Mo kep tha vat
    ),
}

AUTO_PICK_PLACE_STEPS = AUTO_PICK_STEPS + AUTO_PLACE_STEPS["RED"]

# --- Cac che do hoat dong ---
MODES = ("JOYSTICK", "AUTO", "PC_LINK", "VISION")
