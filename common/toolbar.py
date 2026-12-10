"""Thanh điều khiển Tkinter nổi cho worker automation."""

import queue
import threading
import tkinter as tk

class FloatingToolbar:
    """Cửa sổ nhỏ cung cấp PLAY, PAUSE, STOP và hiển thị trạng thái worker.

    Worker được chạy trong daemon thread; mọi thông báo từ worker đi qua
    ``message_queue`` để Tkinter chỉ cập nhật widget trong thread giao diện.
    """

    def __init__(self, worker_function, title="PORT AUTOMATION"):
        """Khởi tạo trạng thái; chưa tạo cửa sổ cho tới khi gọi ``run``.

        Args:
            worker_function: Hàm nhận toolbar và thực thi quy trình cảng.
            title: Tiêu đề cửa sổ.
        """
        self.worker_function = worker_function
        self.title = title
        self.resume_event = threading.Event()
        self.stop_event = threading.Event()
        self.message_queue = queue.Queue()
        self.worker_thread = None
        self.root = None
        self.status_var = None
        self.hidden_window = None

    def run(self):
        """Tạo giao diện, lên lịch đọc queue rồi chạy Tkinter mainloop.

        Đây là hàm chặn cho tới khi cửa sổ Tkinter bị đóng.
        """
        self.root = tk.Tk()
        self.root.title(self.title)
        self.root.update_idletasks()
        width, height = 340, 155
        x = max(0, self.root.winfo_screenwidth() - width - 20)
        self.root.geometry(f"{width}x{height}+{x}+40")
        self.root.resizable(False, False)
        self.root.attributes("-topmost", True)
        self.root.configure(bg="#20242b")

        header = tk.Frame(self.root, bg="#303640", height=30)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text=self.title, bg="#303640", fg="white",
                 font=("Segoe UI", 9, "bold")).pack(side="left", padx=9)
        tk.Button(header, text="—", command=self.hide, bg="#303640",
                  fg="white", relief="flat", width=3).pack(side="right", padx=2)
        tk.Button(header, text="×", command=self.close, bg="#303640",
                  fg="white", relief="flat", width=3).pack(side="right")
        header.bind("<ButtonPress-1>", self._drag_start)
        header.bind("<B1-Motion>", self._drag_move)

        self.status_var = tk.StringVar(value="Nhấn PLAY để bắt đầu.")
        status_panel = tk.Frame(
            self.root,
            bg="#303640",
            highlightbackground="#59636f",
            highlightthickness=1,
        )
        status_panel.pack(fill="x", padx=10, pady=(7, 3))
        tk.Label(status_panel, text="THÔNG BÁO", bg="#303640",
                 fg="#8bd5ff", font=("Segoe UI", 8, "bold")).pack(
                     anchor="w", padx=8, pady=(4, 0))
        tk.Label(status_panel, textvariable=self.status_var, bg="#303640",
                 fg="#e8edf2", wraplength=300, justify="left",
                 anchor="w", font=("Segoe UI", 9), height=3).pack(
                     fill="x", padx=8, pady=(1, 5))

        buttons = tk.Frame(self.root, bg="#20242b")
        buttons.pack(pady=4)
        tk.Button(buttons, text="▶ PLAY", width=8, command=self.play,
                  bg="#238636", fg="white", relief="flat").pack(side="left", padx=3)
        tk.Button(buttons, text="Ⅱ PAUSE", width=8, command=self.pause,
                  bg="#9a6700", fg="white", relief="flat").pack(side="left", padx=3)
        tk.Button(buttons, text="■ STOP", width=8, command=self.stop,
                  bg="#da3633", fg="white", relief="flat").pack(side="left", padx=3)

        self.root.after(100, self._process_messages)
        self.root.mainloop()

    def _drag_start(self, event):
        """Ghi tọa độ chuột khi bắt đầu kéo thanh tiêu đề.

        ``event.x`` và ``event.y`` là tọa độ tương đối trong widget tiêu đề.
        """
        self._drag_x, self._drag_y = event.x, event.y

    def _drag_move(self, event):
        """Di chuyển cửa sổ dựa trên độ lệch chuột so với lúc bắt đầu kéo.

        Args:
            event: Sự kiện kéo chuột do Tkinter gửi vào.
        """
        x = self.root.winfo_x() + event.x - self._drag_x
        y = self.root.winfo_y() + event.y - self._drag_y
        self.root.geometry(f"+{x}+{y}")

    def play(self):
        """Khởi chạy worker nếu chưa chạy, nếu không thì bỏ trạng thái PAUSE.

        Việc ``set`` resume event cũng giải phóng worker đang ở checkpoint.
        """
        if self.worker_thread is None or not self.worker_thread.is_alive():
            self.stop_event.clear()
            self.resume_event.set()
            self.worker_thread = threading.Thread(target=self._worker, daemon=True)
            self.worker_thread.start()
        else:
            self.stop_event.clear()
            self.resume_event.set()
            self.message_queue.put(("status", "Đã tiếp tục quy trình."))

    def pause(self):
        """Yêu cầu worker tạm dừng tại checkpoint kế tiếp.

        Hàm không hủy thao tác Playwright đang diễn ra.
        """
        self.resume_event.clear()
        self.message_queue.put(("status", "Đã tạm dừng. Nhấn PLAY để tiếp tục."))

    def stop(self):
        """Đặt cờ STOP và mở Event để worker thoát khỏi checkpoint đang chờ."""
        self.stop_event.set()
        self.resume_event.set()
        self.message_queue.put(("status", "Đang dừng và đóng trình duyệt..."))

    def _worker(self):
        """Chạy hàm quy trình, chuyển lỗi thành trạng thái hiển thị cho UI.

        Luôn gửi message ``finished`` trong ``finally`` để đánh dấu kết thúc;
        UI hiện chỉ đọc message này mà không có hành vi riêng cho nó.
        """
        try:
            self.worker_function(self)
            self.message_queue.put(("status", "Quy trình đã kết thúc."))
        except Exception as exc:
            self.message_queue.put(("status", f"Quy trình gặp lỗi: {exc}"))
        finally:
            self.message_queue.put(("finished", None))

    def _process_messages(self):
        """Rút hết thông báo hiện có khỏi queue và cập nhật nhãn trạng thái.

        Hàm tự lên lịch chạy lại sau 100 ms. Loại message ``finished`` hiện
        chưa có xử lý giao diện riêng; chỉ message ``status`` được hiển thị.
        """
        if not self.root or not self.root.winfo_exists():
            return
        try:
            while True:
                kind, value = self.message_queue.get_nowait()
                if kind == "status":
                    self.status_var.set(str(value))
        except queue.Empty:
            pass
        self.root.after(100, self._process_messages)

    def hide(self):
        """Ẩn toolbar và tạo/hiện cửa sổ nhỏ để mở lại toolbar."""
        self.root.withdraw()
        if self.hidden_window is None or not self.hidden_window.winfo_exists():
            self.hidden_window = tk.Toplevel()
            self.hidden_window.title("Automation")
            self.hidden_window.geometry("120x42+1000+100")
            self.hidden_window.attributes("-topmost", True)
            tk.Button(self.hidden_window, text="Mở Toolbar",
                      command=self.show).pack(expand=True, fill="both")
        else:
            self.hidden_window.deiconify()

    def show(self):
        """Ẩn nút mở lại và khôi phục toolbar lên trước các cửa sổ khác."""
        if self.hidden_window and self.hidden_window.winfo_exists():
            self.hidden_window.withdraw()
        self.root.deiconify()
        self.root.attributes("-topmost", True)

    def close(self):
        """Gửi STOP rồi đóng cửa sổ sau một khoảng trễ ngắn."""
        self.stop()
        self.root.after(500, self.root.destroy)
