# Hệ Thống Điều Khiển Cánh Tay Robot 6-DOF (ESP32 + MicroPython + Python CLI)

Hệ thống điều khiển cánh tay robot 6 bậc tự do (6-DOF) viết **100% bằng Python** (MicroPython trên ESP32 + Python 3 CLI trên PC):

* **Kiến trúc rõ ràng:** `config.py` và `main.py` viết theo hướng **thủ tục**, các module phần cứng / giao thức / giao diện viết theo **hướng đối tượng (OOP)**.
* **Chuyển động mượt & bảo vệ nguồn:** Nội suy **Cosine Ease-in-out (S-curve)** giảm giật servo; xuất xung PWM **lệch pha** trên PCA9685 để 6 servo không hút dòng khởi động cùng lúc; khởi động tuần tự vào vị trí Home.
* **3 chế độ hoạt động:** `JOYSTICK` (điều khiển tay bằng 2 Joystick HW-504), `AUTO` (tự động gắp-thả kết hợp cảm biến siêu âm RCWL-1601), và `PC_LINK` (điều khiển & Teach/Playback qua CMD/PowerShell).
* **Hiển thị trực quan:** Màn hình **OLED 0.96" I2C (SSD1306)** hiển thị khoảng cách đo từ cảm biến siêu âm theo thời gian thực.

---

## 1. Sơ đồ đấu nối phần cứng

### A. Nguồn động lực (Buck XL4005)
* Adapter 12V → mạch giảm áp **XL4005** chỉnh chuẩn **6.0V DC** (đo bằng đồng hồ VOM trước khi cắm servo) → cấp vào cọc `V+ / GND` của **PCA9685**.
* **ESP32** cấp nguồn riêng qua cáp USB máy tính và **nối chung GND** với PCA9685 / XL4005.
* Không cấp nguồn servo qua chân `3.3V / 5V` của ESP32 hay đi qua breadboard mỏng.

### B. Bảng đấu chân ESP32 DevKit V1

| Linh kiện | Chân linh kiện | Chân ESP32 | Ghi chú / Chức năng |
| :--- | :--- | :--- | :--- |
| **PCA9685** (`0x40`) | `SDA` / `SCL` | `GPIO 21` / `GPIO 22` | Bus I2C 400 kHz, xuất PWM 50 Hz cho 6 servo |
| **OLED 0.96" SSD1306** (`0x3C`) | `SDA` / `SCL` | `GPIO 21` / `GPIO 22` | Dùng chung bus I2C với PCA9685, nguồn `3.3V / GND` |
| **RCWL-1601** (Siêu âm) | `TRIG` / `ECHO` | `GPIO 27` / `GPIO 14` | Nguồn `3.3V / GND`, phát hiện vật trong **`13 – 18 cm`** (lọc trung vị 5 mẫu) |
| **Joystick 1 (HW-504)** | `VRx` / `SW` | `GPIO 32` / `GPIO 33` | Gạt hết biên `VRx1` chọn khớp `J1..J6`; nhấn `SW1` đổi chế độ |
| **Joystick 2 (HW-504)** | `VRx` / `SW` | `GPIO 25` / `GPIO 26` | Gạt hết biên `VRx2` chỉnh góc (hoặc kích hoạt AUTO); nhấn `SW2` về Home |
| *(Nguồn 2 Joystick)* | `+5V` / `GND` | `3.3V` / `GND` | Cấp `3.3V` để ADC 12-bit của ESP32 đọc đúng dải |

### C. Cấu hình 6 khớp Servo (`J1..J6`)

Tần số PWM: `50 Hz`, độ rộng xung chuẩn RC: `500 µs – 2500 µs` (`0° – 180°`).

| Khớp | Tên khớp | Kênh PCA9685 | Đảo chiều (`SERVO_INVERTED`) | Giới hạn an toàn | Góc Home |
| :---: | :--- | :---: | :---: | :---: | :---: |
| **J1** | Base (Xoay đế) | `0` | `False` | `0° – 180°` | `90°` |
| **J2** | Shoulder (Vai) | `3` | `True` | `50° – 130°` | `125°` |
| **J3** | Elbow (Khuỷu) | `4` | `True` | `25° – 130°` | `125°` |
| **J4** | Wrist Pitch (Cổ tay lên/xuống) | `7` | `False` | `10° – 120°` | `100°` |
| **J5** | Wrist Roll (Xoay cổ tay) | `8` | `False` | `0° – 180°` | `180°` |
| **J6** | Gripper (Kẹp) | `11` | `False` | `20° – 70°` | `20°` (Mở) |

* **Kẹp J6** hoạt động theo 2 trạng thái chuẩn: **Mở (`open`) = `20°`** | **Đóng (`close`) = `50°`**.
* **Thứ tự về Home tuần tự:** `J1 → J2 → J6 → J3 → J4 → J5` (khóa toàn bộ lệnh khác cho tới khi về Home xong).

---

## 2. Ba chế độ hoạt động

Nhấn nút **SW1 (GPIO 33)** hoặc gửi lệnh `mode <TÊN_CHẾ_ĐỘ>` từ PC để chuyển vòng tròn: `JOYSTICK → AUTO → PC_LINK`.

1. **`JOYSTICK` (Điều khiển thủ công):**
   * Gạt hết biên **Joystick 1 (`GPIO 32`)** để chọn khớp `J1..J6`.
   * Gạt hết biên **Joystick 2 (`GPIO 25`)** để tăng/giảm góc khớp đang chọn (riêng `J6` chuyển trực tiếp giữa `open` / `close`).
   * Nhấn **SW2 (`GPIO 26`)** để đưa tay máy về vị trí **Home** tuần tự.

2. **`AUTO` (Tự động gắp-thả theo cảm biến):**
   * Cảm biến siêu âm RCWL-1601 đo khoảng cách liên tục và hiển thị lên **OLED 0.96"**.
   * Khi vật nằm trong ngưỡng phát hiện **`13 – 18 cm`**, **gạt hết biên Joystick 2 (`GPIO 25`)** sang trái hoặc phải để kích hoạt chu trình gắp-thả **9 bước** (`1000 ms/bước`, nghỉ `500 ms` giữa các bước):
     1. Về **Home** `(90, 125, 125, 100, 180, 20)`
     2. Hạ cổ tay `J4 → 74°`
     3. Hạ vai `J2 → 78°`
     4. Đóng kẹp `J6 → 50°` (gắp vật)
     5. Nhấc vai `J2 → 110°`
     6. Xoay đế sang điểm thả `J1 → 25°`
     7. Hạ vai `J2 → 78°`
     8. Mở kẹp `J6 → 20°` (thả vật)
     9. Nhấc vai `J2 → 110°`
     10. Tự động về **Home** tuần tự (`J1 → J2 → J6 → J3 → J4 → J5`).

3. **`PC_LINK` (Điều khiển từ máy tính — chế độ mặc định khi khởi động):**
   * Nhận lệnh JSON Lines qua UART (`115200 bps`) từ giao diện CMD / PowerShell trên PC.
   * Hỗ trợ điều khiển từng khớp, mở/đóng kẹp, về Home, dạy điểm (Teach) và phát lại kịch bản (Playback) từ `sequences.json`, dừng khẩn cấp **E-Stop** (hoạt động ở mọi chế độ).

---

## 3. Cấu trúc thư mục

```text
arm_midterm/
├── esp32_low_level/              # Firmware MicroPython nạp vào ESP32
│   ├── boot.py                   # Khởi động GC
│   ├── config.py                 # Cấu hình GPIO, giới hạn góc, Home, kịch bản Auto (Thủ tục)
│   ├── pca9685.py                # Class PCA9685 (I2C PWM 12-bit lệch pha giảm sụt áp)
│   ├── oled.py                   # Class DistanceDisplay (OLED SSD1306 128x64 hiển thị cm)
│   ├── servo_arm.py              # Class Joint & ServoArm (nội suy S-curve, Home tuần tự, E-Stop)
│   ├── sensors.py                # Class UltrasonicSensor, JoystickAxis, Button
│   ├── serial_link.py            # Class SerialLink (UART JSON Lines non-blocking)
│   └── main.py                   # Vòng lặp chính 3 chế độ JOYSTICK / AUTO / PC_LINK (Thủ tục)
├── pc_high_level/                # Phần mềm Python 3 điều khiển qua CMD / PowerShell
│   ├── data/sequences.json       # Lưu các kịch bản Teach & Playback
│   ├── config.py                 # Cấu hình baudrate, giới hạn 6 khớp, góc Home (Thủ tục)
│   ├── serial_client.py          # Class SerialClient (UART đa luồng)
│   ├── sequence_manager.py       # Class SequenceManager (Teach & Playback)
│   ├── cli_app.py                # Class RobotCLIApp (Menu số + Lệnh nhanh ANSI màu)
│   ├── main.py                   # Điểm khởi chạy CLI (Thủ tục)
│   └── requirements.txt          # Thư viện phụ thuộc (pyserial)
├── Mo_CLI_Robot.bat              # Nhấp đúp để mở giao diện điều khiển CMD/PowerShell
├── Nap_Code_ESP32.bat            # Nhấp đúp để nạp toàn bộ code MicroPython lên ESP32
├── BANG_DAU_CHAN_LINH_KIEN.xlsx  # Bảng tra cứu đấu nối phần cứng
├── TODO_DU_AN_ROBOT_6DOF.xlsx    # Bảng theo dõi tiến độ dự án
├── TODO.md                       # Danh sách công việc dự án
└── README.md
```

---

## 4. Hướng dẫn cài đặt & chạy

### Bước 1: Cài thư viện Python trên PC (chỉ cần 1 lần)
```powershell
pip install -r pc_high_level\requirements.txt
```

### Bước 2: Nạp code MicroPython vào ESP32
1. Đảm bảo ESP32 đã được flash sẵn firmware **MicroPython** và cắm cáp USB vào máy tính.
2. Nhấp đúp `Nap_Code_ESP32.bat` hoặc chạy trong PowerShell:
```powershell
.\Nap_Code_ESP32.bat
```

### Bước 3: Mở giao diện điều khiển CMD / PowerShell
* Nhấp đúp `Mo_CLI_Robot.bat`, hoặc chạy trực tiếp:
```powershell
python pc_high_level\main.py
# Hoặc chỉ định sẵn cổng COM:
python pc_high_level\main.py --port COM5
```

### Mở giao diện app trên Windows

Nhấp đúp biểu tượng **Robot 6-DOF Control** (`.lnk`) trong thư mục dự án để mở app Windows. App khởi động ở chế độ **OFFLINE**. Chọn cổng COM trong danh sách rồi bấm **Kết nối** để làm việc với ESP32. Ở chế độ **Máy tính**, bấm hoặc kéo thanh góc của J1–J5 rồi thả chuột để gửi lệnh. Các nút **− / +** chỉnh từng độ. J6 có hai nút **Mở kẹp** và **Đóng kẹp**.

Trong mục **Kịch bản**, chọn một kịch bản có sẵn hoặc bấm **+ Tạo mới**. Bấm **Lưu bước** để ghi tư thế hiện tại và **Chạy kịch bản** để phát lại. App dùng chung dữ liệu Teach/Playback với CLI. Trên máy khác, có thể khởi chạy từ thư mục dự án bằng `python pc_high_level/desktop_app.py`.

Trong tab **Camera & phân loại**, mở Iriun Webcam trên điện thoại và kết nối điện thoại với cùng mạng Wi-Fi như PC. Bấm **Bật camera** để app mở Iriun trên Windows qua shortcut của Iriun và hiển thị hình từ thiết bị **Iriun Webcam**. Nếu đã di chuyển shortcut, mở Iriun trên PC trước khi bấm nút. **Tắt camera** dừng luồng hình của app. Camera dùng được khi robot đang **OFFLINE**.

Khung chữ nhật trên ảnh là vùng đo màu. Kéo bên ngoài khung trên ảnh để vẽ vùng mới, kéo bên trong để di chuyển, hoặc kéo góc/cạnh để chỉnh kích thước. App đếm điểm ảnh theo nhóm màu HSV trong vùng đã chọn trên ảnh nguồn. Bảng tỷ lệ hiển thị các nhóm có phần trăm sau làm tròn lớn hơn 0, theo thứ tự giảm dần, với tổng 100%. Ánh sáng và cân bằng trắng của điện thoại có thể ảnh hưởng đến tên màu.

### Các lệnh nhanh trong CLI
* `move <1..5> <góc>` — Quay khớp `J1..J5` tới góc chỉ định (ví dụ: `move 1 120`, `move 4 74`)
* `open` / `close` — Mở (`20°`) hoặc đóng (`50°`) kẹp `J6`
* `mode <JOYSTICK|AUTO|PC_LINK>` — Chuyển chế độ hoạt động
* `home` — Đưa 6 khớp về vị trí Home tuần tự
* `run <tên_kịch_bản>` — Chạy kịch bản đã lưu trong `pc_high_level/data/sequences.json` (ví dụ: `run pick_and_place`)
* `estop` / `reset` — Ngắt xung dừng khẩn cấp / Giải trừ E-Stop
