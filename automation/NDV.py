import os
import unicodedata
from pathlib import Path
import common.environment

from playwright.sync_api import (
    Error as PlaywrightError,
    sync_playwright,
    TimeoutError as PlaywrightTimeoutError,
)

from common.helpers import (
    StopRequested,
    install_popup_watchers,
    post_status,
    run_stage,
    wait_for_user,
)
from common.constants import SELECT_SEARCH_DELAY, TIMEOUT


# =====================================================
# 1. CẤU HÌNH NAM ĐÌNH VŨ - GEMadept SMARTPORT
# =====================================================

URL = os.getenv("SMARTPORT_URL", "https://smartport.gemadept.com.vn/login")
STORAGE_STATE = Path("smartport_storage_state.json")

DATA = {
    # Tài khoản và mật khẩu được lấy tự động khi chạy chương trình.
    # CAPTCHA được người dùng nhập trực tiếp trên trình duyệt.
    "username": os.getenv("SMARTPORT_USERNAME", ""),
    "password": os.getenv("SMARTPORT_PASSWORD", ""),

    "shipper_represent": os.getenv("SMARTPORT_SHIPPER_REPRESENT", ""),
    "shipper_tel": os.getenv("SMARTPORT_SHIPPER_TEL", ""),
}

PORT_OPTION_ALIASES = {
    "laem chabang": "THLCH",
}


# =====================================================
# 3. MỞ WEBSITE
# =====================================================

def open_website(page) -> None:
    print("\n[1] MỞ SMARTPORT NAM ĐÌNH VŨ")

    page.goto(
        URL,
        wait_until="domcontentloaded",
    )
    print("Đã mở SmartPort.")


# =====================================================
# 4. ĐĂNG NHẬP
# =====================================================

def login(page, data: dict, toolbar) -> None:
    print("\n[2] ĐĂNG NHẬP SMARTPORT")

    if page.locator("#username").is_visible():
        username = os.getenv("SMARTPORT_USERNAME", "").strip() or data["username"]
        password = os.getenv("SMARTPORT_PASSWORD", "") or data["password"]

        if not username or not password:
            raise RuntimeError(
                "Thiếu tài khoản hoặc mật khẩu. Hãy cấu hình "
                "SMARTPORT_USERNAME và SMARTPORT_PASSWORD."
            )

        page.locator("#username").fill(username)
        page.locator("#password").fill(password)
        page.locator("#loginCaptcha").click()

        port_dialog = page.get_by_role(
            "dialog",
            name="Quý khách vui lòng chọn cảng",
        )

        while True:
            # CAPTCHA thay đổi theo từng lần đăng nhập; người dùng nhập trực tiếp.
            wait_for_user(
                toolbar,
                "Vui lòng nhập CAPTCHA trên trình duyệt. "
                "Sau đó nhấn PLAY để tự động nhấn Đăng nhập."
            )

            page.get_by_role(
                "button",
                name="login Đăng nhập",
            ).click()

            try:
                port_dialog.wait_for(state="visible", timeout=3500)
                break
            except PlaywrightTimeoutError:
                if not page.locator("#username").is_visible():
                    break

                print(
                    "Đăng nhập chưa thành công. Có thể CAPTCHA bị sai; "
                    "hãy nhập lại CAPTCHA mới trên trình duyệt."
                )

        page.context.storage_state(path=str(STORAGE_STATE))
        print("Đăng nhập thành công. Đã lưu session đăng nhập.")
    else:
        print("Đã sử dụng session đăng nhập đã lưu.")


# =====================================================
# 5. MỞ CHỨC NĂNG LỆNH HẠ CONT HÀNG
# =====================================================

def open_dropoff_order(page) -> None:
    print("\n[3] MỞ CHỨC NĂNG LỆNH HẠ CONT HÀNG")

    port_dialog = page.get_by_role(
        "dialog",
        name="Quý khách vui lòng chọn cảng",
    )

    if port_dialog.is_visible():
        port_dialog.get_by_text(
            "CẢNG NAM ĐÌNH VŨ",
            exact=True,
        ).click()
        print("Đã tự động chọn Cảng Nam Đình Vũ.")

    page.get_by_role(
        "link",
        name="Lệnh Hạ Cont Hàng",
    ).click()

    page.wait_for_load_state("domcontentloaded")

    print("Đã mở chức năng Lệnh Hạ Cont Hàng.")


def select_option_by_value_or_label(page, selector: str, requested: str) -> None:
    requested = str(requested or "").strip()
    if not requested:
        raise ValueError(f"Không có giá trị để chọn trong trường {selector}.")

    select = page.locator(selector)
    select.wait_for(state="visible", timeout=TIMEOUT)
    try:
        page.wait_for_function(
            """({selector, requested}) => {
                const select = document.querySelector(selector);
                if (!select) return false;
                const target = requested.toLocaleLowerCase();
                return Array.from(select.options).some(option => {
                    const label = option.label.trim().toLocaleLowerCase();
                    const labelName = label.includes(':')
                        ? label.slice(label.indexOf(':') + 1).trim()
                        : label;
                    return option.value.trim().toLocaleLowerCase() === target ||
                        label === target || labelName === target;
                });
            }""",
            arg={"selector": selector, "requested": requested},
            timeout=TIMEOUT,
        )
    except PlaywrightTimeoutError as error:
        available = select.locator("option").evaluate_all(
            "(options) => options.map(option => ({"
            "value: option.value.trim(), label: option.label.trim()"
            "}))"
        )
        choices = ", ".join(
            f"{option['value']} ({option['label']})"
            for option in available[:20]
        )
        raise ValueError(
            f"Không tìm thấy option cho {requested!r} trong {selector}. "
            f"Option đang có: {choices or 'không có'}"
        ) from error

    options = select.locator("option").evaluate_all(
        "(options) => options.map(option => ({"
        "value: option.value.trim(), label: option.label.trim()"
        "}))"
    )
    target = requested.casefold()
    value_matches = [
        option for option in options
        if option["value"].casefold() == target
    ]
    label_matches = [
        option for option in options
        if (
            option["label"].casefold() == target
            or option["label"].partition(":")[2].strip().casefold() == target
        )
    ]

    matches = value_matches or label_matches
    if len(matches) != 1:
        raise ValueError(
            f"Không xác định được một option duy nhất cho {requested!r} "
            f"trong trường {selector}."
        )

    select.select_option(value=matches[0]["value"])


def resolve_port_option(requested: str) -> str:
    """Map a spreadsheet port name to a known SmartPort option value."""
    port_name = str(requested or "").strip()
    return PORT_OPTION_ALIASES.get(port_name.casefold(), port_name)


# =====================================================
# 6. ĐÍNH KÈM FILE BOOKING
# =====================================================

def attach_booking_file(page, data: dict, toolbar) -> None:
    print("\n[4] ĐÍNH KÈM FILE BOOKING")

    page.get_by_role(
        "img",
        name="link",
    ).click()

    page.locator("button").filter(
        has_text="Đính kèm ảnh"
    ).click()

    wait_for_user(
        toolbar,
        "Hãy tự chọn file Booking trên cửa sổ đính kèm rồi nhấn PLAY."
    )
    page.get_by_role("button", name="OK").click()


# =====================================================
# 7. CHỌN TÀU / CHUYẾN
# =====================================================

def select_vessel(page, data: dict, toolbar) -> None:
    print("\n[5] CHỌN TÀU / CHUYẾN")

    page.get_by_role(
        "button",
        name="partition Chọn Tàu/Chuyến",
    ).click()

    dialog = page.get_by_role(
        "dialog",
        name="Chọn tàu - Chuyến",
    )

    search_box = dialog.get_by_role("textbox")
    search_box.fill(data["vessel_search"])

    selected, reason = select_voyage(page, data.get("voyage", ""))
    if selected:
        print(f'Đã tự chọn chuyến "{data["voyage"]}".')
        return

    voyage = str(data.get("voyage", "") or "").strip()
    target = f'số chuyến "{voyage}"' if voyage else "số chuyến cần chọn"
    wait_for_user(
        toolbar,
        f'Đã tìm "{data["vessel_search"]}" nhưng {reason}. '
        f"Hãy tự chọn đúng tàu/chuyến ({target}) trên hộp thoại, "
        "sau đó nhấn PLAY."
    )


def select_voyage(page, voyage: str) -> tuple[bool, str]:
    """Click an exact voyage match when it appears in only one visible row."""
    voyage = str(voyage or "").strip()
    if not voyage:
        return False, "chưa có số chuyến từ Google Sheets"

    page.wait_for_timeout(SELECT_SEARCH_DELAY)
    dialog = page.get_by_role("dialog", name="Chọn tàu - Chuyến")
    rows = dialog.get_by_role("row")
    try:
        matching_rows = []
        for index in range(rows.count()):
            row = rows.nth(index)
            if not row.is_visible():
                continue
            cells = row.get_by_role("cell", name=voyage, exact=True)
            visible_cells = []
            for cell_index in range(cells.count()):
                cell = cells.nth(cell_index)
                if cell.is_visible():
                    visible_cells.append(cell)
            if visible_cells:
                matching_rows.append(visible_cells)
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                "Không thể tiếp tục: trình duyệt đã đóng khi tìm số chuyến."
            ) from error
        return False, f"không thể kiểm tra kết quả số chuyến ({error})"

    if not matching_rows:
        return False, f"không tìm thấy số chuyến chính xác {voyage}"
    if len(matching_rows) > 1:
        return False, f"có nhiều dòng dữ liệu cho số chuyến {voyage}"

    try:
        target_cell = matching_rows[0][min(1, len(matching_rows[0]) - 1)]
        target_cell.click(timeout=TIMEOUT)
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                "Không thể tiếp tục: trình duyệt đã đóng khi chọn số chuyến."
            ) from error
        return False, f"không thể tự chọn số chuyến {voyage} ({error})"
    return True, ""


# =====================================================
# 8. NHẬP THÔNG TIN SHIPPER
# =====================================================

def fill_shipper(page, data: dict) -> None:
    print("\n[6] NHẬP THÔNG TIN SHIPPER")

    page.locator("#ShipperName").fill(data["shipper_name"])
    page.locator("#ShipperRepresent").fill(data["shipper_represent"])
    page.locator("#ShipperTel").fill(data["shipper_tel"])

    print("Đã điền thông tin Shipper.")


# =====================================================
# 9. THÊM VÀ NHẬP THÔNG TIN CONTAINER
# =====================================================

def fill_container(page, data: dict) -> None:
    print("\n[7] THÊM CONTAINER VÀ NHẬP THÔNG TIN")

    containers = data.get("containers")
    if not isinstance(containers, list) or not containers:
        raise ValueError("DATA['containers'] phải là danh sách có ít nhất một container.")

    page.get_by_role(
        "button",
        name="plus-circle Thêm Container",
    ).click()

    page.locator("#input_BookingNo").fill(data["booking"])

    page.locator(
        "#input_OperationCode"
    ).select_option(data["operation_code"])

    select_option_by_value_or_label(
        page, "#input_POD", resolve_port_option(data["port_transship"])
    )
    select_option_by_value_or_label(
        page, "#input_FPOD", resolve_port_option(data["port_transship"])
    )

    print(f"Đã nhập thông tin chung cho {len(containers)} container.")


# =====================================================
# 10. LƯU THÔNG TIN CONTAINER
# =====================================================

def save_container(page, data: dict, toolbar) -> None:

    print("\n[8] LƯU THÔNG TIN CONTAINER")

    containers = data["containers"]
    for index, container in enumerate(containers, start=1):
        page.locator("#input_ContainerNo").fill(container["container"])
        page.locator("#input_Sealno").fill(container["seal"])
        page.locator("#input_IsoSizetype").select_option(container["iso_sizetype"])
        page.locator("#input_Commodity").fill(container["commodity"])
        page.locator("#input_MCWeight").fill(container["mc_weight"])

        wait_for_user(
            toolbar,
            f"Kiểm tra và xác nhận lưu {len(containers)} container. "
            "Nhấn PLAY để tiếp tục lưu.",
        )

        page.get_by_role("button", name="save Lưu").click()

    page.get_by_role(
        "button",
        name="close-circle Đóng",
    ).click()

    print(f"Đã lưu {len(containers)} container và đóng hộp thoại.")


# =====================================================
# 11. CHUYỂN BƯỚC VÀ TÌM MÃ SỐ THUẾ
# =====================================================

def search_customer_tax_code(page, data: dict, toolbar) -> None:
    print("\n[9] CHUYỂN BƯỚC VÀ TÌM MÃ SỐ THUẾ")

    page.get_by_role(
        "button",
        name="Tiếp theo",
    ).click()

    tax_input = page.get_by_role(
        "textbox",
        name="Tìm theo mã số thuế",
    )

    tax_input.fill(data["tax_code"])

    page.get_by_role(
        "button",
        name="search",
    ).click()

    print(f"Đã tìm kiếm mã số thuế: {data['tax_code']}")

    # Codegen hiện tại kết thúc tại bước tìm kiếm.
    # Chưa tự động chọn khách hàng hoặc thực hiện bước tiếp theo.
    wait_for_user(
        toolbar,
        "Kiểm tra kết quả tìm kiếm khách hàng trên SmartPort. "
        "Chưa tự động chọn khách hàng. Nhấn PLAY để tiếp tục."
    )


# =====================================================
# 12. CHƯƠNG TRÌNH CHÍNH
# =====================================================

def build_job_data(job: dict) -> dict:
    """Map one Google Sheets job to the existing NDV form data."""
    iso_type = str(job.get("iso", "") or "").strip().upper()
    iso_sizetype = {
        "20": "22G0|GP",
        "40": "42G0|GP",
        "40HC": "45G0|GP",
    }.get(iso_type, job.get("iso", ""))
    shipper_name = str(job.get("customer", "") or "").strip()
    shipper_name = shipper_name.replace("đ", "d").replace("Đ", "D")
    shipper_name = "".join(
        character
        for character in unicodedata.normalize("NFD", shipper_name)
        if unicodedata.category(character) != "Mn"
    )
    data = DATA.copy()
    data.update({
        "shipper_name": shipper_name,
        "vessel_search": job.get("ship_name", ""),
        "voyage": job.get("voyage", ""),
        "booking": job.get("booking", ""),
        "operation_code": job.get("vessel", ""),
        "port_transship": job.get("port_transship", ""),
        "containers": [{
            "container": job.get("container", ""),
            "seal": job.get("seal", ""),
            "iso_sizetype": iso_sizetype,
            "commodity": job.get("commodity", ""),
            "mc_weight": job.get("vgm", ""),
        }],
        "tax_code": job.get("mst", ""),
    })
    return data


def build_booking_data(jobs: list) -> list:
    """Keep containers with the same booking-level fields in one NDV form."""
    groups = {}
    ordered_groups = []
    for job in jobs:
        data = build_job_data(job)
        key = (
            data["vessel_search"],
            data["voyage"],
            data["operation_code"],
            data["booking"],
            data["port_transship"],
            data["tax_code"],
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
                    f"Đang xử lý NDV {index}/{len(booking_groups)}: "
                    f"{len(data['containers'])} container "
                    f"(Booking {data['booking']})",
                )
                browser = playwright.chromium.launch(
                    headless=False,
                    slow_mo=300,
                    args=["--start-maximized"],
                )
                try:
                    context_options = {}
                    if STORAGE_STATE.is_file():
                        context_options["storage_state"] = str(STORAGE_STATE)
                    context = browser.new_context(
                        no_viewport=True,
                        **context_options,
                    )
                    try:
                        page = context.new_page()
                        page.set_default_timeout(15000)
                        install_popup_watchers(context, page, toolbar)

                        if not run_stage(
                            page,
                            toolbar,
                            "Mở SmartPort Nam Đình Vũ",
                            lambda: open_website(page),
                        ):
                            raise RuntimeError("Không thể mở SmartPort Nam Đình Vũ.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Đăng nhập SmartPort",
                            lambda: login(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể đăng nhập SmartPort.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Mở chức năng Lệnh Hạ Cont Hàng",
                            lambda: open_dropoff_order(page),
                        ):
                            raise RuntimeError("Không thể mở Lệnh Hạ Cont Hàng.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Đính kèm file Booking",
                            lambda: attach_booking_file(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể đính kèm file Booking.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Chọn tàu / chuyến",
                            lambda: select_vessel(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể chọn tàu / chuyến.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Nhập thông tin Shipper",
                            lambda: fill_shipper(page, data),
                        ):
                            raise RuntimeError("Không thể nhập thông tin Shipper.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Nhập thông tin Container",
                            lambda: fill_container(page, data),
                        ):
                            raise RuntimeError("Không thể nhập thông tin Container.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Lưu thông tin Container",
                            lambda: save_container(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể lưu thông tin Container.")
                        if not run_stage(
                            page,
                            toolbar,
                            "Tìm mã số thuế khách hàng",
                            lambda: search_customer_tax_code(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể tìm mã số thuế khách hàng.")

                        post_status(
                            toolbar,
                            "Đã hoàn thành các bước NDV đã được ghi nhận.",
                        )
                        wait_for_user(
                            toolbar,
                            "Bạn hãy kiểm tra kết quả cuối cùng trên SmartPort. "
                            "Nhấn PLAY để tiếp tục.",
                        )
                    finally:
                        context.close()
                finally:
                    browser.close()
        post_status(toolbar, f"Đã xử lý xong {len(booking_groups)} lô NDV.")
    except StopRequested:
        post_status(toolbar, "Đã nhận lệnh STOP.")