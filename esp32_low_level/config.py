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
    (10.0, 170.0),   # J4: Wrist Pitch (Co tay len/xuong)
    (0.0, 180.0),    # J5: Wrist Roll (Xoay co tay)
    (20.0, 70.0),    # J6: Gripper (Kep: 20 mo -> 70 max)
)

# Che do dong/mo kep J6
GRIPPER_OPEN_DEG = 20.0
GRIPPER_CLOSE_DEG = 52.0

# --- Cau hinh 2 muc Home khi khoi dong ---
# False: moi cam dien vao thang Home 2 | True: Home 1 -> cho on dinh -> noi suy ve Home 2
ENABLE_BOOT_HOME = False
# Home 1 (chi dung luc moi cam dien khi ENABLE_BOOT_HOME = True, hoac lenh SHUTDOWN)
BOOT_HOME_ANGLES = (90.0, 80.0, 110.0, 100.0, 90.0, GRIPPER_CLOSE_DEG)
BOOT_INIT_STEP_DELAY_MS = 1000  # Gian cach cap xung tung khop luc moi bat nguon (ms)
BOOT_STABILIZE_MS = 1000        # Thoi gian cho on dinh dien tai Home 1 truoc khi ve Home 2 (ms)
BOOT_TO_HOME_STEP_MS = 1000     # Thoi gian noi suy moi khop khi chuyen tu Home 1 -> Home 2 (ms)
BOOT_TO_HOME_PAUSE_MS = 500     # Thoi gian nghi giua cac khop khi chuyen tu Home 1 -> Home 2 (ms)

# Home 2 (Home chuan cua he thong, dung cho nut SW2, lenh HOME va sau chu trinh AUTO)
HOME_ANGLES = (90.0, 125.0, 125.0, 100.0, 90.0, GRIPPER_OPEN_DEG)

# --- Cam bien sieu am RCWL-1601 & LED bao vat ---
RCWL_TRIG_PIN = 27
RCWL_ECHO_PIN = 14
DETECT_MIN_CM = 3.0
DETECT_MAX_CM = 12.0

LED_PIN = 13
LED_DETECT_MIN_CM = 5.0
LED_DETECT_MAX_CM = 12.0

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

# --- Kich ban Auto Pick-and-Place (kich hoat bang gat Joystick 2 khi LED sang) ---
# Moi buoc: (danh sach 6 goc [J1..J6], thoi gian di chuyen ms) - CHI THAY DOI 1 KHOP MOI BUOC
# Sau buoc cuoi cung, tay may se tu dong ve Home tuan tu (J1 -> J6 -> J5 -> J4 -> J3 -> J2)
AUTO_STEP_PAUSE_MS = 400
AUTO_PICK_PLACE_STEPS = (
    ((90.0, 125.0, 100.0, 170.0, 90.0, GRIPPER_OPEN_DEG), 500),   # 1.  [J6] Dam bao mo kep o vi tri Home
    ((90.0, 125.0, 100.0, 130.0, 90.0, GRIPPER_OPEN_DEG), 900),   # 2.  [J4] Ha co tay chuan bi gap
    ((90.0, 125.0, 75.0, 130.0, 90.0, GRIPPER_OPEN_DEG), 900),    # 3.  [J3] Ha khuyu toi gan vat
    ((90.0, 95.0, 75.0, 130.0, 90.0, GRIPPER_OPEN_DEG), 1000),    # 4.  [J2] Ha vai cham vi tri gap
    ((90.0, 95.0, 75.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 600),    # 5.  [J6] Dong kep gap vat
    ((90.0, 120.0, 75.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 1000),  # 6.  [J2] Nhac vai len
    ((90.0, 120.0, 95.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 900),   # 7.  [J3] Nhac khuyu len
    ((90.0, 120.0, 95.0, 150.0, 90.0, GRIPPER_CLOSE_DEG), 800),   # 8.  [J4] Nang co tay len
    ((35.0, 120.0, 95.0, 150.0, 90.0, GRIPPER_CLOSE_DEG), 1000),  # 9.  [J1] Xoay de sang vi tri tha
    ((35.0, 120.0, 95.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 800),   # 10. [J4] Ha co tay xuong diem tha
    ((35.0, 120.0, 75.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 900),   # 11. [J3] Ha khuyu xuong diem tha
    ((35.0, 95.0, 75.0, 130.0, 90.0, GRIPPER_CLOSE_DEG), 1000),   # 12. [J2] Ha vai xuong diem tha
    ((35.0, 95.0, 75.0, 130.0, 90.0, GRIPPER_OPEN_DEG), 600),     # 13. [J6] Mo kep tha vat
    ((35.0, 120.0, 75.0, 130.0, 90.0, GRIPPER_OPEN_DEG), 1000),   # 14. [J2] Nhac vai thoat khoi vat
)

# --- Cac che do hoat dong ---
MODES = ("JOYSTICK", "AUTO", "PC_LINK")
