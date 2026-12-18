# PORT AUTOMATION

Ứng dụng desktop Python hỗ trợ tự động hóa một số thao tác trên cổng điện tử cảng. Giao diện điều khiển viết bằng Tkinter; thao tác website dùng Playwright và Chromium.

## Cấu trúc và trách nhiệm từng file

| File | Vai trò |
|---|---|
| `main.py` | Giao diện kết nối Google Sheets, tìm theo ngày/Booking/Container, lọc cảng HICT/NDV/HATECO/VIP GREEN, chọn công việc và khởi chạy worker. |
| `common/google_sheet.py` | OAuth Google Sheets, lưu/refresh token và đọc các cột cố định từ dòng 12. |
| `automation/hict.py` | Quy trình HICT. Đăng nhập một lần rồi xử lý tuần tự các dòng được chọn; trường đã có dữ liệu được giữ nguyên. |
| `automation/NDV.py` | Quy trình SmartPort Nam Đình Vũ; dữ liệu Booking/Container được ánh xạ từ từng dòng Google Sheets được chọn. |
| `automation/hateco.py` | Quy trình ePort HATECO; dữ liệu tàu, Booking, container và khách hàng được ánh xạ từ Google Sheets theo cùng mô hình worker với NDV. |
| `automation/vipGreen.py` | Quy trình ePort VIP Green; dữ liệu MST, tàu/chuyến, Booking, container và hàng hóa được ánh xạ từ Google Sheets, có checkpoint trên toolbar. |
| `common/toolbar.py` | Lớp `FloatingToolbar`: giao diện PLAY / PAUSE / STOP, hiển thị trạng thái và chạy worker trong thread riêng. |
| `common/helpers.py` | Các helper dùng chung: điền/chọn trường, checkpoint, chờ người dùng, xử lý can thiệp thủ công, chụp ảnh lỗi và theo dõi popup. |
| `common/constants.py` | Thời hạn chờ mặc định của Playwright và độ trễ tìm kiếm danh sách. |
| `config/hict_config.py` | URL HICT, thông tin đăng nhập và các giá trị mặc định của biểu mẫu. |
| `requirements.txt` | Khai báo Playwright, python-dotenv và các thư viện Google Sheets OAuth/API. Tkinter thường được cung cấp cùng bản Python trên Windows. |
| `.env` | Tệp cấu hình nội bộ chứa tài khoản, mật khẩu và link; tệp này bị `.gitignore` bỏ qua và không được commit. |
| `.env.example` | Mẫu tên biến môi trường, không chứa giá trị bí mật thực tế. |
| `automation/__init__.py`, `common/__init__.py`, `config/__init__.py` | Đánh dấu các thư mục là Python package và mô tả ngắn mục đích của từng package. |

Các hàm Python có docstring giải thích mục đích, hành vi và một số trường hợp lỗi. Phần ghi chú trong từng file mô tả các quyết định quan trọng hơn; README này cung cấp bản đồ tổng thể thay vì lặp lại toàn bộ mã.

## Luồng hoạt động

1. Chạy `main.py`, nhập link Google Sheets và bấm **Kết nối Sheet**.
2. Lần đầu, đăng nhập/ủy quyền trong trình duyệt Google. Token được lưu trong thư mục cấu hình người dùng để tái sử dụng khi còn hiệu lực.
3. Ứng dụng tự chọn tab đầu tiên; có thể đổi tab trong danh sách. Dữ liệu bắt đầu từ dòng 12.
4. Tìm theo ngày hoặc số Booking, lọc theo cảng (HICT, NDV hoặc HATECO) nếu muốn, tích chọn các dòng cần chạy rồi bấm **Chạy dòng đã chọn**. Dòng thuộc cảng chưa hỗ trợ sẽ bị từ chối trước khi mở trình duyệt.
5. Toolbar PLAY / PAUSE / STOP được mở ở góc trên bên phải màn hình; vùng **THÔNG BÁO** hiển thị trạng thái và yêu cầu xử lý popup. Chromium mở ở chế độ phóng đại thông thường (không phải fullscreen F11), với viewport khớp kích thước cửa sổ. HICT mở biểu mẫu và chuẩn bị thông tin khách hàng một lần. Với mỗi container, worker điền dữ liệu rồi chờ người dùng kiểm tra. Nhấn **PLAY** để worker tự lưu và đóng thông báo **OK**; nếu còn container trong danh sách, worker tự tạo biểu mẫu mới và tiếp tục. NDV chạy các bước hiện có theo toolbar; người dùng nhấn **PLAY** tại các bước cần CAPTCHA, đính kèm file, chọn tàu/chuyến, xác nhận lưu và kiểm tra kết quả.
6. Sau khi lưu container cuối, worker mở tab **Số quản lý hàng hóa** và tạo khai báo. Người dùng kiểm tra rồi nhấn **PLAY** để lưu; nếu có nhiều container, worker chọn **Cập nhật hàng loạt** và **Xác nhận**, sau đó đóng thông báo thành công và quay về lô đăng ký.
7. Sau khi hoàn tất, HICT giữ browser mở cho tới khi bấm **STOP**. Khi dừng/đóng toolbar, browser context và browser được đóng, giao diện chọn công việc hiện lại để chọn một lượt khác mà không cần khởi động lại project.

Các trường đã có giá trị được giữ nguyên, ngoại trừ VGM luôn được nhập lại sau khi đổi từ kg sang tấn và làm tròn một chữ số thập phân. Cảng đi/đến chỉ được giữ nguyên nếu giá trị có chữ; nếu không, worker xóa nội dung và tìm lại. Khi tìm Cảng đi, Cảng đến hoặc Tên tàu, worker chờ một giây để danh sách kết quả cập nhật trước khi chọn.

## Điều khiển toolbar

- **PLAY**: bắt đầu worker nếu chưa chạy; nếu worker đang chờ thì tiếp tục.
- **PAUSE**: xóa cờ tiếp tục. Worker kiểm tra cờ tại checkpoint, do đó thao tác Playwright đang thực hiện có thể chưa dừng ngay lập tức.
- **STOP**: đặt cờ dừng và đánh thức worker đang chờ. Worker thoát tại checkpoint tiếp theo; nếu Playwright đang chờ một thao tác, việc dừng có thể không tức thời.
- Toolbar và worker giao tiếp qua `queue.Queue`; Tkinter đọc queue định kỳ để cập nhật trạng thái từ thread giao diện.

Các helper `run_stage()` và `run_field()` bắt lỗi của một công đoạn/trường, báo yêu cầu xử lý thủ công rồi chờ PLAY. Chúng **không tự chạy lại action đã lỗi**. Nếu công đoạn hoặc trường của một dòng bị lỗi, worker dừng và không lưu dòng đó; kiểm tra trạng thái trên trang trước khi chạy lại.

## Cài đặt trên Windows

Mở PowerShell tại thư mục dự án:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m playwright install chromium
```

## Thiết lập tệp `.env`

Sao chép `.env.example` thành `.env`, rồi điền thông tin tài khoản, mật khẩu
và link các cảng/bãi:

```powershell
Copy-Item .env.example .env
notepad .env
```

Các giá trị trong `.env` được nạp tự động khi chương trình khởi động. Tệp
`.env` đã được thêm vào `.gitignore` nên không nên commit hoặc chia sẻ. Có thể
sao chép `.env.example` để dùng làm mẫu trên máy khác mà không công khai bí mật.

## Thiết lập Google Sheets

Trong Google Cloud Console, bật Google Sheets API, tạo OAuth Client ID loại **Desktop app**, tải tệp JSON và lưu thành `credentials.json` tại thư mục dự án. Có thể đặt đường dẫn khác bằng biến môi trường `GOOGLE_CLIENT_SECRETS`. Tài khoản Google dùng để ủy quyền cần có quyền xem spreadsheet.

Token OAuth được lưu ngoài dự án tại `%APPDATA%\PortAutomation\google_token.json` trên Windows. Không đưa `credentials.json` hoặc token vào Git. Link spreadsheet có thể đặt trước bằng biến môi trường `GOOGLE_SHEET_URL`; nếu không, nhập trực tiếp vào giao diện.

Mỗi tab dữ liệu được đọc cố định từ dòng 12, vùng cột `B:W`. Giữ các dữ liệu ở đúng cột:

| Cột | Dữ liệu |
| --- | --- |
| B | Ngày |
| C | Khách hàng |
| E | MST |
| G | Hãng tàu |
| K | Booking |
| L | Container |
| M | Seal / Số chì |
| N | Loại container |
| O | VGM (kg; tự đổi sang tấn khi nhập HICT) |
| P | Cảng khai ePort |
| Q | Lái xe |
| S | Cảng transship |
| T | Cảng đích |
| U | Tên tàu |
| V | Chuyến tàu |
| W | Commodity (NDV) |

Booking và Container là dữ liệu bắt buộc. Cảng khai ePort được dùng để chọn quy trình cảng. Dòng nào không có cả Booking lẫn Container sẽ bị bỏ qua. Có thể tìm theo ngày, Booking hoặc Container; dòng có ô nền vàng trong vùng dữ liệu sẽ được đánh dấu **Hoàn thành**.

Quy trình HATECO lấy dữ liệu nghiệp vụ từ các dòng Google Sheets đã chọn,
không dùng dữ liệu mẫu trong mã nguồn. Tài khoản đăng nhập HATECO được cấu hình
riêng bằng `HATECO_USERNAME` và `HATECO_PASSWORD`; nếu thiếu mật khẩu, chương
trình yêu cầu nhập khi chạy. Khi chọn tàu/chuyến, chương trình dùng tên tàu ở
cột U và tự chọn số chuyến ở cột V nếu tìm thấy trong một dòng dữ liệu duy nhất
(nhiều ô chuyến giống nhau trong cùng dòng vẫn được chọn); nếu chuyến xuất hiện
trên nhiều dòng hoặc không tìm thấy, bạn sẽ được nhắc chọn thủ công. Hãng tàu
lấy từ cột G; EMC, MSK và HPL được đối chiếu với nhãn hãng tương ứng, còn
trường hợp không tìm thấy kết quả duy nhất sẽ yêu cầu chọn thủ công.

Nếu tên `port_of_discharge` hoặc `final_port` trên Sheet không khớp option
HATECO, sau khi chọn thủ công hãy thêm cấu hình vào `PORT_OPTIONS` trong
[`automation/hateco.py`](automation/hateco.py). Dùng tên trên Sheet làm key,
`search` là từ khóa tìm trong dropdown và `label` là nhãn option đầy đủ, ví dụ:
`"sheet port name": {"search": "CODE", "label": "CODE : Actual Port"}`.
Cấu hình này dùng cho cả POD và FPOD; các cảng chưa cấu hình vẫn dùng cách tìm
hiện tại.

## Thiết lập thông tin đăng nhập HICT

Nên cung cấp mật khẩu bằng biến môi trường trong PowerShell:

```powershell
$env:HICT_PASSWORD="MAT_KHAU_CUA_BAN"
```

Tuỳ chọn thiết lập username:

```powershell
$env:HICT_USERNAME="0201816006"
```

Biến môi trường có hiệu lực trong cửa sổ PowerShell hiện tại.

## Thiết lập thông tin đăng nhập VIP Green

Mật khẩu VIP Green bắt buộc được cung cấp bằng biến môi trường:

```powershell
$env:VIPGREEN_USERNAME="EMAIL_DANG_NHAP"
$env:VIPGREEN_PASSWORD="MAT_KHAU_CUA_BAN"
```

Quy trình VIP Green đọc MST ở cột E, tàu/chuyến ở cột U/V, hãng tàu ở cột G,
Booking ở cột K, container/seal/type/VGM ở cột L/O và hàng hóa ở cột W.
Các container cùng Booking và cùng thông tin tàu/chuyến được gom trong một lô.

## Dữ liệu NDV từ Google Sheets

Khi chọn dòng có cảng NDV, ứng dụng lấy `ship_name` làm tàu tìm kiếm và
`voyage` làm số chuyến; `booking` làm Booking, `vessel` làm operation code,
`port_transship` làm cảng chuyển tải, `container`, `seal`, `iso` và `vgm` làm
thông tin container, cùng `mst` làm mã số thuế. Số chuyến được tự chọn nếu chỉ
xuất hiện trên một dòng dữ liệu; nếu hai ô trong dòng đó trùng số chuyến thì
chọn ô thứ hai, theo thao tác đã ghi nhận. Nếu chuyến xuất hiện trên nhiều dòng
hoặc không tìm thấy, chương trình yêu cầu chọn thủ công. Tên chủ hàng lấy từ
cột C và được bỏ dấu trước khi điền vào Shipper Name. Commodity lấy từ cột W.
Các dòng có chung tàu, chuyến và thông tin cấp Booking được xử lý trong cùng
một biểu mẫu như quy trình NDV hiện có; người đại diện và số điện thoại giữ
các giá trị NDV đã cấu hình.

Nếu tên cảng NDV trên Sheet không khớp tên/mã option của SmartPort, sau khi
chọn thủ công hãy thêm alias vào `PORT_OPTION_ALIASES` trong
[`automation/NDV.py`](automation/NDV.py), dùng tên trên Sheet làm key và mã
option SmartPort làm value (ví dụ `"laem chabang": "THLCH"`). Alias được dùng
cho cảng POD và FPOD; các tên không có trong dictionary tiếp tục được xử lý
bằng logic chọn option hiện tại.

**Lưu ý bảo mật:** cấu hình hiện tại trong `config/hict_config.py` vẫn có một giá trị mật khẩu mặc định được ghi trực tiếp trong source. Nếu không đặt `HICT_PASSWORD`, chương trình sẽ dùng giá trị fallback đó; vì vậy kiểm tra mật khẩu rỗng trong `automation/hict.py` không bắt buộc biến môi trường trong trạng thái hiện tại. Không nên chia sẻ hoặc phát hành cấu hình này như hiện tại; cần xóa fallback và yêu cầu biến môi trường trước khi dùng thực tế.

## Chạy ứng dụng

```powershell
.\.venv\Scripts\python.exe main.py
```

Kết nối Sheet, chọn tháng và các dòng cần chạy; sau đó dùng PLAY / PAUSE / STOP trên Toolbar.

## Thêm quy trình cảng mới

Tạo `automation/ten_cang.py`, `config/ten_cang_config.py`, viết hàm:

```python
def run(toolbar):
    """Điểm vào của quy trình cảng; cập nhật trạng thái qua toolbar."""
    ...
```

Sau đó thêm ánh xạ cảng trong `_port_group()` và worker trong `_run_selected_jobs()` tại `main.py`. Dùng các helper trong `common/helpers.py` nếu cần checkpoint, thao tác điền/chọn trường hoặc chờ người dùng.

## Giới hạn và lưu ý vận hành

- Cảng 2 và Cảng 3 chưa có quy trình tự động hóa và không được hỗ trợ; chọn dòng thuộc các cảng này sẽ báo lỗi xác thực.
- Quy trình HICT phụ thuộc selector và nhãn nút của website; cần kiểm tra thủ công từng bước trước khi sử dụng thật.
- Không có chức năng vượt hoặc tự động nhập OTP. Nếu website yêu cầu OTP, người dùng phải xác thực trên trình duyệt.
- Các helper chọn danh sách hiện bấm kết quả đầu tiên đang hiển thị; cần xác nhận đó là giá trị đúng.
- Popup/dialog được phát hiện để báo trạng thái, nhưng chương trình không tự xử lý hoặc đóng chúng.
- Nếu thao tác **Lưu** timeout, kiểm tra kết quả trên website trước khi chạy lại để tránh đăng ký trùng.
- Booking, Container và các trường ISO/Seal/Vessel được đọc từ Sheet đã chọn. Các giá trị HICT còn lại như phương án hạ, đại lý, cảng đi/đến và trọng lượng vẫn dùng mặc định trong `config/hict_config.py`.
- Quy trình hiện có cho HICT, NDV, HATECO và VIP Green; các cảng khác chưa được hỗ trợ.
