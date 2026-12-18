import getpass
import os
import re
import unicodedata
from pathlib import Path
import common.environment

from playwright.sync_api import (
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


URL = os.getenv("HATECO_URL", "https://eport.hhit.com.vn/login")
ERROR_SCREENSHOT = Path(__file__).with_name("hateco_error.png")

CONTAINER_TYPES = {
    "40HC": {
        "search": "45G0",
        "label": "45G0 : General",
    },
    "40": {
        "search": "42G0",
        "label": "42G0 : General",
    },
    "20": {
        "search": "22G0",
        "label": "22G0 : General",
    },
}

SHIPPING_LINES = {
    "emc": {
        "search": "emc",
        "label": "EMC : EVER GREEN",
    },
    "msk": {
        "search": "mae",
        "label": "MAE : MAERSK LINE",
    },
    "hpl": {
        "search": "hlc",
        "label": "HLC : Hapag Lloyd",
    },
}

PORT_OPTIONS = {
    # Add manually selected ports as: "sheet name": {"search": "...", "label": "..."}
}


def get_login_credentials() -> tuple[str, str]:
    username = os.getenv("HATECO_USERNAME", "").strip()
    password = os.getenv("HATECO_PASSWORD", "")
    if not password:
        password = getpass.getpass("Nhập mật khẩu ePort HATECO: ")
    if not username or not password:
        raise ValueError("Thiếu tài khoản hoặc mật khẩu HATECO.")
    return username, password


def save_error_screenshot(page) -> None:
    try:
        page.screenshot(path=str(ERROR_SCREENSHOT), full_page=True)
        print(f"Đã lưu ảnh lỗi: {ERROR_SCREENSHOT}")
    except Exception as error:
        print(f"Không thể lưu ảnh lỗi: {error}")


def login(page, toolbar) -> None:
    print("\n[1] ĐĂNG NHẬP EPORT HATECO")
    page.goto(URL, wait_until="domcontentloaded")

    username, password = get_login_credentials()
    page.locator('input[name="user"]').fill(username)
    page.locator('input[name="password"]').fill(password)
    page.get_by_role("button", name="Đăng nhập").click()
    page.get_by_role("button", name="LỆNH HẠ CONT HÀNG").wait_for(
        state="visible"
    )
    print("Đăng nhập thành công.")


def attach_document(page, toolbar) -> None:
    print("\n[2] ĐÍNH KÈM CHỨNG TỪ")
    page.get_by_role("button", name="LỆNH HẠ CONT HÀNG").click()
    page.get_by_role("button", name="partition Đính kèm chứng từ").click()
    page.get_by_role("button", name="plus Tải lên").click()
    wait_for_user(
        toolbar,
        "Hãy tự chọn file chứng từ trên cửa sổ chọn file. "
        "Sau khi chọn xong, nhấn PLAY để tiếp tục.",
    )
    page.get_by_role("button", name="OK").click()
    print("Đã xác nhận file chứng từ đã chọn.")


def select_vessel(page, data, toolbar) -> None:
    print("\n[3] CHỌN TÀU / CHUYẾN")
    page.get_by_role("button", name="partition Chọn tàu / chuyến").click()
    fill_field(
        page,
        page.get_by_role("textbox", name="Tìm kiếm"),
        data["vessel_search"],
        "Tìm kiếm tàu/chuyến",
        toolbar,
    )
    selected, reason = select_voyage(page, data.get("voyage", ""))
    if selected:
        print(f'Đã tự chọn chuyến "{data["voyage"]}".')
        return

    voyage = str(data.get("voyage", "") or "").strip()
    target = f'số chuyến "{voyage}"' if voyage else "số chuyến cần chọn"
    wait_for_user(
        toolbar,
        f'Đã tìm "{data["vessel_search"]}" nhưng {reason}. '
        f"Hãy tự chọn đúng tàu/chuyến ({target}) trên website, "
        "sau đó nhấn PLAY.",
    )


def select_voyage(page, voyage: str) -> tuple[bool, str]:
    """Select an exact voyage match when it appears in only one visible row."""
    voyage = str(voyage or "").strip()
    if not voyage:
        return False, "chưa có số chuyến từ Google Sheets"

    page.wait_for_timeout(SELECT_SEARCH_DELAY)
    rows = page.get_by_role("row")
    try:
        matching_rows = []
        for index in range(rows.count()):
            row = rows.nth(index)
            if not row.is_visible():
                continue
            cells = row.get_by_role("gridcell", name=voyage, exact=True)
            visible_cells = []
            for cell_index in range(cells.count()):
                cell = cells.nth(cell_index)
                if cell.is_visible():
                    visible_cells.append(cell)
            if visible_cells:
                matching_rows.append(visible_cells[0])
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
        matching_rows[0].dblclick(timeout=TIMEOUT)
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                "Không thể tiếp tục: trình duyệt đã đóng khi chọn số chuyến."
            ) from error
        return False, f"không thể tự chọn số chuyến {voyage} ({error})"
    return True, ""


def fill_shipper(page, data, toolbar) -> None:
    print("\n[4] NHẬP THÔNG TIN SHIPPER")
    fill_field(
        page,
        'input[name="shipperName"]',
        data["shipper_name"],
        "Tên chủ hàng",
        toolbar,
    )
    fill_field(
        page,
        'input[name="shipperRepresent"]',
        "TRUONG",
        "Tên người đại diện",
        toolbar,
    )
    fill_field(
        page,
        'input[name="shipperTel"]',
        "0866070919",
        "Số điện thoại",
        toolbar,
    )


def fill_field(page, selector, value: str, field_name: str, toolbar=None) -> None:
    field = page.locator(selector) if isinstance(selector, str) else selector
    try:
        field.fill(value, timeout=TIMEOUT)
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                f"Không thể tiếp tục: trình duyệt đã đóng khi nhập {field_name}."
            ) from error
        print(f"Không thể tự nhập {field_name}: {error}")
        if toolbar is None:
            raise
        wait_for_user(
            toolbar,
            f"Hãy nhập thủ công trường {field_name} trên website, "
            "sau đó nhấn PLAY để tiếp tục.",
        )


def choose_dropdown(
    page,
    selector: str,
    search_text: str,
    option_pattern: re.Pattern,
    toolbar=None,
    fallback_search_text: str = "",
    result_index: int = -1,
    manual_port_name: str = "",
) -> None:
    try:
        search = page.locator(selector)
        search.wait_for(state="visible", timeout=TIMEOUT)
        select = search.locator(
            "xpath=ancestor::div[contains(concat(' ', normalize-space(@class), "
            "' '), ' ant-select ')][1]"
        )
        selection_item = select.locator(".ant-select-selection-item")
        if selection_item.count():
            selection_item.click()
        else:
            select.locator(".ant-select-selector").click()
        search.fill(search_text)

        def find_visible_matches():
            matches = page.get_by_text(option_pattern)
            visible = {}
            for index in range(matches.count()):
                candidate = matches.nth(index)
                if candidate.is_visible():
                    label = candidate.inner_text().strip()
                    visible.setdefault(label.casefold(), candidate)
            return visible

        visible_matches = find_visible_matches()
        if (
            not visible_matches
            and fallback_search_text
            and fallback_search_text != search_text
        ):
            search.fill(fallback_search_text)
            visible_matches = find_visible_matches()

        if result_index >= 0:
            page.get_by_text(option_pattern).nth(result_index).click()
            return

        if len(visible_matches) == 1:
            next(iter(visible_matches.values())).click()
            return

        reason = "không tìm thấy lựa chọn phù hợp"
        if len(visible_matches) > 1:
            labels = ", ".join(sorted(visible_matches))
            reason = f"có nhiều lựa chọn phù hợp: {labels}"
        print(f"Không thể tự chọn trường {selector}: {reason}.")
    except PlaywrightError as error:
        if page.is_closed():
            raise RuntimeError(
                f"Không thể tiếp tục: trình duyệt đã đóng ở trường {selector}."
            ) from error
        print(f"Không thể tự chọn trường {selector}: {error}")
    if toolbar is None:
        raise
    wait_for_user(
        toolbar,
        f"Hãy tự chọn giá trị phù hợp trong trường {selector} trên website, "
        "sau đó nhấn PLAY để nhập trường tiếp theo.",
    )
    if selector == "#rc_select_0":
        carrier = page.locator(selector).locator(
            "xpath=ancestor::div[contains(concat(' ', normalize-space(@class), "
            "' '), ' ant-select ')][1]"
        ).locator(".ant-select-selection-item")
        print(f"Hãng tàu đã chọn thủ công: {carrier.inner_text().strip()}")
    elif selector in ("#rc_select_3", "#rc_select_4") and manual_port_name:
        selected_port = page.locator(selector).locator(
            "xpath=ancestor::div[contains(concat(' ', normalize-space(@class), "
            "' '), ' ant-select ')][1]"
        ).locator(".ant-select-selection-item").inner_text().strip()
        print(
            "Dòng thêm vào PORT_OPTIONS:\n"
            f"    {manual_port_name.strip()!r}: "
            f"{{'search': {search_text!r}, 'label': {selected_port!r}}},"
        )


def abbreviation_pattern(abbreviation: str) -> re.Pattern:
    abbreviation = abbreviation.strip()
    if not abbreviation:
        raise ValueError("Mã hãng tàu không được để trống.")
    pattern = ".*".join(re.escape(character) for character in abbreviation)
    return re.compile(pattern, re.IGNORECASE)


def shipping_line_search_term(shipping_line: str) -> str:
    """Return a configured search alias or the original shipping-line code."""
    code = str(shipping_line or "").strip()
    configured = SHIPPING_LINES.get(code.casefold())
    return configured["search"] if configured else code


def shipping_line_option_pattern(shipping_line: str) -> re.Pattern:
    """Match the configured carrier label exactly, or use the code abbreviation."""
    code = str(shipping_line or "").strip()
    configured = SHIPPING_LINES.get(code.casefold())
    if configured:
        return re.compile(
            rf"^{re.escape(configured['label'])}$",
            re.IGNORECASE,
        )
    return abbreviation_pattern(shipping_line_search_term(code))


def port_pattern(port_name: str) -> re.Pattern:
    port_name = port_name.strip()
    if not port_name:
        raise ValueError("Tên cảng không được để trống.")
    return re.compile(
        rf"(?:.*:\s*)?{re.escape(port_name)}$",
        re.IGNORECASE,
    )


def port_search_term(port_name: str) -> str:
    """Return a configured search alias or the existing first-three-char term."""
    name = str(port_name or "")
    configured = PORT_OPTIONS.get(name.strip().casefold())
    return configured["search"] if configured else name[:3]


def port_option_pattern(port_name: str) -> re.Pattern:
    """Match a configured port label exactly, or use the existing port pattern."""
    name = str(port_name or "").strip()
    configured = PORT_OPTIONS.get(name.casefold())
    if configured:
        return re.compile(
            rf"^{re.escape(configured['label'])}$",
            re.IGNORECASE,
        )
    return port_pattern(name)


def add_container(page, data: dict, container: dict, index: int, toolbar) -> None:
    print(f"\n[5] NHẬP CONTAINER {index}: {container['number']}")
    page.get_by_role("button", name="plus-circle Thêm container").click()
    fill_field(
        page,
        'input[name="bookingNo"]',
        data["booking"],
        "Số Booking",
        toolbar,
    )

    shipping_code = data["shipping_line"].strip()
    shipping_search = shipping_line_search_term(shipping_code)
    choose_dropdown(
        page,
        "#rc_select_0",
        shipping_search,
        shipping_line_option_pattern(shipping_code),
        toolbar=toolbar,
        fallback_search_text=shipping_search[:1],
    )
    choose_dropdown(
        page,
        "#rc_select_3",
        port_search_term(data["port_of_discharge"]),
        port_option_pattern(data["port_of_discharge"]),
        toolbar=toolbar,
        manual_port_name=data["port_of_discharge"],
    )
    choose_dropdown(
        page,
        "#rc_select_4",
        port_search_term(data["final_port"]),
        port_option_pattern(data["final_port"]),
        toolbar=toolbar,
        result_index=2,
        manual_port_name=data["final_port"],
    )

    fill_field(
        page,
        'input[name="containerNo"]',
        container["number"],
        "Số container",
        toolbar,
    )
    fill_field(
        page,
        'input[name="commodity"]',
        container["commodity"],
        "Hàng hóa",
        toolbar,
    )
    fill_field(
        page,
        page.get_by_role("spinbutton"),
        container["weight"],
        "Trọng lượng",
        toolbar,
    )
    container_type = CONTAINER_TYPES[container["container_type"]]
    choose_dropdown(
        page,
        "#rc_select_2",
        container_type["search"],
        re.compile(re.escape(container_type["label"]), re.IGNORECASE),
        toolbar,
    )
    fill_field(
        page,
        'input[name="sealNo"]',
        container["seal"],
        "Số chì hãng tàu",
        toolbar,
    )

    wait_for_user(
        toolbar,
        f"Kiểm tra và xác nhận lưu container {index}/{len(data['containers'])} "
        f"({container['number']}). Nhấn PLAY để lưu.",
    )
    page.get_by_role("button", name="Lưu").click()


def search_tax_code(page, data, toolbar) -> None:
    print("\n[6] CHUYỂN BƯỚC VÀ TÌM MÃ SỐ THUẾ")
    page.get_by_role("button", name="double-right Tiếp tục").click()
    tax_input = page.get_by_role("textbox", name="Nạp dữ liệu mã số thuế")
    fill_field(
        page,
        tax_input,
        data["tax_code"],
        "Mã số thuế",
        toolbar,
    )
    page.get_by_role("button", name="Tìm kiếm").click()
    print(f"Đã tìm kiếm mã số thuế: {data['tax_code']}")
    wait_for_user(
        toolbar,
        "Hãy kiểm tra kết quả tìm kiếm trên ePort HATECO.",
    )


def build_job_data(job: dict) -> dict:
    """Map one Google Sheets job to the existing HATECO form data."""
    shipper_name = str(job.get("customer", "") or "").strip()
    shipper_name = shipper_name.replace("đ", "d").replace("Đ", "D")
    shipper_name = "".join(
        character
        for character in unicodedata.normalize("NFD", shipper_name)
        if unicodedata.category(character) != "Mn"
    )

    type_cont = str(job.get("type_cont", "") or job.get("iso", "") or "").strip().upper()
    return {
        "vessel_search": job.get("ship_name", "") or "",
        "voyage": job.get("voyage", "") or "",
        "shipper_name": shipper_name,
        "booking": job.get("booking", "") or "",
        "shipping_line": job.get("vessel", "") or "",
        "port_of_discharge": (
            job.get("port_to", "") or job.get("port_transship", "") or ""
        ),
        "final_port": (
            job.get("port_to", "") or job.get("port_transship", "") or ""
        ),
        "tax_code": job.get("mst", "") or "",
        "containers": [{
            "number": job.get("container", ""),
            "container_type": type_cont,
            "commodity": job.get("commodity", "") or "",
            "weight": job.get("vgm", "") or "",
            "seal": job.get("seal", "") or "",
        }],
    }


def build_booking_data(jobs: list) -> list:
    """Keep containers with the same booking-level fields in one HATECO form."""
    groups = {}
    ordered_groups = []
    for job in jobs:
        data = build_job_data(job)
        key = (
            data["vessel_search"],
            data["voyage"],
            data["booking"],
            data["shipping_line"],
            data["port_of_discharge"],
            data["final_port"],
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
                    f"Đang xử lý HATECO {index}/{len(booking_groups)}: "
                    f"{len(data['containers'])} container "
                    f"(Booking {data['booking']})",
                )
                browser = playwright.chromium.launch(
                    headless=False,
                    slow_mo=250,
                    args=["--start-maximized"],
                )
                try:
                    context = browser.new_context(no_viewport=True)
                    try:
                        page = context.new_page()
                        page.set_default_timeout(TIMEOUT)
                        install_popup_watchers(context, page, toolbar)

                        if not run_stage(page, toolbar, "Đăng nhập ePort HATECO", lambda: login(page, toolbar)):
                            raise RuntimeError("Không thể đăng nhập ePort HATECO.")
                        if not run_stage(page, toolbar, "Đính kèm chứng từ", lambda: attach_document(page, toolbar)):
                            raise RuntimeError("Không thể đính kèm chứng từ HATECO.")
                        if not run_stage(page, toolbar, "Chọn tàu / chuyến", lambda: select_vessel(page, data, toolbar)):
                            raise RuntimeError("Không thể chọn tàu / chuyến HATECO.")
                        if not run_stage(page, toolbar, "Nhập thông tin Shipper", lambda: fill_shipper(page, data, toolbar)):
                            raise RuntimeError("Không thể nhập thông tin Shipper.")

                        for container_index, container in enumerate(data["containers"], start=1):
                            if not run_stage(
                                page,
                                toolbar,
                                f"Nhập container {container['number']}",
                                lambda container=container, container_index=container_index:
                                    add_container(
                                        page, data, container,
                                        container_index, toolbar,
                                    ),
                            ):
                                raise RuntimeError(
                                    f"Không thể lưu container {container['number']}."
                                )

                        if not run_stage(
                            page,
                            toolbar,
                            "Tìm mã số thuế khách hàng",
                            lambda: search_tax_code(page, data, toolbar),
                        ):
                            raise RuntimeError("Không thể tìm mã số thuế HATECO.")

                        post_status(
                            toolbar,
                            "Đã hoàn thành các bước HATECO đã được ghi nhận.",
                        )
                        wait_for_user(
                            toolbar,
                            "Bạn hãy kiểm tra kết quả cuối cùng trên HATECO. "
                            "Nhấn PLAY để tiếp tục.",
                        )
                    finally:
                        context.close()
                finally:
                    browser.close()
        post_status(toolbar, f"Đã xử lý xong {len(booking_groups)} lô HATECO.")
    except PlaywrightTimeoutError:
        post_status(toolbar, "LỖI: WEBSITE HATECO KHÔNG PHẢN HỒI ĐÚNG THỜI GIAN.")
    except StopRequested:
        post_status(toolbar, "Đã nhận lệnh STOP.")
    except Exception as error:
        post_status(toolbar, f"ĐÃ XẢY RA LỖI HATECO: {error}")
