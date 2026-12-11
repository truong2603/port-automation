"""Đăng nhập Google Sheets và đọc dữ liệu công việc theo cột cố định."""

import os
import re
from pathlib import Path
from urllib.parse import parse_qs, urlparse


SCOPES = ["https://www.googleapis.com/auth/spreadsheets.readonly"]
PROJECT_ROOT = Path(__file__).resolve().parent.parent

# Đọc từ cột B đến W, nên các vị trí dưới đây tính từ B (B=0, C=1, ... W=21).
# Dòng bắt đầu là 12.
SHEET_FIELDS = {
    "date": 0,
    "customer": 1,
    "mst": 3,
    "vessel": 5,
    "booking": 9,
    "container": 10,
    "seal": 11,
    "type_cont": 12,
    "vgm": 13,
    "eport": 14,
    "driver": 15,
    "port_transship": 17,
    "port_to": 18,
    "ship_name": 19,
    "voyage": 20,
    "commodity": 21,
}


def extract_spreadsheet_id(url_or_id):
    """Lấy ID từ link Google Sheets hoặc dùng nguyên giá trị nếu đã là ID."""
    value = str(url_or_id or "").strip()
    if not value:
        raise ValueError("Vui lòng nhập đường dẫn Google Sheets.")

    parsed = urlparse(value)
    if parsed.scheme and parsed.netloc:
        match = re.search(r"/spreadsheets/d/([a-zA-Z0-9_-]+)", parsed.path)
        if match:
            return match.group(1)
        query_id = parse_qs(parsed.query).get("id", [])
        if query_id:
            return query_id[0]
        raise ValueError("Đường dẫn không phải Google Sheets hợp lệ.")
    return value


def _is_yellow_background(color):
    if not color:
        return False
    red = color.get("red", 0)
    green = color.get("green", 0)
    blue = color.get("blue", 0)
    return (
        red >= 0.85
        and green >= 0.7
        and blue <= 0.82
        and red >= green >= blue
        and red - green <= 0.3
    )


def parse_sheet_values(values, completed_rows=None):
    """Chuyển các hàng trong vùng B12:W thành danh sách công việc."""
    if not values:
        return []

    completed_rows = completed_rows or []
    jobs = []
    for row_number, row in enumerate(values, start=12):
        def cell(field):
            index = SHEET_FIELDS[field]
            if index >= len(row):
                return ""
            value = row[index]
            return str(value if value is not None else "").strip()

        booking_lines = [line.strip() for line in cell("booking").splitlines() if line.strip()]
        booking = booking_lines[0] if booking_lines else ""
        eport = cell("eport")

        job = {
            "row_number": row_number,
            "date": cell("date"),
            "customer": cell("customer"),
            "mst": cell("mst"),
            "vessel": cell("vessel"),
            "booking": booking,
            "container": cell("container"),
            "seal": cell("seal"),
            "type_cont": cell("type_cont"),
            # HICT automation gọi trường này là iso; cả hai khóa cùng lấy từ cột N.
            "iso": cell("type_cont"),
            "vgm": cell("vgm"),
            # main.py dùng port để lọc và chọn quy trình cảng.
            "eport": eport,
            "port": eport,
            "driver": cell("driver"),
            "port_transship": cell("port_transship"),
            "port_to": cell("port_to"),
            "ship_name": cell("ship_name"),
            "voyage": cell("voyage"),
            "commodity": cell("commodity"),
            "status": "Hoàn thành" if (
                row_number - 12 < len(completed_rows)
                and completed_rows[row_number - 12]
            ) else "",
            "notes": "\n".join(booking_lines[1:]),
        }
        if job["booking"] or job["container"]:
            jobs.append(job)
    return jobs


def _google_modules():
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Thiếu thư viện Google Sheets. Hãy cài các gói trong requirements.txt."
        ) from exc
    return Request, Credentials, InstalledAppFlow, build


def get_credentials_path():
    return Path(os.getenv(
        "GOOGLE_CLIENT_SECRETS",
        str(PROJECT_ROOT / "credentials.json"),
    ))


def get_token_path():
    app_data = os.getenv("APPDATA")
    base = Path(app_data) if app_data else Path.home() / ".config"
    return base / "PortAutomation" / "google_token.json"


def _authorized_service():
    """Tạo Google Sheets API service, dùng token lưu sẵn hoặc mở OAuth lần đầu."""
    Request, Credentials, InstalledAppFlow, build = _google_modules()
    from google.auth.exceptions import RefreshError
    token_path = get_token_path()
    credentials = None
    refresh_error = None

    if token_path.is_file():
        credentials = Credentials.from_authorized_user_file(str(token_path), SCOPES)
    if credentials and credentials.expired and credentials.refresh_token:
        try:
            credentials.refresh(Request())
        except RefreshError as exc:
            # Refresh errors such as "invalid_grant" mean the stored refresh token
            # is revoked or expired. Remove it so OAuth can create a new token.
            token_path.unlink(missing_ok=True)
            credentials = None
            refresh_error = exc
    if not credentials or not credentials.valid:
        secrets_path = get_credentials_path()
        if not secrets_path.is_file():
            raise FileNotFoundError(
                "Không tìm thấy credentials.json. Tải OAuth client dạng Desktop app "
                "từ Google Cloud Console và đặt tại "
                f"{secrets_path}, hoặc đặt biến GOOGLE_CLIENT_SECRETS."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(secrets_path), SCOPES)
        try:
            credentials = flow.run_local_server(port=0)
        except RefreshError as exc:
            if refresh_error is not None:
                raise RuntimeError(
                    "Token Google đã hết hạn hoặc bị thu hồi. Không thể đăng nhập lại "
                    f"Google Sheets: {exc}"
                ) from exc
            raise

    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(credentials.to_json(), encoding="utf-8")
    return build("sheets", "v4", credentials=credentials, cache_discovery=False)


def list_month_sheets(url_or_id):
    """Trả tên các tab theo thứ tự index trong spreadsheet (tab đầu tiên trước)."""
    spreadsheet_id = extract_spreadsheet_id(url_or_id)
    service = _authorized_service()
    result = service.spreadsheets().get(
        spreadsheetId=spreadsheet_id,
        fields="sheets.properties.title",
    ).execute()
    titles = [
        sheet["properties"]["title"]
        for sheet in result.get("sheets", [])
    ]
    return spreadsheet_id, titles


def read_month_jobs(spreadsheet_id, sheet_title):
    """Đọc các cột B:W, bắt đầu từ dòng 12, rồi chuyển thành công việc."""
    service = _authorized_service()
    escaped_title = sheet_title.replace("'", "''")
    result = service.spreadsheets().values().get(
        spreadsheetId=spreadsheet_id,
        range=f"'{escaped_title}'!B12:W",
        valueRenderOption="FORMATTED_VALUE",
    ).execute()
    values = result.get("values", [])
    if not values:
        return []

    last_row = 11 + len(values)
    formatting_result = service.spreadsheets().get(
        spreadsheetId=spreadsheet_id,
        ranges=[f"'{escaped_title}'!B12:V{last_row}"],
        includeGridData=True,
        fields=(
            "sheets(data(rowData(values("
            "effectiveValue(numberValue,stringValue),"
            "effectiveFormat(backgroundColor,backgroundColorStyle),"
            "userEnteredFormat(backgroundColor,backgroundColorStyle)"
            "))))"
        ),
    ).execute()
    row_data = []
    for sheet in formatting_result.get("sheets", []):
        for grid in sheet.get("data", []):
            row_data.extend(grid.get("rowData", []))

    completed_rows = []
    for row_index in range(len(values)):
        cells = row_data[row_index].get("values", []) if row_index < len(row_data) else []
        vgm_index = SHEET_FIELDS["vgm"]
        if vgm_index < len(cells):
            raw_vgm = cells[vgm_index].get("effectiveValue", {}).get("numberValue")
            if raw_vgm is not None:
                while len(values[row_index]) <= vgm_index:
                    values[row_index].append("")
                values[row_index][vgm_index] = str(raw_vgm)

        is_completed = False
        for cell in cells:
            for format_name in ("effectiveFormat", "userEnteredFormat"):
                cell_format = cell.get(format_name, {})
                color = cell_format.get("backgroundColor")
                if _is_yellow_background(color):
                    is_completed = True
                    break
                color_style = cell_format.get("backgroundColorStyle", {})
                if _is_yellow_background(color_style.get("rgbColor")):
                    is_completed = True
                    break
            if is_completed:
                break
        completed_rows.append(is_completed)
    return parse_sheet_values(values, completed_rows)
