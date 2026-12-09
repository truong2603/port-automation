# Đặc tả hệ thống PORT AUTOMATION

> Tài liệu này mô tả source code trong working tree tại thời điểm phân tích. Không sửa source code để tạo tài liệu. Các giá trị thông tin xác thực, dữ liệu vận hành và định danh spreadsheet cụ thể không được sao chép vào tài liệu.

## Mục lục

1. [Phạm vi và quy ước bằng chứng](#1-phạm-vi-và-quy-ước-bằng-chứng)
2. [Tổng quan hệ thống](#2-tổng-quan-hệ-thống)
3. [Công nghệ và môi trường](#3-công-nghệ-và-môi-trường)
4. [Kiến trúc](#4-kiến-trúc)
5. [Kiểm kê source code](#5-kiểm-kê-source-code)
6. [Đặc tả dữ liệu và nghiệp vụ](#6-đặc-tả-dữ-liệu-và-nghiệp-vụ)
7. [Database, API và giao tiếp ngoài](#7-database-api-và-giao-tiếp-ngoài)
8. [Giao diện người dùng](#8-giao-diện-người-dùng)
9. [Luồng end-to-end](#9-luồng-end-to-end)
10. [Lỗi, logging và bảo mật](#10-lỗi-logging-và-bảo-mật)
11. [Hướng dẫn tái triển khai](#11-hướng-dẫn-tái-triển-khai)
12. [Kiểm thử và xác minh](#12-kiểm-thử-và-xác-minh)
13. [Rủi ro, giới hạn và thông tin chưa xác minh](#13-rủi-ro-giới-hạn-và-thông-tin-chưa-xác-minh)
14. [Tự đánh giá khả năng tái tạo](#14-tự-đánh-giá-khả-năng-tái-tạo)

## 1. Phạm vi và quy ước bằng chứng

### 1.1 Phạm vi khảo sát

Đã khảo sát các module Python, cấu hình, dependency, giao diện, kiểm thử và tài liệu đi kèm. Tài liệu mô tả hành vi có thể truy vết trong source hiện tại; không coi mô tả trong README/comment là bằng chứng thay thế cho implementation.

Working tree có thay đổi chưa commit tại `automation/hict.py`, `common/helpers.py`, `tests/test_helpers.py` và `automation_error.png`. Vì vậy đây là đặc tả **checkout hiện tại**, không khẳng định mọi điểm đều trùng với commit đã phát hành. Nội dung ảnh lỗi và các file credential không được mở hoặc chép vào tài liệu.

### 1.2 Nhãn bằng chứng

| Nhãn | Ý nghĩa |
|---|---|
| **IMPLEMENTED** | Quan sát trực tiếp từ code đang chạy hoặc được kiểm thử. |
| **DOCUMENTED ONLY** | Chỉ có trong README, comment hoặc `LUONG_CHAY.md`; có thể đã cũ. |
| **INFERRED** | Suy luận giới hạn từ cách gọi thư viện hoặc luồng code, chưa xác minh với dịch vụ thật. |
| **UNKNOWN / NEEDS VERIFICATION** | Source không đủ thông tin; đội triển khai cần kiểm tra, không tự đặt quy tắc. |
| **NOT FOUND** | Không tìm thấy thành phần tương ứng trong repository. |

### 1.3 Quy tắc bảo vệ thông tin

- Không ghi giá trị username/password HICT, token Google, OAuth client secret, dữ liệu Booking/Container/Seal, hoặc định danh spreadsheet.
- `credentials.json` hiện có trong thư mục dự án nhưng nội dung không được đọc. File này bị `.gitignore` loại trừ.
- `main.py` có một giá trị spreadsheet mặc định nhúng trong code; định danh cụ thể không được tái bản ở đây. Có thể thay bằng `GOOGLE_SHEET_URL` hoặc nhập URL trong GUI.

## 2. Tổng quan hệ thống

| Thuộc tính | Mô tả |
|---|---|
| Tên | PORT AUTOMATION (tên cửa sổ/README) |
| Mục đích | Ứng dụng desktop đọc danh sách công việc container từ Google Sheets, cho phép người dùng lọc/chọn dòng và tự động thao tác biểu mẫu trên cổng ePort HICT bằng trình duyệt. |
| Bài toán | Hỗ trợ nhập dữ liệu đăng ký container và khai báo số quản lý hàng hóa trên HICT theo từng dòng Sheet. |
| Người sử dụng | Nhân viên vận hành có quyền đọc spreadsheet, tài khoản HICT và khả năng xử lý OTP/thông báo thủ công. Vai trò/phân quyền tổ chức cụ thể: **UNKNOWN**. |
| Phạm vi website | HICT được triển khai; Cảng 2 và Cảng 3 chỉ có placeholder. |
| Kiểu ứng dụng | Desktop Tkinter; Playwright điều khiển Chromium hiển thị (headed). |
| Lưu trữ | Không có database nội bộ; Google Sheets là nguồn đọc. Tác vụ được lưu trên website HICT bằng UI automation. |
| Giới hạn chính | Phụ thuộc selector, nhãn tiếng Việt, cấu trúc DOM và quy tắc dữ liệu của HICT; không có API HICT trực tiếp, retry nghiệp vụ, hoặc đồng bộ trạng thái ngược về Sheet. |

### Chức năng chính

1. OAuth Google và liệt kê các tab của spreadsheet.
2. Đọc dữ liệu cố định tại vùng `B12:V`, ánh xạ thành danh sách job.
3. Đánh dấu trạng thái “Hoàn thành” dựa trên màu nền vàng ở bất kỳ ô nào trong dòng dữ liệu.
4. Tìm kiếm theo ngày/Booking/Container, lọc theo nhóm cảng, chọn nhiều dòng.
5. Kiểm tra Booking, Container, cảng và thông tin đăng nhập trước khi chạy.
6. Điều phối job theo cảng; chạy luồng đăng ký HICT tuần tự.
7. Toolbar PLAY/PAUSE/STOP, dừng chờ người dùng kiểm tra, giám sát một số loại popup.
8. Chụp ảnh khi lỗi automation để hỗ trợ xử lý thủ công.

## 3. Công nghệ và môi trường

### 3.1 Công nghệ được khai báo

| Thành phần | Bằng chứng trong repository | Phiên bản |
|---|---|---|
| Python | Source Python; `requirements.txt` không khóa phiên bản Python | **UNKNOWN** về phiên bản tối thiểu chính thức |
| GUI | `tkinter`, `tkinter.ttk`, `tkinter.messagebox` (stdlib) | Đi theo bản Python/OS |
| Browser automation | `playwright.sync_api` và Chromium | `playwright>=1.50.0` |
| Google Sheets API | `google-api-python-client` | `>=2.160.0` |
| Google auth transport | `google-auth-httplib2` | `>=0.2.0` |
| OAuth flow | `google-auth-oauthlib` | `>=1.2.1` |
| Các thư viện stdlib khác | `os`, `re`, `pathlib`, `urllib.parse`, `datetime`, `decimal`, `threading`, `queue`, `json`, `math` | Không cần cài riêng |
| Database/backend | Không tìm thấy ORM, database driver hoặc server backend | **NOT FOUND** |
| Build/deploy | Không có manifest build, installer, Dockerfile hoặc CI deploy trong phạm vi khảo sát | **NOT FOUND** |

Trong môi trường cục bộ được kiểm tra: Python `3.12.10`, Playwright `1.65.3`, Google API client `2.202.0`, `google-auth-httplib2` `0.4.4`, `google-auth-oauthlib` `1.5.0`. Đây là phiên bản đang cài, **không phải** phiên bản được pin trong repository.

### 3.2 Hệ điều hành và phần cứng

- README cung cấp lệnh cài/chạy cho Windows PowerShell; đây là nền tảng triển khai được mô tả.
- Mức hỗ trợ Linux/macOS, độ phân giải màn hình, CPU/RAM tối thiểu: **UNKNOWN / NEEDS VERIFICATION**.
- Cần môi trường desktop có Tkinter và có thể mở Chromium GUI. Có kết nối Internet tới Google API và HICT.
- Browser cài bằng `python -m playwright install chromium`.

### 3.3 Cấu hình và biến môi trường

| Tên | Công dụng theo code | Mặc định / lưu ý |
|---|---|---|
| `GOOGLE_SHEET_URL` | Giá trị ban đầu cho ô URL Sheet trong GUI | Nếu không có, dùng URL mặc định nhúng trong `main.py`; giá trị cụ thể không được ghi lại. Người dùng vẫn sửa được ô. |
| `GOOGLE_CLIENT_SECRETS` | Đường dẫn OAuth client JSON | Mặc định `<project-root>\credentials.json`. |
| `APPDATA` | Xác định thư mục lưu token trên Windows | Nếu không có, dùng `~/.config`. |
| `HICT_USERNAME` | Ghi đè username HICT trong cấu hình | Source có fallback tĩnh; giá trị không công bố. |
| `HICT_PASSWORD` | Ghi đè password HICT trong cấu hình | Source có password fallback tĩnh; đây là rủi ro cần xử lý trước khi phân phối. |
| `TIMEOUT` | Timeout mặc định Playwright | Hằng số `15000` ms trong `common/constants.py`, không phải biến môi trường. |
| `SELECT_SEARCH_DELAY` | Chờ kết quả tìm kiếm DevExtreme | Hằng số `1000` ms. |

Token OAuth được lưu tại `%APPDATA%\PortAutomation\google_token.json` hoặc `<home>\.config\PortAutomation\google_token.json`. Không có cấu hình biến môi trường riêng cho đường dẫn token.

## 4. Kiến trúc

### 4.1 Mô hình

Ứng dụng desktop đơn tiến trình, chia thành giao diện Tkinter và worker automation chạy trong thread daemon. Google Sheets API là dịch vụ dữ liệu ngoài; HICT được điều khiển qua DOM trình duyệt. Không có frontend web, backend nội bộ, message broker hoặc database.

```mermaid
flowchart LR
    U[Người vận hành] --> GUI[main.py - Tkinter]
    GUI --> GS[common/google_sheet.py]
    GS --> GAPI[Google Sheets API]
    GS --> OAUTH[Google OAuth Desktop]
    OAUTH --> TOKEN[Token JSON ngoài project]
    GUI --> TB[common/toolbar.py]
    TB --> Q[Queue + threading Events]
    TB --> WORKER[Worker automation]
    WORKER --> HICT[automation/hict.py]
    WORKER --> P2[automation/port_2.py placeholder]
    WORKER --> P3[automation/port_3.py placeholder]
    HICT --> HELP[common/helpers.py]
    HICT --> CFG[config/hict_config.py]
    HICT --> PW[Playwright Sync API]
    PW --> CHROMIUM[Chromium headed]
    CHROMIUM --> WEBSITE[HICT ePort]
```

### 4.2 Module và phụ thuộc

- `main.py` → `common.google_sheet`, `common.toolbar`, `automation.hict`, `automation.port_2`, `automation.port_3`, `config.hict_config`.
- `automation.hict` → Playwright, `config.hict_config`, `common.constants`, `common.helpers`.
- `common.google_sheet` → Google API/OAuth được import trễ khi tạo service.
- `common.toolbar` → Tkinter, `queue`, `threading`.
- `common.helpers` → Playwright locator/page thông qua duck typing, `Decimal`, `json`, `Path`, `common.constants`.
- `automation.port_2`/`port_3` chỉ gửi trạng thái placeholder.
- Không tìm thấy chu trình gọi vào cơ sở dữ liệu nội bộ hoặc API backend riêng.

### 4.3 Điểm khởi chạy

- Chạy GUI: `python main.py`; cuối file gọi `SheetJobSelector().run()` khi là module chính.
- `SheetJobSelector.run()` vào Tkinter `mainloop()`.
- `FloatingToolbar.run()` tạo cửa sổ điều khiển và mainloop riêng, được gọi đồng bộ từ thao tác bắt đầu job.
- `test.py` theo README được mô tả là launcher tương thích, nhưng nội dung source hiện tại chứa dữ liệu vận hành tĩnh và **không phải launcher**. Không dùng file này làm entry point.

## 5. Kiểm kê source code

| Đường dẫn | Vai trò và hành vi |
|---|---|
| `main.py` | GUI, chuẩn hóa/tìm ngày, nhận diện cảng, validate jobs, nhóm và dispatch job, kết nối/đọc Sheet, lọc và chọn các dòng. Điểm chạy chính là `SheetJobSelector().run()`. |
| `common/google_sheet.py` | Parse URL/ID spreadsheet, OAuth, tạo Sheets service, liệt kê tab, tải vùng dữ liệu và định dạng màu, ánh xạ thành job. Đọc-only theo OAuth scope. |
| `common/toolbar.py` | Tạo toolbar nổi PLAY/PAUSE/STOP; worker thread; queue trạng thái; ẩn/hiện, kéo cửa sổ, đóng/dừng. |
| `common/helpers.py` | Checkpoint và tín hiệu stop; điền/chọn trường; đổi VGM; can thiệp thủ công; ảnh lỗi; watcher dialog/popup; wrapper `run_field` và `run_stage`. |
| `common/constants.py` | `TIMEOUT=15000` ms và `SELECT_SEARCH_DELAY=1000` ms. |
| `common/__init__.py` | Đánh dấu package tiện ích dùng chung. |
| `automation/hict.py` | Đăng nhập HICT, mở đăng ký, nhập thông tin khách hàng/container, lưu container, khai báo hải quan và đóng browser context. |
| `automation/port_2.py` | Chỉ gửi thông báo Cảng 2 chưa được cấu hình; không thao tác website. |
| `automation/port_3.py` | Chỉ gửi thông báo Cảng 3 chưa được cấu hình; không thao tác website. |
| `automation/__init__.py` | Đánh dấu package quy trình cảng. |
| `config/hict_config.py` | URL HICT, thông tin đăng nhập lấy từ env hoặc fallback tĩnh, mặc định `operation` và `certified_place`. Không chép giá trị credential vào đây. |
| `config/__init__.py` | Đánh dấu package cấu hình. |
| `tests/test_google_sheet.py` | Test parse cột, row number, bỏ dòng rỗng, trạng thái màu, VGM raw numeric, range và spreadsheet ID. |
| `tests/test_helpers.py` | Test checkpoint, popup watchers, điền/chọn trường, cổng và VGM. |
| `tests/test_main.py` | Test lọc ngày. |
| `requirements.txt` | Các dependency trực tiếp với lower-bound, không khóa chính xác phiên bản. |
| `.gitignore` | Bỏ qua `credentials.json`, biến thể credentials, `__pycache__`, `.venv`. Token OAuth nằm ngoài project. |
| `README.md` | Hướng dẫn/khái quát; một số phần không khớp code hiện tại, xem mục 13. |
| `LUONG_CHAY.md` | Luồng nghiệp vụ dạng tài liệu; có chỗ mô tả parser theo tiêu đề nhưng code dùng cột cố định. |
| `test.py` | Có dữ liệu vận hành tĩnh; không được import bởi entry point đã xác định. Nội dung dữ liệu không được sao chép. Tác dụng runtime khác: **NOT FOUND**. |
| `automation_error.png` | Ảnh hiện diện trong working tree; nội dung không được mở/đánh giá. Có thể là output ảnh lỗi theo tên file; nguồn gốc chính xác: **NEEDS VERIFICATION**. |
| `credentials.json` | OAuth client file hiện diện; nội dung không được đọc hoặc đưa vào tài liệu. `.gitignore` loại trừ tên này. |

### 5.1 Hàm quan trọng theo module

#### `main.py`

- `_normalize_search_date(value)`: thử các định dạng trong `DATE_FORMATS`, trả `YYYY-MM-DD` hoặc `None`.
- `_matches_date(value, query)`: query trống khớp tất cả; trước hết thử chuỗi con không phân biệt hoa thường; sau đó so ngày đã chuẩn hóa.
- `_port_group(port)`: trả `HICT`, `Cảng 2`, `Cảng 3` hoặc `None`.
- `validate_jobs(jobs)`: gom lỗi thiếu credential/Booking/Container/Cảng và cảng không có nhóm handler.
- `_run_selected_jobs(jobs, toolbar)`: giữ thứ tự dòng trong từng nhóm; chạy nhóm ngoài HICT trước và HICT sau. Cảng 2/3 gọi placeholder.
- `SheetJobSelector`: xây giao diện; `connect()` lấy tabs; `load_month()` đọc dữ liệu; `_render_jobs()` lọc/vẽ; `_toggle_row()` chọn theo cột đầu; `start()` validate và chạy toolbar; `run()` mở mainloop.
- `RoundedInput`: Canvas vẽ viền input bo góc và đổi màu theo focus; field nhập bên trong là `tk.Entry`.

#### `common/google_sheet.py`

- `extract_spreadsheet_id(url_or_id)`: regex path `/spreadsheets/d/<id>`; nếu không khớp thử query `id`; giá trị không phải URL được dùng nguyên như ID.
- `_is_yellow_background(color)`: áp dụng ngưỡng RGB chi tiết tại mục 6.2.
- `parse_sheet_values(values, completed_rows=None)`: đọc theo vị trí cột cố định, khởi đầu row 12; chỉ giữ dòng có Booking hoặc Container.
- `_google_modules()`: import dependencies khi cần; lỗi thiếu package chuyển thành `RuntimeError`.
- `get_credentials_path()`, `get_token_path()`: xác định đường dẫn OAuth.
- `_authorized_service()`: đọc/refresh token, chạy local OAuth flow nếu chưa valid, ghi token và tạo Sheets v4 client.
- `list_month_sheets(url_or_id)`: trả `(spreadsheet_id, titles)` theo thứ tự API.
- `read_month_jobs(spreadsheet_id, sheet_title)`: tải formatted values, tải thêm grid data/format, thay VGM bằng raw numeric khi có và gọi parser.

#### `common/helpers.py`

- `StopRequested`: exception nội bộ báo yêu cầu dừng.
- `post_status()`, `checkpoint()`, `wait_for_user()`: giao tiếp worker/toolbar và chờ PLAY.
- `fill_if_empty()`, `fill_force()`, `fill_always()`: lần lượt chỉ điền khi trống, luôn ghi đè, luôn ghi đè sau khi chờ visible.
- `kilograms_to_tons()`: dùng `Decimal`, chia 1000, làm tròn `ROUND_HALF_UP` một chữ số.
- `select_if_empty()`: DevExtreme combobox; tìm và chọn kết quả đầu tiên.
- `select_port_if_needed()`: giữ nguyên trường cảng có ký tự chữ; nếu không, tìm và chọn kết quả đầu tiên.
- `check_if_needed()`: check checkbox nếu chưa checked.
- `screenshot_error()`: chụp toàn trang; nếu chụp lỗi trả chuỗi rỗng.
- `manual_intervention()`: chụp ảnh, clear resume event, báo trường/lỗi và chờ PLAY; không tự chạy lại action.
- `run_field()`: checkpoint, chạy action, chờ 500 ms, checkpoint; lỗi thường báo can thiệp và trả `False`.
- `run_stage()`: wrapper lỗi tương tự cho giai đoạn, nhưng không có delay 500 ms sau thành công.
- `install_popup_watchers()`: gắn dialog, popup/tab, console MutationObserver và locator handler; chi tiết mục 6.5.

#### `automation/hict.py`

- `login(page, toolbar)`: mở URL HICT, chờ username, điền credential và click Đăng nhập; delay cố định 2 giây.
- `open_registration(page)`: click link “CONTAINER HÀNG XUẤT”, mở “Đăng ký Giao cont hàng cho cảng”, chờ `domcontentloaded`.
- `customer_information(page, jobs, toolbar)`: kiểm tra danh sách không rỗng; chỉ điền MST nếu trống; ghi đè số lượng item; chờ người dùng kiểm tra; lưu; chọn header order detail và chờ selector phương án.
- `container_fields(page, toolbar, job)`: dựng danh sách trường có điều kiện và thực thi tuần tự qua `run_field`.
- `save_container(page, toolbar)`: Lưu, chờ/click OK, chờ popup ẩn và set resume event.
- `declare_customs(page, toolbar, job, update_all)`: khai báo số quản lý cho container cuối; khi có nhiều job sẽ cập nhật hàng loạt.
- `run(toolbar, jobs)`: khởi tạo Playwright/Chromium, watcher, stages và loop từng job; sau hoàn thành giữ browser mở tới STOP; luôn đóng context/browser.

## 6. Đặc tả dữ liệu và nghiệp vụ

### 6.1 Mô hình job

Không có schema DB hoặc lớp model. `parse_sheet_values()` tạo `dict` Python với khóa sau:

| Key | Cột nguồn | Ý nghĩa/thao tác |
|---|---:|---|
| `row_number` | — | Số dòng Google Sheet, bắt đầu từ 12. |
| `date` | B | Ngày hiển thị/tìm kiếm; không được nhập vào HICT trong luồng này. |
| `customer` | C | Hiển thị trong bảng; **không** được dùng để điền tên khách hàng trong `hict.py`. |
| `mst` | E | MST; được dùng ở thông tin khách hàng. |
| `vessel` | G | Được dùng để tìm/chọn giá trị trong trường `#slxAgent`. |
| `booking` | K | Booking; dòng đầu được dùng cho trường Booking và Customs ID. |
| `container` | L | Container; bắt buộc ở validate và dùng trong form/khai báo. |
| `seal` | M | Seal; chỉ điền nếu giá trị có truthy value và trường đang trống. |
| `type_cont` | N | Loại container; dùng để xác định ISO và Max Gross. |
| `iso` | N | Alias cùng giá trị với `type_cont`; HICT đang dùng `type_cont` để tính ISO. |
| `vgm` | O | VGM kg; chuyển sang tấn và luôn ghi đè khi giá trị truthy. |
| `eport` | P | Cảng ePort; alias của `port`, dùng điều phối. |
| `port` | P | Cảng ePort; dùng lọc, validate và chọn worker. |
| `driver` | Q | Lái xe; parse/display không có trong cột hiện tại của GUI và không dùng trong HICT. |
| `port_transship` | S | Nguồn tìm trường “Cảng đi”. |
| `port_to` | T | Nguồn tìm trường “Cảng đến”. |
| `ship_name` | U | Tên tàu; tìm/chọn trường vessel trong HICT. |
| `voyage` | V | Chuyến tàu; parse/display ở GUI nhưng không được dùng trong HICT. |
| `status` | định dạng | “Hoàn thành” nếu phát hiện ô nền vàng trong dòng, ngược lại rỗng. |
| `notes` | phần sau của K | Các dòng Booking bổ sung sau dòng đầu, ghép bằng newline; không dùng trong HICT. |

Các ô thiếu index hoặc `None` được chuyển thành chuỗi rỗng; giá trị được `str()` và `strip()`. Dòng chỉ được giữ nếu có Booking **hoặc** Container. Không có loại bỏ trùng lặp.

### 6.2 Đọc Google Sheet và trạng thái hoàn thành

1. Đọc vùng `'<tab đã escape>'!B12:V` với `valueRenderOption="FORMATTED_VALUE"`.
2. Nếu không có `values`, trả danh sách rỗng và không tải format.
3. Xác định hàng cuối bằng `11 + len(values)`.
4. Gọi `spreadsheets().get()` với `includeGridData=True`, vùng `B12:V<last_row>` và fields gồm effective/user-entered format cùng effective number/string values.
5. Duyệt các cell trong từng row. Row là hoàn thành nếu **bất kỳ cell nào** có `backgroundColor` hoặc `backgroundColorStyle.rgbColor` thỏa:

```text
red >= 0.85
green >= 0.70
blue <= 0.82
red >= green >= blue
red - green <= 0.30
```

6. Nếu cell VGM (offset 13 từ B) có `effectiveValue.numberValue`, giá trị này thay formatted string trước khi parse. Ví dụ số được lưu dạng numeric sẽ tránh dấu phân tách hiển thị; ví dụ trong test: formatted `10,100` được thay thành `10100`.
7. `parse_sheet_values()` ánh xạ theo offset cố định; code không đọc header để nhận diện cột.

### 6.3 Tìm kiếm, chọn, validate và điều phối

- Cảng được chuẩn hóa `strip().upper()`. Chuỗi chứa `HICT` → HICT; chứa `CẢNG 2`, `CANG 2`, `PORT 2` → Cảng 2; tương tự cho 3; còn lại không có nhóm.
- Query ngày rỗng khớp tất cả. Query ngày được so chuỗi con trước; nếu không khớp, cả hai giá trị được parse theo `%Y-%m-%d %H:%M:%S`, `%Y-%m-%d`, `%d/%m/%Y`, `%d/%m/%y`, sau đó so ngày ISO. Chuỗi con cho phép tìm một phần ngày.
- Booking/Container tìm kiểu contains không phân biệt hoa thường sau khi `strip()`.
- Ba bộ lọc áp dụng đồng thời; lọc cảng “Tất cả” bỏ qua điều kiện port.
- Toggle chỉ xảy ra khi click cell cột đầu của Treeview. Khóa chọn là row number.
- Khi bắt đầu, selected jobs được lấy theo thứ tự `self.jobs`, không theo thứ tự hiển thị sau filter. Lọc ẩn không xóa selection.
- Validate trước khi mở worker: credential username/password có truthy value; từng job phải có Booking, Container và Cảng; Cảng phải được nhận diện là HICT/Cảng 2/Cảng 3. Không validate MST, VGM, Seal, ISO, tên tàu, ports hoặc voyage.
- Nhóm jobs theo cảng, giữ thứ tự trong từng nhóm. Các nhóm Cảng 2/3 chạy trước HICT; HICT chạy sau. Thứ tự giữa nhóm 2 và 3 phụ thuộc thứ tự gặp trong input.
- **Hành vi quan trọng:** validate chấp nhận Cảng 2/3, nhưng worker chỉ gửi thông báo placeholder, không thực hiện đăng ký.

### 6.4 Luồng đăng ký HICT theo thứ tự thực tế

#### A. Khởi tạo và đăng nhập

1. `sync_playwright()` → `chromium.launch(headless=False)` → `browser.new_context()` → `context.new_page()`.
2. Gắn watcher vào page/context.
3. `login`: điều hướng URL HICT với `wait_until="domcontentloaded"` và timeout 15 giây; chờ `#LoginForm #Username` visible; nếu password rỗng raise `RuntimeError`; điền username/password, click button “Đăng nhập”, chờ 2000 ms.
4. `run_stage` bao login. Sau login luôn gọi `wait_for_user()` với hướng dẫn bấm PLAY; người dùng có thể hoàn tất bước xác thực trên browser nếu cần. OTP handling không có trong code.
5. `open_registration`: click link “CONTAINER HÀNG XUẤT”; click text “Đăng ký Giao cont hàng cho cảng” (partial match); chờ `domcontentloaded`.

#### B. Thông tin khách hàng

1. Nếu `jobs` rỗng, raise `ValueError`.
2. `fill_if_empty(#CUS_TAXFILENO, jobs[0]["mst"])`: chỉ điền MST của job đầu nếu input trống.
3. `fill_force(#ITEM_COUNT, len(jobs))`: luôn ghi đè số lượng bằng tổng job.
4. Click `.panel-body > div:nth-child(3).first`.
5. Dừng chờ người dùng kiểm tra thông tin/MST và PLAY.
6. Click “Lưu thông tin”; click column header “Column ORDER DETAIL NO”; chờ `#slxOperMethod` visible.

#### C. Tính ISO/Max Gross và thao tác từng container

`type_cont = str(job.get("type_cont") or "").strip().upper().replace(" ", "")`. Mapping ISO:

| Giá trị chuẩn hóa | ISO chọn |
|---|---|
| `40HC` | `40HC` |
| `40` | `40DC` |
| `20` | `20DC` |
| `45` | `45HC` |
| Khác | Giữ nguyên giá trị chuẩn hóa |

Max Gross là `"30.5"` nếu giá trị chuẩn hóa chính xác là `"20"`; các trường hợp còn lại là `"32.5"`.

Các thao tác đưa vào danh sách và chạy tuần tự:

| Thứ tự | Điều kiện | Trường/hành động | Quy tắc |
|---:|---|---|---|
| 1 | Luôn | Phương án hạ, `#slxOperMethod` | `select_if_empty` với `DATA["operation"]`. |
| 2 | `job["vessel"]` truthy | Đại lý, `#slxAgent` | `select_if_empty` với `vessel`. |
| 3 | Booking truthy | `#txtBookNo .dx-texteditor-input` | `fill_if_empty`. |
| 4 | Container truthy | `#txtContainerNo .dx-texteditor-input` | `fill_if_empty`. |
| 5 | ISO truthy | `#slxIsoBooking` | `select_if_empty` với mapping trên. |
| 6 | Seal truthy | `#txtSealNo .dx-texteditor-input` | `fill_if_empty`; giữ seal có sẵn. |
| 7 | `ship_name` truthy | `#slxVessel` | `select_if_empty`. |
| 8 | `port_transship` truthy | `#slxPortFrom` | `select_port_if_needed`. |
| 9 | `port_to` truthy | `#slxPortTo` | `select_port_if_needed`. |
| 10 | VGM truthy | `#numGrossWeight` spinbutton | Chuyển kg sang tấn; `fill_always`, do đó ghi đè giá trị có sẵn. |
| 11 | Luôn | `#txtCertifiedPlace .dx-texteditor-input` | `fill_if_empty` bằng `DATA["certified_place"]`. |
| 12 | Luôn | `#numMaxGross` spinbutton | `fill_always` bằng Max Gross; ghi đè giá trị cũ. |
| 13 | Luôn | `#slxTransportType` | `select_if_empty` với `"- Truck"`; chỉ chọn Truck nếu combobox đang trống, không ghi đè lựa chọn đã có. |
| 14 | Luôn | `#chkConfirm` | Check nếu chưa checked. |

`voyage`, `driver`, `customer`, `notes` và `iso` alias không được điền ở giai đoạn này. “Cảng đi/đến” là tên gọi ở UI code; mối quan hệ nghiệp vụ với transship/destination chỉ suy ra từ mapping cột và **NEEDS VERIFICATION**.

#### D. Xác nhận/lưu container

1. Sau mỗi action trường, `run_field()` chờ 500 ms để xử lý thay đổi/popup bất đồng bộ, rồi checkpoint trước trường tiếp theo.
2. Khi toàn bộ trường thành công, `run()` dừng chờ người dùng kiểm tra container.
3. Khi PLAY, `save_container()` click button “Lưu” exact; chờ button “ok” visible; click “ok”; chờ button ẩn; gọi `resume_event.set()` để giải phóng trạng thái pause liên quan popup thành công.
4. Nếu còn job, chạy stage click button “Tạo mới” rồi lặp từ danh sách trường. Job được xử lý tuần tự.

#### E. Khai báo hải quan/số quản lý

Sau khi lưu tất cả container, chỉ với `jobs[-1]`:

1. Chờ button “Đóng” visible và click.
2. Click button có tên bắt đầu “Khai báo tờ khai/Số quản lý h”.
3. Click tab “Số quản lý hàng hóa”.
4. Click “Thêm mới” exact; chờ `#CustomsCntrCargoItemNoCreate` visible; click field, chọn text container exact, click “Select”.
5. Click `#CustomsCntrCargoBookNoCreate`, gửi `ControlOrMeta+c`; sau đó click `#CustomsCntrCargoIdCreate` và fill bằng Booking.
6. Chờ người dùng kiểm tra, rồi click “Lưu”.
7. Nếu `len(jobs)>1`, click “Cập nhật hàng loạt” và “Xác nhận”.
8. Chờ/click “ok”; click “Đóng”; click “Quay về lô đăng ký”; gửi status hoàn tất.

Ý nghĩa chính xác của thao tác copy trong Booking field trước khi điền customs ID: **UNKNOWN**. Không có kiểm tra nội dung clipboard hoặc xác nhận server-side trong source.

### 6.5 VGM và chọn dữ liệu trong widget

#### Chuyển VGM

```text
kg = Decimal(str(value).strip())
Nếu parse lỗi, không hữu hạn, hoặc kg < 0: raise ValueError
tấn = (kg / 1000).quantize(Decimal("0.1"), ROUND_HALF_UP)
Kết quả = format(tấn, "f")
```

0 hợp lệ ở helper nhưng `container_fields()` chỉ tạo trường VGM khi `job.get("vgm")` truthy; chuỗi `"0"` truthy, numeric `0` sẽ không truthy. Dữ liệu Sheet được parse thành chuỗi.

#### DevExtreme combobox

- `select_if_empty`: chờ combobox visible; đọc `input_value` (nếu lỗi thì coi là rỗng); nếu có nội dung thì giữ nguyên. Nếu trống: click, fill từ khóa, chờ 1 giây, chờ `.dx-list-item:visible` đầu tiên và click item đầu tiên. Không đối chiếu text item với từ khóa.
- `select_port_if_needed`: bỏ qua nếu search text rỗng. Chờ `.dx-texteditor-input`; nếu giá trị hiện tại có ký tự chữ cái Unicode/Latin theo `str.isalpha()` thì giữ nguyên. Nếu có giá trị nhưng không có chữ thì clear; click, fill search, chờ 1 giây rồi click kết quả đầu tiên.
- Vì luôn chọn kết quả đầu tiên, người vận hành cần xác minh kết quả trên website.

### 6.6 Popup và dừng worker

`install_popup_watchers()` được gắn trước login:

- Dialog trình duyệt: lắng nghe `dialog`; gửi loại và nội dung dialog vào status; không tự accept/dismiss.
- Trang/tab mới: gắn listener `"popup"` cho page và `"page"` cho context để watch page mới.
- Popup HTML: init script dùng `MutationObserver`, xét các selector role dialog/alert, modal/toast, SweetAlert, jQuery UI và `.dx-popup-wrapper`; bỏ qua dropdown overlay DevExtreme; chỉ phát hiện element visible có text. Console prefix được parse JSON, chuẩn hóa whitespace và cắt tối đa 180 ký tự.
- Locator handler theo dõi một số alert/dialog/toast visible, đọc nội dung và pause trước thao tác Playwright tiếp theo.
- Khi popup nhận diện được, watcher clear `resume_event`, gửi status, sau đó `checkpoint()` chặn worker tới khi PLAY hoặc STOP. Người dùng phải thao tác popup thủ công; watcher không tự đóng.
- Ngoại lệ khi cài init script bị bỏ qua. Vì vậy không bảo đảm MutationObserver được cài ở mọi page.
- `run_field` lỗi: chụp ảnh `automation_error.png` theo working directory, báo tên trường, chờ người dùng; sau PLAY action lỗi **không được tự chạy lại**, wrapper trả `False`. `container_fields()` trả `False`, `run()` raise lỗi và kết thúc flow. Việc người dùng bấm PLAY không khôi phục từ trường kế tiếp trong trường hợp action đã throw.
- Popup được phát hiện độc lập với exception có thể pause một thao tác đang chạy và tiếp tục sau PLAY. Mức độ đồng bộ cụ thể phụ thuộc thời điểm HICT phát popup và Playwright event handling; cần xác minh end-to-end với website.

### 6.7 Dữ liệu output và tác động phụ

- Google Sheets chỉ được đọc theo OAuth readonly scope; code không cập nhật màu/giá trị trạng thái về Sheet.
- Tác động ngoài: lưu thông tin khách hàng/container và khai báo trên HICT thông qua thao tác UI.
- Không có transaction xuyên nhiều container. Nếu job sau lỗi, các job trước có thể đã được lưu; source không rollback.
- Ảnh lỗi nếu chụp được ghi theo đường dẫn tương đối trong thư mục làm việc.
- Token OAuth được tạo/cập nhật ở thư mục cấu hình người dùng.
- Không ghi local DB hoặc export file dữ liệu trong luồng chuẩn.

## 7. Database, API và giao tiếp ngoài

### 7.1 Database

**NOT FOUND:** không có database, bảng, schema, PK/FK, index, migration, seed hoặc SQL CRUD trong source. Không được tạo DB khi tái triển khai nếu mục tiêu là giữ nguyên kiến trúc/hành vi hiện tại.

Google Sheet là nguồn dữ liệu dạng bảng bên ngoài, không phải database được quản lý bởi ứng dụng. Cấu trúc cột thực tế được quy định trong mục 6.1.

### 7.2 Google Sheets API và OAuth

**HTTP API trực tiếp:** code dùng Google API Python client, nên URL HTTP cụ thể, headers đầy đủ, status handling và body serialization do thư viện tạo; repository không định nghĩa trực tiếp các request HTTP.

Các thao tác client có căn cứ trong source:

| Operation | Request parameters | Response fields được đọc |
|---|---|---|
| Liệt kê tabs | `spreadsheets().get(spreadsheetId=<id>, fields="sheets.properties.title")` | `sheets[].properties.title` |
| Đọc giá trị | `spreadsheets().values().get(spreadsheetId=<id>, range="'<tab>'!B12:V", valueRenderOption="FORMATTED_VALUE")` | `values` |
| Đọc grid/format | `spreadsheets().get(spreadsheetId=<id>, ranges=["'<tab>'!B12:V<last>"], includeGridData=True, fields=...)` | `sheets[].data[].rowData[].values[]`, effective values và background formats |

Ví dụ cấu trúc response rút gọn, minh họa theo fields code sử dụng (không phải dữ liệu live):

```json
{
  "sheets": [
    { "properties": { "title": "Tên tab" } }
  ]
}
```

```json
{
  "values": [
    ["ngày", "khách", "", "MST", "...", "booking", "container"]
  ]
}
```

OAuth scope: `https://www.googleapis.com/auth/spreadsheets.readonly`. OAuth client dạng Desktop app được đọc từ `GOOGLE_CLIENT_SECRETS` hoặc `credentials.json`; lần đầu dùng `InstalledAppFlow.run_local_server(port=0)`. Nếu token tồn tại và expired có refresh token thì refresh. Token không valid/không tồn tại dẫn tới OAuth flow. HTTP status/error cụ thể và timeout Google API: **được giao cho client library, không cấu hình trong source**.

### 7.3 HICT

- Không thấy HTTP client/API HICT trực tiếp.
- Tương tác thông qua Chromium/Playwright DOM, selector CSS, role/text locator, browser dialog và click/fill.
- Endpoint nội bộ của website, API XHR/fetch, request/response schema, authorization roles và server-side validation: **UNKNOWN / NEEDS VERIFICATION**.
- Không có ví dụ HTTP request/response HICT nào trong source; không được tự tạo giả định về API.

## 8. Giao diện người dùng

### 8.1 Cửa sổ chọn job

- Tkinter window tiêu đề “PORT AUTOMATION - Google Sheets”, kích thước tối thiểu 800×600, phóng to sau idle; dùng ttk theme `clam` nếu có.
- Khu kết nối: input URL bo góc và nút **Kết nối Sheet**.
- Khu điều khiển: combobox tab và lọc cảng (`Tất cả`, `HICT`, `Cảng 2`, `Cảng 3`).
- Bộ lọc tức thời: Ngày, Số Booking, Container; cập nhật khi gõ và khi Enter.
- Treeview không dùng native selection; dấu `[ ]`/`[x]` giả lập tại cột Chọn.
- Các cột hiển thị: Chọn, Ngày, MST, Khách, Booking, Container, Port transship, Port to, Tên tàu, Chuyến tàu, VGM, Cảng ePort, Trạng thái.
- Có thanh cuộn dọc/ngang; không có phân trang.
- Label số dòng: số dòng đang hiển thị / tổng job đã load và số dòng đã chọn.
- Nút **Chạy dòng đã chọn**.

### 8.2 Trạng thái và lỗi

- Kết nối lỗi: messagebox “Không thể kết nối Google Sheets”; không có tabs: “Không tìm thấy Sheet”.
- Đọc tab lỗi: messagebox “Không thể đọc Sheet”.
- Không chọn job: warning; validate lỗi: error messagebox ghép các lỗi từng dòng.
- Khi kết nối tab đầu tiên được chọn tự động và nạp ngay. Khi đổi tab, jobs/selection bị clear trước khi đọc.
- `start()` clear selection và ẩn cửa sổ chính sau validate; sau khi toolbar đóng, cửa sổ chính được hiện lại, phóng to và đưa lên trước.
- Không có loading spinner, pagination, hoặc chế độ sửa dữ liệu Sheet trong ứng dụng.

### 8.3 Toolbar

- Cửa sổ nổi trên cùng 390×205, ba nút **PLAY**, **PAUSE**, **STOP**, status text; kéo được bằng header.
- Nút minimize ẩn toolbar và tạo cửa sổ nhỏ “Mở Toolbar”; nút show khôi phục toolbar.
- Queue được poll mỗi 100 ms; chỉ message `status` được hiển thị. `finished` không có xử lý giao diện riêng.
- PLAY tạo worker daemon nếu chưa chạy; nếu worker đang sống thì set resume event và gửi status tiếp tục.
- PAUSE clear resume event, có hiệu lực tại checkpoint, không hủy thao tác Playwright đang thực hiện.
- STOP set stop event và resume event để giải phóng worker chờ; browser được đóng trong `finally` của HICT.
- Nút đóng toolbar gọi STOP rồi schedule destroy sau 500 ms. Worker là daemon thread.

## 9. Luồng end-to-end

### 9.1 Flowchart

```mermaid
flowchart TD
    A[Chạy main.py] --> B[Nhập hoặc giữ URL Google Sheets]
    B --> C[Kết nối: OAuth và liệt kê tabs]
    C --> D[Chọn tab đầu tiên hoặc tab khác]
    D --> E[Đọc B12:V và format]
    E --> F[Parse job, VGM raw và trạng thái vàng]
    F --> G[Lọc ngày/Booking/Container/cảng]
    G --> H[Chọn dòng]
    H --> I{Validate}
    I -- lỗi --> J[Messagebox; người dùng sửa Sheet/cấu hình]
    I -- đạt --> K[Mở FloatingToolbar]
    K --> L[PLAY chạy worker]
    L --> M[Nhóm theo cảng]
    M --> N[Cảng 2/3: status placeholder]
    M --> O[HICT: login và checkpoint người dùng]
    O --> P[Thông tin khách hàng, kiểm tra rồi lưu]
    P --> Q[Loop từng container: fields → kiểm tra → lưu]
    Q --> R{Còn container?}
    R -- Có --> S[Click Tạo mới] --> Q
    R -- Không --> T[Khai báo số quản lý cho job cuối]
    T --> U{Có nhiều job?}
    U -- Có --> V[Cập nhật hàng loạt và xác nhận]
    U -- Không --> W[Đóng/Quay về lô đăng ký]
    V --> W
    W --> X[Giữ browser mở tới STOP]
    X --> Y[Đóng context/browser; hiện lại GUI]
```

### 9.2 Sequence diagram

```mermaid
sequenceDiagram
    actor User as Người dùng
    participant GUI as Tkinter main.py
    participant Sheets as Google Sheets API
    participant Toolbar as FloatingToolbar
    participant HICT as automation/hict.py
    participant Browser as Playwright/Chromium

    User->>GUI: Kết nối Sheet
    GUI->>Sheets: OAuth + list tabs
    Sheets-->>GUI: tab titles
    GUI->>Sheets: đọc B12:V và grid format
    Sheets-->>GUI: values + formats
    GUI-->>User: hiển thị, lọc, chọn jobs
    User->>GUI: Chạy dòng đã chọn
    GUI->>GUI: validate + dispatch theo cảng
    GUI->>Toolbar: tạo toolbar
    User->>Toolbar: PLAY
    Toolbar->>HICT: worker chạy
    HICT->>Browser: login, mở form, nhập dữ liệu
    Browser-->>Toolbar: popup/status watcher (nếu phát hiện)
    Toolbar-->>User: chờ xử lý thủ công và PLAY
    User->>Browser: kiểm tra/sửa/đóng popup
    User->>Toolbar: PLAY
    HICT->>Browser: lưu container và khai báo
    HICT-->>User: hoàn tất, chờ STOP
    User->>Toolbar: STOP
    HICT->>Browser: đóng context/browser
    Toolbar-->>GUI: toolbar kết thúc
```

## 10. Lỗi, logging và bảo mật

### 10.1 Xử lý lỗi

- Google API/parse lỗi khi connect/load được bắt trong GUI và hiển thị messagebox.
- `run_field` và `run_stage` bắt exception thường, chụp ảnh, báo status, chờ PLAY; không retry action.
- Lỗi từng trường làm `container_fields()` trả false; `hict.run()` raise `RuntimeError`, worker hiển thị “Quy trình gặp lỗi: …”; BrowserContext/Browser được đóng qua `finally`.
- `StopRequested` được HICT bắt riêng và đưa status “Đã nhận lệnh STOP.”
- `_worker()` của toolbar bắt mọi exception còn lại, chuyển nội dung exception thành status; không có stack trace trên GUI. `manual_intervention()` in lỗi ra stdout.
- `screenshot_error()` bắt exception khi chụp và trả chuỗi rỗng; lỗi chụp ảnh không được báo riêng.
- Watcher bỏ qua exception khi cài init script. Đây là hành vi code hiện tại.
- Không có retry lưu, idempotency key, rollback, transaction, hoặc tự đối chiếu trạng thái lưu.

### 10.2 Authentication/authorization

- Google: OAuth Desktop, chỉ scope readonly spreadsheet. Quyền xem spreadsheet còn phụ thuộc user Google đã xác thực.
- HICT: username/password dùng để đăng nhập UI. OTP hoặc xác thực bổ sung do người dùng thao tác thủ công.
- Không có user account nội bộ, role/permission layer, session/token nội bộ hay endpoint authorization trong application.
- Cookie/session HICT được giữ trong BrowserContext tạm thời trong một lần chạy; context đóng khi kết thúc/dừng.

### 10.3 Bảo mật dữ liệu

- Source hiện có fallback credential HICT tĩnh; môi trường biến `HICT_USERNAME`/`HICT_PASSWORD` ghi đè nhưng không bắt buộc nếu fallback có giá trị. Đây là rủi ro triển khai. Không phát hành lại fallback.
- `credentials.json` hiện ở thư mục nhưng bị `.gitignore`; cần kiểm soát riêng việc phân phối và lưu trữ. Không đưa OAuth JSON/token vào Git hoặc log.
- OAuth token lưu dạng JSON tại thư mục người dùng; quyền file/ mã hóa ổ đĩa không được cấu hình trong code.
- Ảnh lỗi có thể chứa dữ liệu Sheet/HICT trên màn hình và được ghi vào working directory; phải bảo vệ/xóa theo quy định vận hành bên ngoài ứng dụng. Code không có chính sách retention.
- `print` lỗi và status có thể chứa nội dung exception; chính sách lưu console log chưa xác định.
- HTTPS được dùng cho URL HICT và Google API theo thư viện, nhưng kiểm tra TLS tùy client/platform; cấu hình TLS không được tùy biến trong source.

## 11. Hướng dẫn tái triển khai

Các bước dưới đây tái tạo kiến trúc/hành vi đã quan sát, không thay thế các phần `UNKNOWN`. Không sao chép credential/fallback hoặc ID spreadsheet cũ. HICT cần tài khoản test và môi trường được phép sử dụng.

### Bước 1 — Chuẩn bị môi trường

- **Mục đích:** Có máy Windows desktop, Python/Tkinter, quyền cài package và kết nối Internet.
- **File:** Chưa cần tạo.
- **Cấu hình:** Python chính thức có Tcl/Tk; phiên bản dự án chưa pin. Nên dùng phiên bản đã kiểm thử trong môi trường triển khai và ghi lại rõ.
- **Lệnh:** `py --version`; kiểm tra `py -c "import tkinter; print('Tk OK')"`.
- **Kết quả/gate:** Python khởi chạy được và Tkinter import thành công. Nếu không, chưa tiếp tục.

### Bước 2 — Tạo project và cài dependencies

- **Mục đích:** Tạo virtual environment cô lập.
- **File cần có:** `requirements.txt` theo lower-bound trong mục 3.1.
- **Lệnh PowerShell:**

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

- **Kết quả/gate:** Imports Playwright/Google Auth thành công; Chromium được cài.

### Bước 3 — Tạo cấu trúc thư mục

- **Mục đích:** Tách GUI, helpers, automation theo cảng và config.
- **File cần tạo:** `main.py`; `common/{__init__.py,constants.py,google_sheet.py,helpers.py,toolbar.py}`; `automation/{__init__.py,hict.py,port_2.py,port_3.py}`; `config/{__init__.py,hict_config.py}`; `tests/`.
- **Lệnh PowerShell:**

```powershell
New-Item -ItemType Directory -Force common, automation, config, tests
New-Item -ItemType File -Force common\__init__.py, automation\__init__.py, config\__init__.py
```

- **Kết quả/gate:** Import package thành công. Không tạo backend/database vì không có trong source.

### Bước 4 — Thiết lập OAuth Google

- **Mục đích:** Cho phép đọc spreadsheet.
- **File/cấu hình:** Tạo OAuth Client ID kiểu Desktop app theo Google Cloud; đặt file ngoài version control; chỉ cấu hình `GOOGLE_CLIENT_SECRETS` nếu khác `<project-root>\credentials.json`.
- **Lệnh PowerShell (tùy chọn):**

```powershell
$env:GOOGLE_CLIENT_SECRETS = "C:\secure-path\oauth-client.json"
$env:GOOGLE_SHEET_URL = "https://docs.google.com/spreadsheets/d/<ID>/edit"
```

- **Kết quả/gate:** Tài khoản được cấp quyền Viewer; OAuth browser flow có thể hoàn tất. Không tiếp tục nếu scope hoặc quyền chia sẻ không đủ.

### Bước 5 — Tái tạo module đọc Sheet

- **Mục đích:** Liệt kê tabs, đọc B12:V và parse theo mapping cố định mục 6.1.
- **File:** `common/google_sheet.py`.
- **Cấu hình:** readonly scope; lưu token theo đường dẫn mục 3.3; không đọc header để xác định cột.
- **Kiểm thử:** Chạy `python -m unittest discover -s tests -p "test_google_sheet.py" -v`.
- **Kết quả/gate:** Parser trả row 12 trở đi, bỏ dòng không Booking và Container, phát hiện màu vàng và ưu tiên raw VGM number.

### Bước 6 — Tái tạo GUI và validation

- **Mục đích:** Kết nối Sheet, hiển thị/filter/select jobs và kiểm tra đầu vào.
- **File:** `main.py`.
- **Cấu hình:** Kết nối URL có thể lấy từ env hoặc input; không tái bản spreadsheet ID cụ thể.
- **Logic bắt buộc:** Giữ bộ lọc/ngày/selection và rule validate như mục 6.3, kể cả việc port2/3 hiện chỉ placeholder.
- **Lệnh kiểm tra sau khi tạo module:** `.\.venv\Scripts\python.exe -c "import main; print('main import OK')"`
- **Kết quả/gate:** GUI hiển thị đúng cột và lọc đúng; một test date có thể chạy bằng unittest.

### Bước 7 — Tái tạo đồng bộ toolbar

- **Mục đích:** Worker automation chạy riêng nhưng UI vẫn hoạt động.
- **File:** `common/toolbar.py`, `common/helpers.py`, `common/constants.py`.
- **Logic bắt buộc:** Queue status, `resume_event`, `stop_event`, checkpoint 0.2 giây, PLAY/PAUSE/STOP, 15s timeout và 1s search delay.
- **Lệnh kiểm tra:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_helpers.py" -v`
- **Kết quả/gate:** Pause chỉ chặn tại checkpoint; STOP giải phóng worker đang chờ.

### Bước 8 — Thiết lập cấu hình HICT an toàn

- **Mục đích:** Cấu hình URL, credential và default fields.
- **File:** `config/hict_config.py`.
- **Cấu hình:** `HICT_USERNAME`, `HICT_PASSWORD`; chỉ lấy từ secret store/environment khi triển khai. Source cũ có fallback tĩnh nhưng không nên tái tạo fallback đó.
- **Lệnh PowerShell (đặt secret tại runtime, không ghi vào file):** `$env:HICT_USERNAME = "<username được cấp>"; $env:HICT_PASSWORD = "<password được cấp>"`.
- **Lưu ý:** Đây là thay đổi bảo mật so với source cũ, cần ghi nhận rõ khi yêu cầu parity tuyệt đối. Không thể tái triển khai an toàn nếu credential không được cấp.
- **Kết quả/gate:** Cấu hình không chứa secret trong Git; tài khoản test hợp lệ.

### Bước 9 — Xây automation HICT

- **Mục đích:** Tái tạo theo đúng thứ tự login, thông tin khách hàng, fields container, save, customs.
- **File:** `automation/hict.py`.
- **Cấu hình:** Selector/nhãn lấy từ hành vi code mục 6.4; `headless=False`; Playwright Chromium.
- **Lệnh kiểm tra:** `.\.venv\Scripts\python.exe -c "from automation import hict; print('HICT module import OK')"`
- **Kết quả/gate:** Trên môi trường test được ủy quyền, từng thao tác nhìn thấy được và kết quả được xác minh thủ công. Không chạy dữ liệu production đến khi xác minh selector và quy tắc server.

### Bước 10 — Xây popup và xử lý can thiệp

- **Mục đích:** Cho người vận hành xem popup, xử lý thủ công rồi nhấn PLAY.
- **File:** `common/helpers.py`.
- **Logic:** Theo dõi dialog, popup HTML, tab mới và locator handler; không tự đóng popup. Lưu ý action lỗi trả false và không retry; không mô tả hoặc thay đổi thành tự resume từ field kế tiếp nếu chưa có yêu cầu/spec mới.
- **Lệnh kiểm tra:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_helpers.py" -v`
- **Kết quả/gate:** Kiểm tra một popup browser dialog, một popup HTML và một alert vẫn mở; xác minh worker không chạy thao tác tiếp theo trước PLAY. Cần xác minh thực tế với website.

### Bước 11 — Tích hợp dispatch và placeholder

- **Mục đích:** Chạy đúng handler theo trường cảng.
- **File:** `automation/port_2.py`, `automation/port_3.py`, `_run_selected_jobs()` trong `main.py`.
- **Logic:** Giữ nhóm port và thứ tự hiện tại; port2/3 chỉ báo chưa cấu hình. Muốn tự động hóa các cảng này là tính năng mới, không thuộc parity.
- **Lệnh kiểm tra:** `.\.venv\Scripts\python.exe -c "from automation import port_2, port_3; print('port placeholders import OK')"`
- **Kết quả/gate:** Cảng lạ bị validate; port2/3 không được báo nhầm là đã đăng ký thành công.

### Bước 12 — Chạy hệ thống

- **Mục đích:** Khởi chạy GUI.
- **Lệnh:** `.\.venv\Scripts\python.exe main.py`.
- **Kết quả/gate:** Cửa sổ chọn công việc xuất hiện; kết nối Sheet; OAuth cần thiết; dữ liệu tab đầu tiên hiển thị.

### Bước 13 — Kiểm thử

- **Mục đích:** Kiểm tra parse, helper, UI date filtering và parity HICT.
- **Lệnh:** `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`.
- **Kết quả/gate:** Unit tests đạt; E2E chỉ thực hiện trên tài khoản/Sheet/website test được cấp phép. Danh sách test mục 12.

### Bước 14 — Build và deploy

- **Mục đích:** Đóng gói/phân phối ứng dụng desktop.
- **File/công cụ:** Repository không định nghĩa packaging/build tool hoặc installer. **UNKNOWN**: quy trình deploy chính thức.
- **Lệnh hiện có:** Không có lệnh build/package. Kiểm tra dependency bằng `.\.venv\Scripts\python.exe -m pip check`; lệnh chạy trực tiếp là `.\.venv\Scripts\python.exe main.py`.
- **Cấu hình trước phát hành:** Không bundle `credentials.json`, token, fallback password hoặc dữ liệu test; cài Chromium; cấu hình secret ngoài source; quy định retention cho ảnh lỗi.
- **Kết quả/gate:** Chỉ triển khai sau kiểm thử trên máy Windows đích và xác nhận quyền sử dụng HICT/Google.

## 12. Kiểm thử và xác minh

### 12.1 Kết quả kiểm thử hiện tại

Đã chạy `.\.venv\Scripts\python.exe -m unittest discover -s tests -v`: **22 tests passed**. Kiểm thử dùng mocks/fake values, không xác minh website HICT hoặc Google live.

### 12.2 Test cases hiện có trong repository

Các bước dưới đây mô tả test hiện hữu theo hành vi được assert, không phải xác nhận E2E production.

| ID | Chức năng / điều kiện và dữ liệu kiểm thử | Bước chính | Kết quả mong đợi |
|---|---|---|---|
| GS-01 | Parse các trường ở offset B:V; dòng đầu tiên tương ứng row 12 | Gọi `parse_sheet_values()` với hàng giả lập | Booking, container, MST, ISO, VGM, cảng, tàu… map đúng; row=12; booking lines sau thành notes. |
| GS-02 | Dòng không có cả Booking và Container | Parse một dòng rỗng và một dòng hợp lệ | Chỉ dòng hợp lệ được giữ; row number vẫn phản ánh vị trí Sheet. |
| GS-03 | `completed_rows=[True, False]` | Parse hai job | Job đầu status “Hoàn thành”, job hai rỗng. |
| GS-04 | RGB vàng, trắng, hồng | Gọi `_is_yellow_background()` | Vàng theo ngưỡng được nhận; trắng/hồng mẫu không được nhận. |
| GS-05 | Mock Sheets values/format có numeric VGM và nền vàng | Gọi `read_month_jobs()` | Gọi range `'<tab>'!B12:V12`, bật `includeGridData`, status hoàn thành và VGM lấy raw number. |
| GS-06 | Google Sheets URL và raw ID | Gọi `extract_spreadsheet_id()` | Trích ID từ path hoặc trả nguyên raw ID. |
| HP-01 | Resume clear, stop set | Gọi `checkpoint()` | Raise `StopRequested`, không ghi đè status khi đang paused. |
| HP-02 | Console chứa prefix popup HTML + text | Kích hoạt console callback | Status có text popup và resume event bị clear. |
| HP-03 | Browser dialog type/message | Kích hoạt dialog callback | Status có message dialog; không auto-dismiss. |
| HP-04 | Popup callback trong thread và resume clear | Kích hoạt watcher, rồi set resume event | Worker bị block trước PLAY và kết thúc chờ sau PLAY. |
| HP-05 | Locator popup visible | Gọi locator handler trong thread | Nội dung popup được báo; handler chờ PLAY; selector list có `.dx-dialog:visible`. |
| HP-06 | Field đã có giá trị, gọi `fill_always` | Gọi helper với giá trị mới | `fill` được gọi để ghi đè. |
| HP-07 | `fill_if_empty` input đang có nội dung | Gọi helper | Trả false và không gọi `fill`. |
| HP-08 | Combobox trống, kết quả đầu tiên visible | Gọi `select_if_empty` | Nhập từ khóa, chờ `SELECT_SEARCH_DELAY`, click kết quả đầu tiên. |
| HP-09 | Cảng hiện có tên chứa chữ cái | Gọi `select_port_if_needed` | Trả false, không clear/tìm lại. |
| HP-10 | Cảng hiện có chuỗi số | Gọi helper | Clear giá trị cũ, nhập search text và tiếp tục chọn. |
| HP-11 | Cảng rỗng, có kết quả | Gọi helper | Chờ 1 giây và click item đầu. |
| HP-12 | VGM 10100, 9100, 8300 kg | Gọi `kilograms_to_tons()` | Trả `10.1`, `9.1`, `8.3`. |
| HP-13 | VGM không phải số | Gọi converter | Raise `ValueError`. |
| MN-01 | Sheet datetime và query ngày dd/mm/yyyy tương đương | Gọi `_matches_date()` | Khớp cùng ngày. |
| MN-02 | Query partial date và query rỗng | Gọi `_matches_date()` | Partial match true; query rỗng true. |
| MN-03 | Query là ngày khác | Gọi `_matches_date()` | Trả false. |

### 12.3 Bổ sung kiểm thử parity trước triển khai

Các test sau **chưa có** trong repository; cần tạo khi có môi trường website/Sheet test và oracle kết quả được xác nhận.

| ID | Điều kiện/dữ liệu | Bước | Kết quả mong đợi |
|---|---|---|---|
| E2E-01 | Sheet thử có tabs và dòng giả lập theo B:V | Kết nối, chọn tab, tải | Tabs theo API order; row mapping, status và bộ lọc giống source. |
| E2E-02 | Thiếu credential, Booking, Container hoặc cảng; cảng lạ | Chọn job và chạy | Mỗi lỗi được báo trước khi Chromium mở. |
| E2E-03 | Nhiều job thuộc HICT/Cảng 2/Cảng 3 | Chạy theo input order | Nhóm ngoài HICT trước; thứ tự trong nhóm giữ nguyên; port2/3 chỉ status placeholder. |
| E2E-04 | HICT login hợp lệ và OTP (nếu site yêu cầu) | PLAY, đăng nhập, xử lý OTP thủ công | Login không tự nhập OTP; chờ xác nhận người dùng trước mở registration. |
| E2E-05 | Form khách hàng có MST sẵn | Chạy phần khách hàng | MST không bị ghi đè; ITEM_COUNT bị ghi đè; người dùng được dừng kiểm tra trước Lưu thông tin. |
| E2E-06 | Container form có dữ liệu hiện hữu | Chạy field sequence | Field dùng `fill_if_empty` được giữ; VGM/Max Gross luôn ghi đè; phương tiện chỉ default Truck nếu trống. |
| E2E-07 | ISO `20`, `40`, `45`, `40HC` và loại khác | Chạy mapping HICT | Kết quả theo mapping mục 6.4; Max Gross 30.5 chỉ cho `20`, trường hợp khác 32.5. |
| E2E-08 | Popup browser dialog/HTML trong lúc nhập | Để popup xuất hiện giữa hai thao tác | Worker báo text/loại popup, không tự đóng, không chạy thao tác tiếp theo cho đến PLAY. |
| E2E-09 | Một field action ném exception | Gây lỗi trên môi trường test | Ảnh lỗi/status; chờ PLAY; không tự retry; flow hiện tại kết thúc nếu `container_fields` trả false. |
| E2E-10 | Lưu container và OK thành công | Người dùng xác nhận từng container | Click Lưu/OK, chờ OK ẩn, tiếp tục `Tạo mới` khi còn job. |
| E2E-11 | Một job và nhiều job | Chạy khai báo customs | Job cuối được khai báo; update-all chỉ chạy khi có nhiều job. |
| E2E-12 | Lưu timeout hoặc trạng thái không rõ | Cố ý mô phỏng timeout trên site test | Không chạy lại mù; người vận hành kiểm tra website trước khi retry để tránh tạo trùng. |
| PAR-01 | Bộ dữ liệu giả lập giống nhau trên bản cũ và bản tái triển khai | Chạy parser, filters, VGM, mapping và browser test song song | So sánh job dictionaries, lựa chọn trường, giá trị sau convert, thứ tự tác vụ và kết quả lưu. Sai khác phải được giải thích trước phát hành. |

## 13. Rủi ro, giới hạn và thông tin chưa xác minh

### 13.1 Khác biệt giữa code và tài liệu kèm theo

| Nội dung | README/`LUONG_CHAY.md` mô tả | Source hiện tại |
|---|---|---|
| Mapping dữ liệu | `LUONG_CHAY.md` nói parser tìm cột theo tiêu đề | `google_sheet.py` dùng vị trí cố định B:V; không đọc header. |
| `test.py` | README ghi là launcher tương thích | File hiện chứa dữ liệu vận hành tĩnh, không phải launcher. |
| Giữ nguyên mọi trường | README diễn đạt trường đã có được giữ | Code giữ các trường dùng `fill_if_empty`; VGM/Max Gross luôn overwrite; `ITEM_COUNT` luôn overwrite; cổng chỉ giữ nếu có chữ. |
| Dừng khi popup | README nói watcher báo trạng thái và không tự đóng | Code hiện còn clear `resume_event` và checkpoint chờ PLAY qua dialog, MutationObserver console callback và locator handler. |
| Lỗi field/manual | Tài liệu nói người dùng sửa và nhấn PLAY | `run_field` không chạy lại action lỗi; sau khi return false, `container_fields` false và HICT flow raise/kết thúc. |
| Trạng thái Sheet | Mô tả vàng là hoàn thành | Code thực sự đọc màu của bất kỳ cell nào trong vùng B:V và không ghi trạng thái ngược về Sheet. |
| Cảng 2/3 | Được liệt kê như quy trình có thể dispatch | Handler hiện chỉ post status, không làm automation. |

### 13.2 Logic dễ tái triển khai sai

- Cột cố định, offset tính từ B, bắt đầu row 12; không có header detection.
- Booking nhiều dòng: chỉ dòng đầu là Booking, phần còn lại thành `notes`.
- Dòng được giữ nếu Booking **hoặc** Container có dữ liệu, nhưng validate yêu cầu cả hai.
- Màu hoàn thành xét mọi cell; cần giữ đúng ngưỡng RGB và format fallback.
- VGM ưu tiên `effectiveValue.numberValue`; đổi kg→tấn, decimal half-up một chữ số.
- `fill_if_empty` bảo toàn dữ liệu có sẵn (đặc biệt Booking, Container, Seal, MST, các combobox); VGM và Max Gross ghi đè có chủ ý.
- Phương tiện là `- Truck` chỉ khi selector trống, không phải luôn ghi đè Truck.
- Widget tìm kết quả đầu tiên, không xác nhận item text tương ứng search text.
- Job customs lấy `jobs[-1]`; thao tác update-all chỉ khi nhiều hơn một job.
- PAUSE/STOP không interrupt ngay thao tác Playwright; checkpoint quyết định lúc worker nhận tín hiệu.
- Nhóm HICT được sắp sau các nhóm cảng khác; thứ tự job trong group vẫn được giữ.
- Các bước website không có transaction/rollback; chạy lại có thể tạo tác vụ trùng.

### 13.3 Thông tin chưa đủ để triển khai tương đương production

1. Quy tắc nghiệp vụ đầy đủ và nguồn chuẩn cho từng cột; code có trường parse nhưng không sử dụng.
2. Ý nghĩa chính xác của `vessel` dùng cho “Đại lý”, `ship_name` dùng cho “Tên tàu”, và quan hệ `port_transship` với “Cảng đi”.
3. Xác nhận ý nghĩa thao tác copy Booking field trước khi điền Customs ID.
4. Danh sách ISO, cảng, đại lý hợp lệ và quy tắc selection khi có nhiều kết quả.
5. HICT test account, quyền truy cập, dữ liệu hợp lệ, quy tắc OTP và môi trường sandbox.
6. Tính ổn định/phiên bản của DOM, selectors, nội dung alert, quy tắc save và success response hiện tại của HICT.
7. Expected state trên website sau timeout, lỗi validation hoặc đóng browser.
8. Chính sách bảo quản/xóa ảnh lỗi, token, log và dữ liệu vận hành.
9. Phiên bản Python chính thức, OS ngoài Windows, build installer, deploy/upgrade/rollback.
10. Nội dung dữ liệu của file `test.py` không được đưa vào tài liệu; không thể xác định có công cụ nội bộ nào dùng file này.
11. Working tree chưa sạch; không có lịch sử commit trong tài liệu để xác định thay đổi nào là baseline phát hành.

## 14. Tự đánh giá khả năng tái tạo

| Câu hỏi | Kết luận |
|---|---|
| Tạo lại cấu trúc module chính? | **Có**, cấu trúc và trách nhiệm đã được kiểm kê. |
| Tạo lại database? | **Không áp dụng**; source không có database. |
| Tái tạo parser, GUI, toolbar và helper? | **Có ở mức logic code**, nhưng cần source-level acceptance tests và kiểm tra UI trên Windows. |
| Tái tạo toàn bộ HICT nghiệp vụ chính? | **Một phần**: thứ tự, selector, điều kiện và mapping được mô tả; không thể cam kết production do website/DOM/quy tắc server và ý nghĩa một số trường chưa xác minh. |
| Tái tạo API? | Google API client operations và OAuth scope được mô tả; không có API HICT trực tiếp. |
| Tái tạo giao diện desktop? | **Có ở mức cấu trúc và hành vi chính**; chi tiết pixel/theme có thể lấy từ code nhưng cần kiểm tra trực quan trên Windows. |
| Chạy không cần hỏi thêm người phát triển? | **Không** nếu yêu cầu chạy live tương đương: cần cấp OAuth, Sheet, HICT credentials/test access và xác minh các điểm mục 13.3. |

### Đánh giá cuối

Tài liệu đủ để đội mới dựng lại cấu trúc, luồng dữ liệu, điều kiện và hành vi automation có thể quan sát. Tài liệu **không thể bảo đảm tái tạo độc lập production mà không cần xác minh bổ sung**, vì hệ thống phụ thuộc dịch vụ HICT ngoài source, credential/Sheet bị lược bỏ có chủ ý, working tree đang có thay đổi chưa commit và một số quan hệ nghiệp vụ chưa được xác nhận. Mọi mục `UNKNOWN / NEEDS VERIFICATION` phải được giải quyết bằng tài khoản/môi trường thử hợp lệ trước khi phát hành; không suy đoán hoặc thay đổi quy tắc để lấp khoảng trống.
