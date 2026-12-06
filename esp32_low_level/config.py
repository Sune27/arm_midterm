"""
config.py - Cau hinh phan cung va gioi han an toan (viet theo huong thu tuc).
"""

# --- Bus I2C (PCA9685) ---
I2C_SDA_PIN = 21
I2C_SCL_PIN = 22
I2C_FREQ_HZ = 400000
PCA9685_ADDR = 0x40
PWM_FREQ_HZ = 50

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
    (20.0, 100.0),   # J6: Gripper (Kep: 20 mo -> 100 dong)
)

# Che do dong/mo kep J6 (chi 2 trang thai OPEN / CLOSE)
GRIPPER_OPEN_DEG = 70.0
GRIPPER_CLOSE_DEG = 95.0

# Goc mac dinh khi khoi dong / ve Home
HOME_ANGLES = (90.0, 85.0, 85.0, 170.0, 90.0, GRIPPER_CLOSE_DEG)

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

# --- Kich ban Auto Pick-and-Place mac dinh khi RCWL phat hien vat ---
# Moi buoc: (danh sach 6 goc, thoi gian di chuyen ms)
AUTO_PICK_PLACE_STEPS = (
    ((90.0, 90.0, 90.0, 90.0, 90.0, 25.0), 600),   # 1. Mo kep o vi tri cho
    ((90.0, 120.0, 60.0, 100.0, 90.0, 25.0), 800), # 2. Ha tay toi vat
    ((90.0, 120.0, 60.0, 100.0, 90.0, 85.0), 500), # 3. Kep vat
    ((90.0, 80.0, 90.0, 90.0, 90.0, 85.0), 700),   # 4. Nhac vat len
    ((35.0, 80.0, 90.0, 90.0, 90.0, 85.0), 800),   # 5. Xoay sang vi tri dat
    ((35.0, 120.0, 60.0, 100.0, 90.0, 85.0), 700), # 6. Ha vat xuong
    ((35.0, 120.0, 60.0, 100.0, 90.0, 25.0), 500), # 7. Nha kep
    ((90.0, 90.0, 90.0, 90.0, 90.0, 30.0), 800),   # 8. Ve vi tri Home
)

# --- Cac che do hoat dong ---
MODES = ("JOYSTICK", "AUTO", "PC_LINK")
