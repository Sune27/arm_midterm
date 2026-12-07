"""
config.py - Cau hinh giao dien CMD/PowerShell tren PC (viet theo huong thu tuc).
"""

import os

BAUDRATE = 115200
NUM_JOINTS = 6

JOINT_NAMES = (
    "J1 - Base (De)",
    "J2 - Shoulder (Vai)",
    "J3 - Elbow (Khuyu)",
    "J4 - Wrist Pitch (Co tay)",
    "J5 - Wrist Roll (Xoay tay)",
    "J6 - Gripper (Kep)",
)

JOINT_LIMITS = (
    (0.0, 180.0),
    (50.0, 130.0),
    (25.0, 130.0),
    (10.0, 170.0),
    (0.0, 180.0),
    (20.0, 70.0),
)

GRIPPER_OPEN_DEG = 20.0
GRIPPER_CLOSE_DEG = 52.0

BOOT_HOME_ANGLES = [90.0, 80.0, 110.0, 100.0, 90.0, GRIPPER_CLOSE_DEG]
HOME_ANGLES = [90.0, 125.0, 125.0, 100.0, 90.0, GRIPPER_OPEN_DEG]

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SEQUENCES_FILE = os.path.join(BASE_DIR, "data", "sequences.json")
