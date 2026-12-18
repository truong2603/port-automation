import os
import unicodedata
from pathlib import Path
import common.environment

from playwright.sync_api import (
    Playwright,
    Error as PlaywrightError,
    TimeoutError as PlaywrightTimeoutError,
    sync_playwright,
)

from common.constants import SELECT_SEARCH_DELAY, TIMEOUT
from common.helpers import (
    StopRequested,
    install_popup_watchers,
    post_status,
    run_stage,
    wait_for_user,
)


URL = os.getenv("VIPGREEN_URL", "https://eport.vipgreenport.com.vn/")
ERROR_SCREENSHOT = Path(__file__).with_name("vipgreen_error.png")
OPTION_SELECT_TIMEOUT = 3000

DATA = {
    "phone": os.getenv("VIPGREEN_PHONE", ""),
    "cargo_type": "GP",
}

CARRIER_OPTIONS = {
    # Add manually selected carriers as: "sheet name": {"value": "..."}
    'dyl': {'value': 'DYS'},
}

TERMINAL_OPTIONS = {
    # Add manually selected ports as: "sheet name": {"value": "..."}
    'incheon': {'value': 'INCHON'}
}


def get_login_credentials() -> tuple[str, str]:
    username = os.getenv("VIPGREEN_USERNAME", "").strip()
    password = os.getenv("VIPGREEN_PASSWORD", "").strip()
    if not username or not password:
        raise ValueError(
            "Chưa cấu hình đăng nhập tự động. Hãy đặt biến môi trường "
            "VIPGREEN_USERNAME và VIPGREEN_PASSWORD rồi chạy lại."
        )
    return username, password


def save_error_screenshot(page) -> None:
    try:
        page.screenshot(path=str(ERROR_SCREENSHOT), full_page=True)
        print(f"Đã lưu ảnh lỗi: {ERROR_SCREENSHOT}")
    except Exception as error:
        print(f"Không thể lưu ảnh lỗi: {error}")


def login(page, toolbar) -> None:
    print("\n[1] MỞ VIP GREEN VÀ ĐĂNG NHẬP")
    page.goto(URL, wait_until="domcontentloaded")
    page.get_by_role("img", name="Hạ hàng").click()

    username, password = get_login_credentials()
    page.get_by_role("textbox", name="Nhập địa chỉ email").fill(username)
    page.get_by_role("textbox", name="Nhập mật khẩu").fill(password)
    page.get_by_role("button", name="Xác nhận").click()


def start_dropoff_order(page, data: dict, toolbar) -> None:
    print("\n[2] NHẬP THÔNG TIN CHỦ HÀNG")
    page.locator("input[name=\"CusID\"]").fill(data["customer_id"])
    page.get_by_role("heading", name="TẠO LÔ MỚI / ADD TRANSACTION").click()
    page.locator(".col-md-8").first.click()
    page.locator("input[name=\"Phone\"]").fill(data["phone"])

    page.get_by_role("button", name="Choose File").first.click()
    wait_for_user(
        toolbar,
        "Hãy chọn file booking/chứng từ trong hộp thoại đang mở. "
        "Sau khi chọn xong, nhấn PLAY để tiếp tục."
    )


def select_option_or_manual(
    page,
    selector,
    value: str,
    options: dict,
    options_name: str,
    field_name: str,
    toolbar,
) -> None:
    requested_value = str(value or "").strip()
    configured = options.get(requested_value.casefold())
    option_value = configured["value"] if configured else requested_value
    field = selector if not isinstance(selector, str) else page.locator(selector)

    print(f"Đang chọn {field_name}: {requested_value or '(trống)'}")
    try:
        field.select_option(option_value, timeout=OPTION_SELECT_TIMEOUT)
        print(f"Đã tự chọn {field_name}.")
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                f"Không thể tiếp tục: trình duyệt đã đóng khi chọn {field_name}."
            ) from error
        print(
            f"Không tự chọn được {field_name}. "
            "Hãy chọn trên trình duyệt và nhấn PLAY; chương trình sẽ tiếp tục."
        )
        wait_for_user(
            toolbar,
            f"Không thể tự chọn {field_name} {requested_value!r}. "
            "Hãy chọn thủ công trên VIP Green, sau đó nhấn PLAY một lần "
            "để tự động nhập các trường tiếp theo.",
        )
        selected_option = field.locator("option:checked")
        selected_value = selected_option.get_attribute("value")
        print(
            f"Thêm vào {options_name}: "
            f"{requested_value.casefold()!r}: "
            f"{{'value': {selected_value!r}}},"
        )
        print(f"Đã chọn thủ công {field_name}; tiếp tục tự động.")


def select_vessel(page, data: dict, toolbar) -> None:
    print("\n[3] TẠO LÔ VÀ CHỌN TÀU / CHUYẾN")
    page.get_by_role("button", name="Tạo lô mới").click()
    ship_text = page.locator("#ShipText")
    ship_text.click()
    ship_text.fill("")

    page.wait_for_timeout(SELECT_SEARCH_DELAY)
    rows = page.get_by_role("row")
    rows.first.wait_for(state="visible", timeout=TIMEOUT)
    matching_rows = []
    for index in range(rows.count()):
        row = rows.nth(index)
        if not row.is_visible():
            continue
        label = row.inner_text().strip()
        if not label:
            continue
        normalized_label = " ".join(label.casefold().split())
        if (
            data["vessel"].casefold() in normalized_label
            and data["voyage"].casefold() in normalized_label
        ):
            matching_rows.append(row)

    if len(matching_rows) == 1:
        matching_rows[0].get_by_role(
            "cell",
            name=data["vessel"],
            exact=True,
        ).click()
    else:
        reason = (
            f'không tìm thấy dòng khớp tàu "{data["vessel"]}" '
            f'và chuyến "{data["voyage"]}"'
            if not matching_rows
            else f'có nhiều dòng khớp tàu "{data["vessel"]}" '
                 f'và chuyến "{data["voyage"]}"'
        )
        wait_for_user(
            toolbar,
            f'{reason}. Hãy tự chọn đúng tàu/chuyến trên VIP Green, '
            "rồi nhấn PLAY để tiếp tục.",
        )


def fill_container(page, data: dict, toolbar) -> None:
    print("\n[4] NHẬP THÔNG TIN CONTAINER")
    containers = data["containers"]
    if not containers:
        raise ValueError("DATA['containers'] cần có ít nhất một container.")

    select_option_or_manual(
        page,
        "#OprID",
        data["operation_code"],
        CARRIER_OPTIONS,
        "CARRIER_OPTIONS",
        "hãng tàu",
        toolbar,
    )
    print("Đang chọn loại hàng.")
    page.locator("#CARGO_TYPE").select_option(data["cargo_type"])
    select_option_or_manual(
        page,
        page.locator("#listTERMINALS").get_by_role("combobox"),
        data["terminal"],
        TERMINAL_OPTIONS,
        "TERMINAL_OPTIONS",
        "cảng tiếp",
        toolbar,
    )
    print("Đang nhập Booking và mặt hàng.")
    page.locator("#BookingNo").fill(data["booking"])
    page.locator("input[name=\"CmdID\"]").fill(data["commodity"])

    for index, container in enumerate(containers, start=1):
        for field in ("container", "seal", "weight"):
            if not str(container.get(field, "")).strip():
                raise ValueError(
                    f"Thiếu trường '{field}' cho container thứ {index}."
                )

        page.get_by_role("combobox").nth(2).select_option(container["container_type"])
        page.get_by_role(
            "textbox",
            name="Gồm 11 ký tự. 4 ký tự chữ cái",
        ).fill(container["container"])
        page.locator("input[name=\"SealNo\"]").fill(container["seal"])
        page.locator("#CMDWeight").fill(container["weight"])

        wait_for_user(
            toolbar,
            f"Kiểm tra container {index}/{len(containers)} "
            f"{container['container']}, seal {container['seal']}, "
            f"trọng lượng {container['weight']}. Nhấn PLAY để lưu."
        )
        page.get_by_role("button", name="Lưu thông tin cont").click()
        page.get_by_role("link", name="OK").click()


def proceed_to_payment(page, toolbar) -> None:
    print("\n[5] KIỂM TRA VÀ THANH TOÁN")
    payment = page.get_by_role("cell", name=" Thanh toán")
    payment.wait_for(state="visible", timeout=TIMEOUT)

    wait_for_user(
        toolbar,
        "XÁC NHẬN CHUYỂN SANG THANH TOÁN? "
        "Hãy chắc chắn lô và container đã được lưu đúng. "
        "Nhấn PLAY để tiếp tục sang Thanh toán."
    )

    payment.click()
    print("Đã bấm Thanh toán một lần.")


def build_job_data(job: dict) -> dict:
    """Map one Google Sheets job to the existing VIP Green form data."""
    type_cont = str(job.get("type_cont", "") or job.get("iso", "") or "").strip().upper()
    container_type = {
        "20": "20GP",
        "20GP": "20GP",
        "40": "40GP",
        "40GP": "40GP",
        "40HC": "40HC",
        "45": "45HC",
        "45HC": "45HC",
    }.get(type_cont, type_cont or "20GP")

    customer_id = str(job.get("mst", "") or "").strip()
    terminal = str(
        job.get("port_to", "") or job.get("port_transship", "") or ""
    ).strip()

    return {
        "customer_id": customer_id,
        "phone": DATA["phone"],
        "vessel": str(job.get("ship_name", "") or "").strip(),
        "voyage": str(job.get("voyage", "") or "").strip(),
        "operation_code": str(job.get("vessel", "") or "").strip(),
        "cargo_type": DATA["cargo_type"],
        "terminal": terminal,
        "booking": str(job.get("booking", "") or "").strip(),
        "commodity": str(job.get("commodity", "") or "").strip(),
        "containers": [{
            "container": str(job.get("container", "") or "").strip(),
            "seal": str(job.get("seal", "") or "").strip(),
            "weight": str(job.get("vgm", "") or "").strip(),
            "container_type": container_type,
        }],
    }


def build_booking_data(jobs: list) -> list:
    """Keep containers with the same booking-level fields in one VIP Green form."""
    groups = {}
    ordered_groups = []
    for job in jobs:
        data = build_job_data(job)
        key = (
            data["customer_id"],
            data["vessel"],
            data["voyage"],
            data["operation_code"],
            data["terminal"],
            data["booking"],
            data["commodity"],
        )
        if key not in groups:
            groups[key] = data
            ordered_groups.append(data)
        else:
            groups[key]["containers"].extend(data["containers"])
    return ordered_groups


def run(toolbar, jobs: list) -> None:
    try:
        with sync_playwright() as playwright:
            booking_groups = build_booking_data(jobs)
            for index, data in enumerate(booking_groups, start=1):
                if toolbar.stop_event.is_set():
                    raise StopRequested()

                post_status(
                    toolbar,
                    f"Đang xử lý VIP Green {index}/{len(booking_groups)}: "
                    f"{len(data['containers'])} container "
                    f"(Booking {data['booking']})",
                )
                browser = playwright.chromium.launch(
                    headless=False,
                    slow_mo=300,
                    args=["--start-maximized"],
                )
                try:
                    context = browser.new_context(no_viewport=True)
                    try:
                        page = context.new_page()
                        page.set_default_timeout(TIMEOUT)
                        install_popup_watchers(context, page, toolbar)

                        if not run_stage(
                            page, toolbar, "Đăng nhập VIP Green",
                            lambda: login(page, toolbar),
                        ):
                            raise RuntimeError("Không thể đăng nhập VIP Green.")
                        if not run_stage(
                            page, toolbar, "Nhập chủ hàng và đính kèm chứng từ",
                            lambda: start_dropoff_order(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể nhập thông tin chủ hàng VIP Green.")
                        if not run_stage(
                            page, toolbar, "Tạo lô và chọn tàu/chuyến",
                            lambda: select_vessel(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể chọn tàu/chuyến VIP Green.")
                        if not run_stage(
                            page, toolbar, "Nhập container",
                            lambda: fill_container(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể nhập container VIP Green.")
                        if not run_stage(
                            page, toolbar, "Chuyển sang thanh toán",
                            lambda: proceed_to_payment(page, toolbar),
                        ):
                            raise RuntimeError("Không thể chuyển sang thanh toán VIP Green.")

                        post_status(
                            toolbar,
                            "Đã hoàn thành các bước VIP Green đã ghi nhận.",
                        )
                        wait_for_user(
                            toolbar,
                            "Bạn hãy kiểm tra kết quả cuối cùng trên VIP Green. "
                            "Nhấn PLAY để tiếp tục.",
                        )
                    finally:
                        context.close()
                finally:
                    browser.close()
        post_status(toolbar, f"Đã xử lý xong {len(booking_groups)} lô VIP Green.")
    except PlaywrightTimeoutError:
        post_status(toolbar, "LỖI: WEBSITE VIP GREEN KHÔNG PHẢN HỒI ĐÚNG THỜI GIAN.")
    except StopRequested:
        post_status(toolbar, "Đã nhận lệnh STOP.")
    except Exception as error:
        post_status(toolbar, f"Đã xảy ra lỗi VIP GREEN: {error}")
