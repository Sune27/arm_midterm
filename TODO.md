# TODO List — Dự Án Cánh Tay Robot 6-DOF (ESP32 + MicroPython + Python CLI)

> Tick `[x]` khi hoàn thành từng hạng mục. Các mục phần mềm đã có sẵn trong code được đánh dấu `[x]` trước để bạn dễ theo dõi phần lắp ráp, hiệu chuẩn, kiểm thử và báo cáo.

---

## Giai đoạn 1: Chuẩn bị linh kiện & Lắp ráp phần cứng
- [ ] Lắp hoàn chỉnh khung cơ khí cánh tay 6-DOF và gắn 6 servo (`J1..J6`)
- [ ] Cấp nguồn động lực: Adapter 12V → mạch giảm áp **XL4005** chỉnh chuẩn **6.0V DC** (đo bằng VOM trước khi cắm servo) → cấp vào `V+ / GND` của **PCA9685**
- [ ] Nối chung **GND** giữa ESP32, PCA9685 và nguồn XL4005
- [ ] Đấu nối **PCA9685** vào ESP32 (`SDA → GPIO 21`, `SCL → GPIO 22`) và cắm 6 servo vào đúng kênh `0, 3, 4, 7, 8, 11`
- [ ] Đấu nối cảm biến siêu âm **RCWL-1601** (`VCC → 3.3V`, `GND → GND`, `TRIG → GPIO 27`, `ECHO → GPIO 14`)
- [ ] Đấu nối **LED báo vật** vào `GPIO 13` (kèm điện trở hạn dòng)
- [ ] Đấu nối **2 Joystick HW-504** (nguồn `3.3V/GND`; Joystick 1: `VRx → GPIO 32`, `SW → GPIO 33`; Joystick 2: `VRx → GPIO 25`, `SW → GPIO 26`)
- [ ] Đấu nối màn hình **OLED 0.96" I2C 128x64** chung bus I2C với PCA9685 (`VCC → 3.3V`, `GND → GND`, `SDA → GPIO 21`, `SCL → GPIO 22`)

---

## Giai đoạn 2: Firmware ESP32 (MicroPython — `esp32_low_level/`)
- [x] Cấu hình chân GPIO, giới hạn góc an toàn, vị trí Home và kịch bản Auto (`esp32_low_level/config.py`)
- [x] Driver PCA9685 lệch pha PWM giảm sụt áp (`esp32_low_level/pca9685.py`)
- [x] Lớp điều khiển 6 khớp nội suy mượt, Home tuần tự, E-Stop (`esp32_low_level/servo_arm.py`)
- [x] Lớp đọc cảm biến RCWL-1601 lọc trung vị 5 mẫu, Joystick và nút nhấn (`esp32_low_level/sensors.py`)
- [x] Lớp giao tiếp UART JSON Lines non-blocking (`esp32_low_level/serial_link.py`)
- [x] Driver màn hình OLED SSD1306 hiển thị khoảng cách `cm` (`esp32_low_level/oled.py`)
- [x] Vòng lặp chính 3 chế độ `JOYSTICK` / `AUTO` / `PC_LINK` (`esp32_low_level/main.py`)
- [x] Script tự động nạp toàn bộ code MicroPython vào ESP32 (`Nap_Code_ESP32.bat`)
- [ ] Nạp firmware MicroPython vào ESP32 (nếu board mới chưa có)
- [ ] Chạy `Nap_Code_ESP32.bat` để nạp toàn bộ file mới nhất lên ESP32

---

## Giai đoạn 3: Phần mềm điều khiển trên PC (`pc_high_level/`)
- [x] Giao tiếp Serial đa luồng với ESP32 (`pc_high_level/serial_client.py`)
- [x] Quản lý kịch bản Teach & Playback (`pc_high_level/sequence_manager.py`, `pc_high_level/data/sequences.json`)
- [x] Giao diện CLI trên CMD/PowerShell (`pc_high_level/cli_app.py`, `pc_high_level/main.py`, `Mo_CLI_Robot.bat`)
- [ ] Cài thư viện phụ thuộc trên PC (`pip install -r pc_high_level\requirements.txt`)
- [ ] Mở `Mo_CLI_Robot.bat` và xác nhận kết nối thành công cổng COM với ESP32

---

## Giai đoạn 4: Kiểm thử từng module & Hiệu chuẩn (Calibration)
- [ ] Kiểm tra bus I2C nhận đủ cả **PCA9685 (`0x40`)** và **OLED (`0x3C`)** (đổi sang `0x3D` trong `config.py` nếu module dùng địa chỉ `0x3D`)
- [ ] Kiểm tra **RCWL-1601 + OLED + LED**: đo vật bằng thước, đối chiếu số `cm` trên OLED và xác nhận LED `GPIO 13` sáng đúng dải `13–18 cm`
- [ ] Kiểm tra từng khớp `J1..J6`: xác nhận chiều quay (`SERVO_INVERTED`) và giới hạn góc (`JOINT_LIMITS`) không bị va chạm cơ khí
- [ ] Kiểm tra nút `SW1` (chuyển chế độ), nút `SW2` (về Home tuần tự) và các lệnh `home`, `open`, `close`, `estop`, `reset` từ CLI
- [ ] Hiệu chuẩn góc mở/đóng kẹp (`GRIPPER_OPEN_DEG = 20°`, `GRIPPER_CLOSE_DEG = 50°`) giữ chắc vật mẫu mà không quá tải servo `J6`
- [ ] Tinh chỉnh 9 bước `AUTO_PICK_PLACE_STEPS` trong `esp32_low_level/config.py` khớp đúng vị trí gắp & thả thực tế

---

## Giai đoạn 5: Kiểm thử tích hợp toàn hệ thống
- [ ] Chạy thử hoàn chỉnh chế độ **JOYSTICK** (gạt chọn khớp `J1..J6`, chỉnh góc mượt, nhấn `SW2` về Home)
- [ ] Chạy thử hoàn chỉnh chế độ **AUTO** (đặt vật vào vùng `13–18 cm` → LED sáng → gạt Joystick 2 → gắp, xoay sang vị trí thả, thả vật và tự về Home)
- [ ] Chạy thử hoàn chỉnh chế độ **PC_LINK** (lệnh `move`, `open`, `close`, `home`, dạy & phát lại kịch bản `run pick_and_place`)
- [ ] Kiểm tra độ ổn định nguồn khi mang tải liên tục (không sụt áp, không reset ESP32, servo không rung giật)

---

## Giai đoạn 6: Hoàn thiện GitHub, Tài liệu & Demo báo cáo
- [ ] Gỡ các file `.pyc` đang bị Git theo dõi (`git rm -r --cached __pycache__ esp32_low_level/__pycache__ pc_high_level/__pycache__`) và push lên GitHub
- [x] Đồng bộ lại sơ đồ đấu chân và thông số trong `README.md` khớp với `esp32_low_level/config.py` (chân Joystick `32/33/25/26`, LED `13` ngưỡng `13–18 cm`, OLED `21/22`)
- [ ] Chụp ảnh mạch đấu nối & quay video demo 3 chế độ (`JOYSTICK`, `AUTO`, `PC_LINK`) kèm hiển thị khoảng cách trên OLED
- [ ] Hoàn thiện báo cáo / slide thuyết trình giữa kỳ và kiểm tra chạy thử lần cuối trước buổi demo
