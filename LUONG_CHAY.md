# Luồng chạy PORT AUTOMATION

## Sơ đồ tổng quát

```mermaid
flowchart TD
    A["Chạy main.py"] --> B["Mở cửa sổ chọn dữ liệu"]
    B --> C["Kết nối Google Sheets"]
    C --> D["Chọn Sheet tháng"]
    D --> E["Đọc và chuyển từng dòng thành công việc"]
    E --> F["Tích chọn công việc cần chạy"]
    F --> G{"Dữ liệu hợp lệ?"}
    G -- "Không" --> H["Báo lỗi để sửa dữ liệu"]
    G -- "Có" --> I["Mở Toolbar"]
    I --> J["Bấm PLAY"]
    J --> K["Phân loại công việc theo cảng"]
    K --> L["HICT: đăng nhập một lần"]
    L --> M["Nếu cần, người dùng nhập OTP rồi bấm PLAY"]
    M --> N["Lặp từng công việc: mở form, điền, lưu"]
    N --> O{"Còn công việc?"}
    O -- "Có" --> N
    O -- "Không" --> P["Chờ STOP"]
    P --> Q["Đóng trình duyệt và kết thúc"]
```

## Chi tiết từng bước

### Bước 1: Mở cửa sổ chọn dữ liệu

- **Bắt đầu từ:** Người dùng chạy `main.py`.
- **File / hàm:** `main.py` → `SheetJobSelector().run()`.
- **Dùng gì:** Tkinter để tạo cửa sổ desktop.
- **Hàm làm gì:** `run()` mở vòng lặp giao diện. Người dùng nhìn thấy ô nhập
  link Google Sheets, danh sách tháng, danh sách công việc và nút chạy.

### Bước 2: Kết nối Google Sheets và lấy các tháng

- **Bắt đầu từ:** Người dùng nhập link rồi bấm **Google Sheets**.
- **File / các hàm được gọi:**
  1. `main.py` → `SheetJobSelector.connect()`.
  2. `common/google_sheet.py` → `list_month_sheets(url)`.
  3. `extract_spreadsheet_id(url)` lấy ID từ link.
  4. `_authorized_service()` tạo kết nối Google Sheets.
- **Dùng gì:** Google Sheets API và OAuth.
- **Hàm làm gì:**
  - `_authorized_service()` dùng token đã lưu nếu token hợp lệ. Nếu chưa có
    token hợp lệ, dùng `credentials.json` để mở đăng nhập Google; sau đó lưu
    token để dùng lần sau.
  - `list_month_sheets()` hỏi Google danh sách các tab theo thứ tự index,
    rồi trả danh sách về cửa sổ.
- **Kết quả:** Tab đầu tiên được tự động chọn và đọc trước. Người dùng có thể
  chọn tab khác. Nếu thiếu cấu hình OAuth hoặc
  không kết nối được, cửa sổ báo lỗi.

### Bước 3: Đọc Sheet tháng thành danh sách công việc

- **Bắt đầu từ:** Người dùng chọn một tháng trong danh sách.
- **File / các hàm được gọi:**
  1. `main.py` → `SheetJobSelector.load_month()`.
  2. `common/google_sheet.py` → `read_month_jobs(spreadsheet_id, sheet_title)`.
  3. `parse_sheet_values(values)` đọc và chuyển dữ liệu thành các công việc.
- **Dùng gì:** Google Sheets API để lấy các ô; tiêu đề cột để nhận diện dữ
  liệu.
- **Hàm làm gì:**
  - `read_month_jobs()` lấy nội dung của tab tháng đã chọn.
  - `parse_sheet_values()` tìm các cột bằng tên tiêu đề, không phụ thuộc thứ
    tự cột. Mỗi dòng có Booking hoặc Container trở thành một công việc.
  - Nếu ô Booking có nhiều dòng, dòng đầu làm Booking; các dòng tiếp theo
    được ghép vào Ghi chú.
- **Kết quả:** Danh sách công việc có các trường như `booking`, `container`,
  `port`, `iso`, `seal`, `vessel` và `notes`.

### Bước 4: Người dùng chọn dòng và chương trình kiểm tra dữ liệu

- **Bắt đầu từ:** Danh sách công việc đã xuất hiện trên cửa sổ.
- **File / các hàm được gọi:**
  - `SheetJobSelector._toggle_row()` đổi trạng thái chọn/bỏ chọn một dòng.
  - `SheetJobSelector._render_jobs()` vẽ lại danh sách và dấu chọn.
  - Khi bấm **Chạy dòng đã chọn**, `SheetJobSelector.start()` lấy các dòng
    đã chọn và gọi `validate_jobs(jobs)`.
- **Dùng gì:** Checkbox giả lập bằng dấu `[ ]` / `[x]` trong bảng Tkinter.
- **Hàm làm gì:** `validate_jobs()` kiểm tra tài khoản HICT, Booking,
  Container và Cảng. Nếu thiếu dữ liệu hoặc cảng chưa có quy trình, chương
  trình hiện lỗi và chưa mở trình duyệt tự động.
- **Kết quả:** Nếu hợp lệ, các dòng được chuyển sang bước mở Toolbar.

### Bước 5: Toolbar khởi động worker

- **Bắt đầu từ:** Dữ liệu hợp lệ và người dùng bấm **Chạy dòng đã chọn**.
- **File / các hàm được gọi:**
  1. `main.py` tạo `FloatingToolbar(worker_function=...)`.
  2. `common/toolbar.py` → `FloatingToolbar.run()` mở cửa sổ Toolbar.
  3. Người dùng bấm PLAY → `FloatingToolbar.play()`.
  4. `play()` tạo thread chạy `FloatingToolbar._worker()`.
- **Dùng gì:** Tkinter để vẽ Toolbar; `threading` để chạy việc tự động riêng
  với giao diện.
- **Hàm làm gì:** Toolbar giữ các nút PLAY / PAUSE / STOP. Worker thực hiện
  công việc ở thread riêng để cửa sổ vẫn nhận thao tác người dùng.

### Bước 6: Chia công việc theo cảng

- **Bắt đầu từ:** Worker gọi hàm điều phối được tạo trong `main.py`.
- **File / các hàm được gọi:**
  - `_run_selected_jobs(jobs, toolbar)` nhóm các dòng theo cảng.
  - `_port_group(port)` nhận diện HICT, Cảng 2 hoặc Cảng 3.
  - Nếu là HICT, gọi `automation/hict.py` → `hict.run(toolbar, jobs)`.
- **Dùng gì:** Giá trị trong cột Cảng của từng dòng Sheet.
- **Hàm làm gì:** Chuyển nhóm công việc tới worker tương ứng. Cảng 2 và Cảng
  3 hiện chỉ là placeholder; quy trình tự động đang được cấu hình cho HICT.

### Bước 7: HICT đăng nhập và chờ xác thực nếu cần

- **Bắt đầu từ:** `hict.run(toolbar, jobs)` nhận danh sách công việc HICT.
- **File / các hàm được gọi:**
  1. `automation/hict.py` dùng Playwright mở Chromium và trang HICT.
  2. `install_popup_watchers()` theo dõi popup và hộp thoại.
  3. `run_stage(..., login)` gọi `login(page, toolbar)`.
  4. Sau đăng nhập, `wait_for_user()` chờ người dùng bấm PLAY.
- **Dùng gì:** Playwright để điều khiển trình duyệt; tài khoản lấy từ
  `config/hict_config.py`.
- **Hàm làm gì:** `login()` mở website, điền tài khoản và gửi yêu cầu đăng
  nhập. Nếu website yêu cầu OTP, người dùng nhập OTP trên trình duyệt rồi
  bấm PLAY để tiếp tục.

### Bước 8: Điền và lưu từng công việc

- **Bắt đầu từ:** HICT đã đăng nhập và người dùng bấm PLAY tiếp tục.
- **File / các hàm được gọi cho từng dòng:**
  1. `open_registration(page)` mở biểu mẫu đăng ký.
  2. `customer_information(page)` điền/lưu thông tin khách hàng.
  3. `container_fields(page, toolbar, job)` điền dữ liệu container.
  4. `run_field(page, toolbar, name, action)` chạy từng thao tác điền/chọn.
  5. `save_container(page)` bấm lưu và xác nhận trên website.
- **Dùng gì:**
  - Booking, Container, ISO, Seal và Vessel lấy từ công việc tương ứng trong
    Sheet.
  - Các mặc định HICT khác, như phương án hạ, đại lý, cảng đi/đến và trọng
    lượng, lấy từ `config/hict_config.py`.
  - Các hàm điền/chọn dùng helper trong `common/helpers.py`, ví dụ
    `fill_always()`, `select_if_empty()` và `select_port_if_needed()`.
- **Hàm làm gì:** `hict.run()` lặp qua danh sách công việc theo thứ tự. Mỗi
  dòng được mở form, điền dữ liệu rồi lưu trước khi chuyển sang dòng kế tiếp.
  Nếu bước bắt buộc lỗi, worker báo lỗi và không tiếp tục lưu dòng đó.

### Bước 9: Dừng và đóng trình duyệt

- **Bắt đầu từ:** Tất cả công việc đã xong hoặc người dùng bấm STOP.
- **File / các hàm được gọi:**
  - `FloatingToolbar.stop()` gửi yêu cầu dừng.
  - `checkpoint()` / `wait_for_user()` trong `common/helpers.py` giúp worker
    nhận biết STOP khi đang chờ.
  - Khối `finally` trong `hict.run()` đóng BrowserContext và Chromium.
- **Dùng gì:** Các Event của `threading` để báo worker tiếp tục, tạm dừng hoặc
  dừng.
- **Kết quả:** Trình duyệt được đóng và worker kết thúc. PAUSE chỉ có hiệu
  lực tại checkpoint kế tiếp; nó không ngắt ngay một thao tác Playwright
  đang thực hiện.

