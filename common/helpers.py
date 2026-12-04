"""Các hàm hỗ trợ tương tác Playwright và điều khiển luồng worker.

Toolbar chạy ở thread giao diện Tkinter, còn các hàm tại đây được gọi từ
thread automation. Giao tiếp trạng thái đi qua queue; hai Event dùng để
đồng bộ PLAY/PAUSE và STOP.
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from common.constants import TIMEOUT, SELECT_SEARCH_DELAY

class StopRequested(Exception):
    """Tín hiệu nội bộ để kết thúc quy trình khi người dùng bấm STOP."""

    pass

def post_status(toolbar, message):
    """Đưa thông báo trạng thái vào queue của toolbar.

    Args:
        toolbar: Đối tượng ``FloatingToolbar`` sở hữu queue.
        message: Nội dung chuyển thành chuỗi và hiển thị trên toolbar.
    """
    toolbar.message_queue.put(("status", str(message)))

def checkpoint(toolbar, message=""):
    """Chờ PLAY nếu đang tạm dừng và ném StopRequested nếu đã STOP.

    Việc chờ theo khoảng 0,2 giây giúp worker phát hiện STOP ngay cả khi
    đang ở trạng thái PAUSE. Nếu có ``message``, thông báo được gửi trước
    khi bắt đầu chờ.

    Args:
        toolbar: Đối tượng điều khiển có ``resume_event`` và ``stop_event``.
        message: Thông báo tùy chọn gửi trước lúc chờ.

    Raises:
        StopRequested: Nếu người dùng đã yêu cầu dừng quy trình.
    """
    if message:
        post_status(toolbar, message)
    while not toolbar.resume_event.wait(0.2):
        if toolbar.stop_event.is_set():
            raise StopRequested()
    if toolbar.stop_event.is_set():
        raise StopRequested()

def wait_for_user(toolbar, message):
    """Buộc chờ người dùng bấm PLAY trước khi tiếp tục.

    Args:
        toolbar: Đối tượng điều khiển worker.
        message: Hướng dẫn hiển thị trong lúc chờ xác nhận.
    """
    toolbar.resume_event.clear()
    post_status(toolbar, message)
    checkpoint(toolbar)

def fill_if_empty(locator, value, timeout=TIMEOUT):
    """Chờ locator hiển thị và chỉ điền nếu giá trị hiện tại đang trống.

    Đọc thử giá trị input; nếu không đọc được thì thử văn bản bên trong
    locator. Nếu cả hai cách đều lỗi, coi như trống và thử ``fill``.

    Args:
        locator: Locator Playwright của trường cần điền.
        value: Giá trị cần nhập; được chuyển thành chuỗi.
        timeout: Thời hạn chờ hiển thị, mili giây.

    Returns:
        ``True`` nếu đã điền; ``False`` nếu trường vốn đã có nội dung.

    Raises:
        Playwright exception: Nếu locator không hiển thị hoặc thao tác fill lỗi.
    """
    locator.wait_for(state="visible", timeout=timeout)
    try:
        current = locator.input_value(timeout=2500).strip()
    except Exception:
        try:
            current = locator.inner_text(timeout=1000).strip()
        except Exception:
            current = ""
    if current:
        return False
    locator.fill(str(value))
    return True

def fill_force(locator, value, timeout=TIMEOUT):
    """Luôn xóa dữ liệu hiện tại và điền giá trị mới.

    Args:
        locator: Locator Playwright của trường cần điền.
        value: Giá trị mới cần nhập.
        timeout: Thời hạn chờ hiển thị, mili giây.

    Returns:
        True nếu điền thành công.

    Raises:
        Playwright exception nếu locator không hiển thị
        hoặc thao tác fill thất bại.
    """
    locator.wait_for(state="visible", timeout=timeout)
    locator.fill(str(value), timeout=timeout)
    return True

def fill_always(locator, value, timeout=TIMEOUT):
    """Chờ locator hiển thị rồi ghi đè nội dung bằng giá trị được cung cấp.

    Args:
        locator: Locator Playwright của trường cần điền.
        value: Giá trị mới; được chuyển thành chuỗi.
        timeout: Thời hạn chờ hiển thị, mili giây.

    Raises:
        Playwright exception: Nếu chờ hoặc điền trường thất bại.
    """
    locator.wait_for(state="visible", timeout=timeout)
    locator.fill(str(value))

def kilograms_to_tons(value):
    """Đổi VGM từ kg sang tấn và làm tròn đến một chữ số thập phân."""
    try:
        kilograms = Decimal(str(value).strip())
    except (InvalidOperation, ValueError) as exc:
        raise ValueError(f"VGM không phải số kg hợp lệ: {value!r}") from exc
    if not kilograms.is_finite() or kilograms < 0:
        raise ValueError(f"VGM không phải số kg hợp lệ: {value!r}")
    tonnes = (kilograms / Decimal("1000")).quantize(
        Decimal("0.1"), rounding=ROUND_HALF_UP
    )
    return format(tonnes, "f")

def select_if_empty(page, selector, search_text, timeout=TIMEOUT):
    """Chọn kết quả đầu tiên trong combobox DevExtreme nếu ô đang trống.

    Mở combobox, nhập từ khóa tìm kiếm, chờ danh sách kết quả rồi bấm item
    đầu tiên đang hiển thị. Hàm không so khớp tên item với ``search_text``;
    caller nên kiểm tra lại lựa chọn trên website.

    Args:
        page: Tab Playwright chứa combobox và danh sách kết quả.
        selector: Selector của widget DevExtreme.
        search_text: Từ khóa nhập vào combobox.
        timeout: Thời hạn chờ locator, mili giây.

    Returns:
        ``True`` nếu đã chọn một item; ``False`` nếu combobox đã có giá trị.

    Raises:
        Playwright exception: Nếu widget hoặc kết quả không xuất hiện/kích hoạt.
    """
    combo = page.locator(selector).get_by_role("combobox")
    combo.wait_for(state="visible", timeout=timeout)
    try:
        current = combo.input_value(timeout=2000).strip()
    except Exception:
        current = ""
    if current:
        return False
    combo.click()
    combo.fill(str(search_text))
    page.wait_for_timeout(SELECT_SEARCH_DELAY)
    results = page.locator(".dx-list-item:visible")
    results.first.wait_for(state="visible", timeout=timeout)
    results.first.click()
    return True

def select_port_if_needed(page, selector, search_text, timeout=TIMEOUT):
    """Tìm và chọn cảng nếu trường chưa có tên cảng.

    Nếu trường đã chứa chữ cái thì coi là tên cảng và bỏ qua. Nếu không,
    xóa nội dung hiện tại, tìm theo từ khóa, chờ kết quả rồi chọn item đầu tiên.

    Args:
        page: Tab Playwright đang hiển thị biểu mẫu.
        selector: Selector vùng widget của trường cảng.
        search_text: Từ khóa dùng để lọc cảng.
        timeout: Thời hạn chờ trường và kết quả, mili giây.

    Returns:
        ``False`` nếu trường đã có tên cảng hoặc từ khóa rỗng; ``True`` nếu
        đã chọn một kết quả.
    """
    search_text = str(search_text or "").strip()
    if not search_text:
        return False

    field = page.locator(f"{selector} .dx-texteditor-input")
    field.wait_for(state="visible", timeout=timeout)
    current = field.input_value().strip()
    if any(char.isalpha() for char in current):
        print(f"Existing port name, skipping: {current}")
        return False
    if current:
        field.fill("")
    field.click()
    field.fill(search_text)
    page.wait_for_timeout(SELECT_SEARCH_DELAY)
    results = page.locator(".dx-list-item:visible")
    results.first.wait_for(state="visible", timeout=timeout)
    results.first.click()
    return True

def check_if_needed(locator, timeout=TIMEOUT):
    """Đảm bảo checkbox đang được chọn, tránh thao tác toggle mù.

    Args:
        locator: Locator Playwright của checkbox.
        timeout: Thời hạn chờ checkbox hiển thị, mili giây.
    """
    locator.wait_for(state="visible", timeout=timeout)
    if not locator.is_checked():
        locator.check()

def screenshot_error(page, filename="automation_error.png"):
    """Thử chụp toàn trang để hỗ trợ xử lý thủ công.

    Ảnh được ghi vào đường dẫn tương đối so với thư mục chạy chương trình.

    Returns:
        Đường dẫn tuyệt đối của ảnh nếu chụp thành công; chuỗi rỗng nếu lỗi.

    Args:
        page: Tab Playwright cần chụp.
        filename: Tên/đường dẫn file đích.
    """
    try:
        page.screenshot(path=filename, full_page=True)
        return str(Path(filename).resolve())
    except Exception:
        return ""

def manual_intervention(page, toolbar, field_name, error, scope=""):
    """Tạm dừng để người dùng tự sửa giao diện sau một lỗi automation.

    Gửi hướng dẫn lên toolbar, cố gắng chụp ảnh và in lỗi chi tiết ra console.
    Sau khi người dùng bấm PLAY, hàm trả về; nó không tự chạy lại action lỗi.

    Args:
        page: Tab đang ở trạng thái cần người dùng kiểm tra.
        toolbar: Đối tượng nhận trạng thái và tín hiệu tiếp tục/dừng.
        field_name: Tên công đoạn/trường hiển thị cho người dùng.
        error: Exception gốc, được in vào console.
        scope: Nhãn phạm vi tùy chọn dùng trong thông báo.
    """
    shot = screenshot_error(page)
    toolbar.resume_event.clear()
    message = f"Cần kiểm tra thủ công: {field_name}. Sửa trên trình duyệt rồi nhấn PLAY."
    if scope:
        message += f" ({scope})"
    if shot:
        message += f" Ảnh lỗi: {shot}"
    post_status(toolbar, message)
    print(f"[MANUAL] {field_name}: {error}")
    checkpoint(toolbar)

def run_field(page, toolbar, field_name, action):
    """Chạy một action của trường sau checkpoint, chuyển lỗi thành can thiệp tay.

    Returns:
        ``True`` nếu action thành công; ``False`` nếu cần người dùng xử lý.

    ``StopRequested`` luôn được truyền lên để kết thúc quy trình; các exception
    khác được báo cho người dùng và không làm worker dừng ngay lập tức.

    Args:
        page: Tab Playwright dùng để chụp ảnh khi xảy ra lỗi.
        toolbar: Đối tượng điều khiển và hiển thị trạng thái.
        field_name: Tên trường đưa vào thông báo.
        action: Hàm không tham số thực hiện thao tác trường.
    """
    checkpoint(toolbar, f"Đang xử lý: {field_name}")
    try:
        action()
        return True
    except StopRequested:
        raise
    except Exception as exc:
        manual_intervention(page, toolbar, field_name, exc, "trường dữ liệu")
        return False

def run_stage(page, toolbar, stage_name, action):
    """Chạy một công đoạn với cơ chế checkpoint và xử lý lỗi tương tự run_field.

    Returns:
        ``True`` nếu công đoạn thành công; ``False`` nếu lỗi đã được chuyển
        thành yêu cầu can thiệp thủ công.

    Args:
        page: Tab Playwright dùng cho công đoạn.
        toolbar: Đối tượng điều khiển và hiển thị trạng thái.
        stage_name: Tên công đoạn đưa vào thông báo.
        action: Hàm không tham số thực hiện công đoạn.
    """
    checkpoint(toolbar, f"Đang thực hiện: {stage_name}")
    try:
        action()
        return True
    except StopRequested:
        raise
    except Exception as exc:
        manual_intervention(page, toolbar, stage_name, exc, "công đoạn")
        return False

def install_popup_watchers(context, page, toolbar):
    """Theo dõi dialog, popup/tab mới và một số popup HTML phổ biến.

    Khi phát hiện popup, watcher tạm dừng worker bằng cách clear
    ``resume_event`` rồi báo toolbar. Watcher không tự đóng dialog hay popup;
    người dùng phải xử lý trên trình duyệt và bấm PLAY. ``watched`` ngăn
    cùng một Page được gắn listener nhiều lần.

    Args:
        context: BrowserContext để theo dõi các Page mới.
        page: Page ban đầu cần gắn listeners.
        toolbar: Đối tượng nhận cảnh báo và được dùng để tạm dừng worker.
    """
    watched = set()

    def pause(message):
        """Đặt worker ở trạng thái chờ và hiển thị hướng dẫn."""
        if not toolbar.stop_event.is_set():
            toolbar.resume_event.clear()
            post_status(toolbar, message)

    def watch(target):
        marker = id(target)
        if marker in watched:
            return
        watched.add(marker)

        def on_dialog(dialog):
            """Báo loại dialog trình duyệt; không tự accept/dismiss."""
            pause(f"Phát hiện hộp thoại trình duyệt ({dialog.type}). Xử lý rồi nhấn PLAY.")
        target.on("dialog", on_dialog)

        try:
            # Script theo dõi các popup HTML bằng MutationObserver. Dropdown
            # của DevExtreme bị loại trừ để tránh pause khi mở danh sách chọn.
            target.add_init_script("""
            (() => {
              const selectors = [
                '[role="dialog"]','[role="alertdialog"]','[aria-modal="true"]',
                '.swal2-container','.swal2-popup','.modal.show','.ui-dialog',
                '.toast','.toastr','.dx-popup-wrapper'
              ];
              const seen = new WeakSet();
              const scan = () => selectors.forEach(s =>
                document.querySelectorAll(s).forEach(el => {
                  if (seen.has(el)) return;
                  seen.add(el);
                  if (el.closest('.dx-dropdowneditor-overlay')) return;
                  console.log('__PORT_AUTOMATION_POPUP__');
                })
              );
              new MutationObserver(scan).observe(document.documentElement,
                {childList:true,subtree:true,attributes:true});
              setTimeout(scan, 500);
            })();
            """)
        except Exception:
            pass

        def on_console(msg):
            """Nhận tín hiệu popup do init script ghi vào console."""
            if "__PORT_AUTOMATION_POPUP__" in msg.text:
                pause("Phát hiện popup trên trang. Kiểm tra rồi nhấn PLAY.")
        target.on("console", on_console)

        def on_popup(popup):
            """Gắn watcher cho tab/window mới do trang mở."""
            watch(popup)

        target.on("popup", on_popup)

    watch(page)
    context.on("page", watch)
