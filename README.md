# Hệ Thống Điều Khiển Cánh Tay Robot 6-DOF (ESP32 + Python CLI)

Phiên bản gọn nhẹ, dễ hiểu cho bài tập giữa kỳ:
* **100% thuần Python** (MicroPython trên ESP32 + Python 3 trên PC).
* **Kiến trúc rõ ràng:** `config.py` và `main.py` viết theo hướng **thủ tục**, các module xử lý phần cứng/giao thức/giao diện viết hoàn toàn **hướng đối tượng (OOP)**.
* **Giao diện điều khiển:** Chạy trực tiếp trên **CMD hoặc PowerShell** (không cần OpenCV hay giao diện đồ họa nặng).

---

## 1. Sơ đồ đấu nối phần cứng

### A. Nguồn động lực (Lưu ý Buck XL4005 - tối đa 5A)
* Adapter 12V → **XL4005** chỉnh chuẩn **6.0V DC** (đo bằng đồng hồ VOM trước khi cắm servo) → cấp vào cọc `V+ / GND` của **PCA9685**.
* **ESP32** cấp nguồn riêng qua cáp USB máy tính và **nối chung GND** với PCA9685/XL4005.
* Không chạy nguồn 6V của servo qua chân 3.3V/5V của ESP32 hay qua breadboard mỏng.

### B. Bảng chân kết nối ESP32 DevKit V1
| Linh kiện | Chân linh kiện | Chân ESP32 | Chức năng |
| :--- | :--- | :--- | :--- |
| **PCA9685** | `SDA` / `SCL` | `GPIO 21` / `GPIO 22` | Điều khiển 6 servo qua I2C (kênh 0..5) |
| **RCWL-1601** | `VCC` / `GND` | `3.3V` / `GND` | Nguồn cảm biến siêu âm |
| **RCWL-1601** | `TRIG` / `ECHO` | `GPIO 27` / `GPIO 14` | Phát hiện vật trong ngưỡng `3–12 cm` |
| **Joystick 1 (HW-504)** | `VRx` / `SW` | `GPIO 34` / `GPIO 25` | Gạt hết cỡ `VRx1` chọn khớp `J1..J6`; nhấn `SW1` đổi Mode |
| **Joystick 2 (HW-504)** | `VRx` / `SW` | `GPIO 35` / `GPIO 26` | Gạt hết cỡ `VRx2` chỉnh góc khớp; nhấn `SW2` xác nhận / E-Stop |
| *(Chung 2 Joystick)* | `+5V` / `GND` | `3.3V` / `GND` | Cấp `3.3V` cho HW-504 để ADC ESP32 đọc đúng dải |

---

## 2. Cấu trúc thư mục

```text
arm_midterm/
├── esp32_low_level/          # Code MicroPython nạp vào ESP32
│   ├── boot.py               # Khởi động GC
│   ├── config.py             # Cấu hình chân GPIO, giới hạn góc, kịch bản Auto (Thủ tục)
│   ├── pca9685.py            # Class PCA9685 (I2C PWM lệch pha giảm sụt áp)
│   ├── servo_arm.py          # Class Joint & ServoArm (nội suy tuyến tính mượt)
│   ├── sensors.py            # Class UltrasonicSensor, JoystickAxis, Button
│   ├── serial_link.py        # Class SerialLink (UART JSON Lines non-blocking)
│   └── main.py               # Vòng lặp chính 3 chế độ JOYSTICK / AUTO / PC_LINK (Thủ tục)
├── pc_high_level/            # Code Python 3 điều khiển qua CMD / PowerShell
│   ├── data/sequences.json   # Kịch bản Pick-and-Place mẫu
│   ├── config.py             # Cấu hình COM, giới hạn 6 khớp (Thủ tục)
│   ├── serial_client.py      # Class SerialClient (UART đa luồng)
│   ├── sequence_manager.py   # Class SequenceManager (Teach & Playback)
│   ├── cli_app.py            # Class RobotCLIApp (Menu số + Lệnh nhanh CMD/PowerShell)
│   ├── main.py               # Điểm khởi chạy CLI (Thủ tục)
│   └── requirements.txt      # Chỉ cần pyserial
├── Mo_CLI_Robot.bat          # Nhấp đúp để mở giao diện điều khiển CMD/PowerShell
├── Nap_Code_ESP32.bat        # Nhấp đúp để tự động nạp code MicroPython vào ESP32
└── README.md
```

---

## 3. Hướng dẫn cài đặt & chạy

### Bước 1: Cài thư viện Python trên PC (chỉ cần 1 lần)
```powershell
pip install -r pc_high_level\requirements.txt
```

### Bước 2: Nạp code MicroPython vào ESP32
1. Đảm bảo ESP32 đã được flash sẵn firmware **MicroPython** và cắm cáp USB vào máy tính.
2. Chạy file `Nap_Code_ESP32.bat` (nhấp đúp hoặc gõ `.\Nap_Code_ESP32.bat` trong PowerShell).

### Bước 3: Mở giao diện điều khiển CMD / PowerShell
* Nhấp đúp `Mo_CLI_Robot.bat`, hoặc chạy trực tiếp:
```powershell
python pc_high_level\main.py
# Hoặc chỉ định sẵn cổng COM:
python pc_high_level\main.py --port COM5
```

### Các lệnh nhanh trong CLI
* `move 1 120` — Quay khớp `J1` tới `120°`
* `mode AUTO` — Chuyển sang chế độ tự động gắp-thả khi RCWL-1601 phát hiện vật
* `mode JOYSTICK` — Chuyển sang chế độ điều khiển bằng 2 Joystick HW-504
* `run pick_and_place` — Chạy kịch bản mẫu từ `sequences.json`
* `home` — Đưa 6 khớp về vị trí Home
* `estop` / `reset` — Dừng khẩn cấp / Giải trừ dừng khẩn cấp
