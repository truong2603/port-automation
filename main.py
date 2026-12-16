"""PORT AUTOMATION desktop interface for selecting Google Sheets jobs."""

import importlib
import math
import os
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

from automation import NDV as ndv, hateco, hict, port_3
from common.google_sheet import list_month_sheets, read_month_jobs
from common.toolbar import FloatingToolbar
from config.hict_config import DATA


PORT_FILTERS = ("Tất cả", "HICT", "NDV", "HATECO", "Cảng 2", "Cảng 3")
STATUS_FILTERS = ("Tất cả", "Hoàn thành", "Chưa hoàn thành")
DATE_FORMATS = ("%Y-%m-%d %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y", "%d/%m/%y")
DEFAULT_SHEET_URL = (
    "https://docs.google.com/spreadsheets/d/1QKWLK7m7F3JmHQ8calLS42gok_EyeQUHHt9yVPfv_Qg/"
    "edit?gid=847438144#gid=847438144"
)


class RoundedInput(tk.Canvas):
    """Input widget with a lightweight rounded outline."""

    def __init__(self, parent, textvariable, canvas_width=240):
        super().__init__(
            parent,
            width=canvas_width,
            height=42,
            background="#FFFFFF",
            borderwidth=0,
            highlightthickness=0,
        )
        self._focused = False
        self.entry = tk.Entry(
            self,
            textvariable=textvariable,
            relief="flat",
            borderwidth=0,
            highlightthickness=0,
            background="#FFFFFF",
            foreground="#263746",
            insertbackground="#159AA5",
            font=("Segoe UI", 10),
        )
        self.entry.bind("<FocusIn>", self._focus_in)
        self.entry.bind("<FocusOut>", self._focus_out)
        self.bind("<Configure>", self._draw_field)
        self._draw_field()

    def _focus_in(self, _event):
        self._focused = True
        self._draw_field()

    def _focus_out(self, _event):
        self._focused = False
        self._draw_field()

    def _draw_field(self, _event=None):
        width = max(self.winfo_width(), 2)
        height = max(self.winfo_height(), 2)
        radius = min(7, height / 2, width / 2)
        points = []
        corners = (
            (radius, radius, 180),
            (width - radius, radius, 270),
            (width - radius, height - radius, 0),
            (radius, height - radius, 90),
        )
        for center_x, center_y, start_angle in corners:
            for step in range(7):
                angle = math.radians(start_angle + step * 15)
                points.extend((
                    center_x + radius * math.cos(angle),
                    center_y + radius * math.sin(angle),
                ))
        self.delete("field-outline")
        self.create_polygon(
            points,
            fill="#FFFFFF",
            outline="#159AA5" if self._focused else "#C7D2D9",
            width=2,
            tags="field-outline",
        )
        self.tag_lower("field-outline")
        self.entry.place(
            x=11,
            y=7,
            width=max(width - 22, 1),
            height=max(height - 14, 1),
        )


def _normalize_search_date(value):
    value = str(value or "").strip()
    for date_format in DATE_FORMATS:
        try:
            return datetime.strptime(value, date_format).date().isoformat()
        except ValueError:
            continue
    return None


def _matches_date(value, query):
    query = str(query or "").strip().casefold()
    if not query:
        return True

    value = str(value or "").strip()
    if query in value.casefold():
        return True

    normalized_query = _normalize_search_date(query)
    return bool(normalized_query and _normalize_search_date(value) == normalized_query)


def _today_search_date(now=None):
    current = now or datetime.now()
    return current.strftime("%d/%m/%Y")


def _matches_status(status, status_filter):
    status_filter = str(status_filter or "").strip()
    if status_filter in ("", "Tất cả"):
        return True
    status = str(status or "").strip()
    if status_filter == "Hoàn thành":
        return status == "Hoàn thành"
    if status_filter == "Chưa hoàn thành":
        return status != "Hoàn thành"
    return True


def _port_group(port):
    normalized = str(port or "").strip().upper()
    if "HICT" in normalized:
        return "HICT"
    if "HATECO" in normalized or "HHIT" in normalized:
        return "HATECO"
    if "NDV" in normalized or "NAM ĐÌNH VŨ" in normalized or "NAM DINH VU" in normalized:
        return "NDV"
    if "CẢNG 2" in normalized or "CANG 2" in normalized or "PORT 2" in normalized:
        return "Cảng 2"
    if "CẢNG 3" in normalized or "CANG 3" in normalized or "PORT 3" in normalized:
        return "Cảng 3"
    return None


def validate_jobs(jobs):
    """Return all user-correctable issues before opening an automation browser."""
    issues = []
    if not DATA.get("username") or not DATA.get("password"):
        issues.append("Thiếu tài khoản HICT. Kiểm tra HICT_USERNAME và HICT_PASSWORD.")
    for job in jobs:
        row = job.get("row_number", "?")
        if not job.get("booking"):
            issues.append(f"Dòng {row}: thiếu Booking.")
        if not job.get("container"):
            issues.append(f"Dòng {row}: thiếu Container.")
        if not job.get("port"):
            issues.append(f"Dòng {row}: thiếu Cảng.")
        elif not _port_group(job["port"]):
            issues.append(f"Dòng {row}: chưa có quy trình cho cảng '{job['port']}'.")
    return issues


def _run_port_2(toolbar):
    try:
        port_2 = importlib.import_module("automation.port_2")
    except ModuleNotFoundError as error:
        if error.name != "automation.port_2":
            raise
        raise RuntimeError("Quy trình Cảng 2 chưa được cấu hình.") from error
    port_2.run(toolbar)


def _run_selected_jobs(jobs, toolbar):
    """Dispatch selected rows to workers in sheet order, grouped by port."""
    groups = {}
    for job in jobs:
        group = _port_group(job["port"])
        groups.setdefault(group, []).append(job)

    workers = {
        "HICT": lambda selected: hict.run(toolbar, selected),
        "NDV": lambda selected: ndv.run(toolbar, selected),
        "HATECO": lambda selected: hateco.run(toolbar, selected),
        "Cảng 2": lambda selected: _run_port_2(toolbar),
        "Cảng 3": lambda selected: port_3.run(toolbar),
    }
    ordered_ports = sorted(groups, key=lambda port: port == "HICT")
    for port in ordered_ports:
        if toolbar.stop_event.is_set():
            return
        workers[port](groups[port])


class SheetJobSelector:
    """Tkinter screen for connecting to a sheet and selecting job rows."""

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("PORT AUTOMATION - Google Sheets")
        self.root.minsize(800, 600)
        self.root.protocol("WM_DELETE_WINDOW", self.root.destroy)
        self.root.after_idle(lambda: self.root.state("zoomed"))
        self._configure_styles()

        self.spreadsheet_id = None
        self.jobs = []
        self.selected_rows = set()
        self.visible_jobs = []
        self.sheet_url = tk.StringVar(
            value=os.getenv("GOOGLE_SHEET_URL", DEFAULT_SHEET_URL)
        )
        self.month = tk.StringVar()
        self.port_filter = tk.StringVar(value="Tất cả")
        self.status_filter = tk.StringVar(value="Tất cả")
        self.search_date = tk.StringVar(value=_today_search_date())
        self.search_booking = tk.StringVar()
        self.search_container = tk.StringVar()
        self._build_interface()

    def _configure_styles(self):
        style = ttk.Style(self.root)
        if "clam" in style.theme_names():
            style.theme_use("clam")

        self.root.configure(bg="#F3F6F8")
        style.configure("App.TFrame", background="#F3F6F8")
        style.configure("Inner.TFrame", background="#FFFFFF")
        style.configure(
            "Card.TFrame",
            background="#FFFFFF",
            bordercolor="#E5EAEE",
            relief="solid",
            borderwidth=1,
        )
        style.configure(
            "Card.TLabel",
            background="#FFFFFF",
            foreground="#52616D",
            font=("Segoe UI", 10),
        )
        style.configure(
            "SectionTitle.TLabel",
            background="#FFFFFF",
            foreground="#263746",
            font=("Segoe UI", 12, "bold"),
        )
        style.configure(
            "TEntry",
            padding=8,
            fieldbackground="#FFFFFF",
            foreground="#263746",
            insertcolor="#159AA5",
            bordercolor="#D9E1E7",
        )
        style.configure(
            "TCombobox",
            padding=8,
            fieldbackground="#FFFFFF",
            background="#FFFFFF",
            foreground="#263746",
            arrowcolor="#607784",
            bordercolor="#C7D2D9",
            borderwidth=1,
            relief="flat",
        )
        style.map(
            "TCombobox",
            fieldbackground=[("readonly", "#FFFFFF"), ("focus", "#FFFFFF")],
            background=[("readonly", "#FFFFFF"), ("active", "#F5FAFB")],
            foreground=[("readonly", "#263746")],
        )
        style.configure(
            "TButton",
            padding=(15, 10),
            font=("Segoe UI", 9, "bold"),
            background="#F1F5F7",
            foreground="#415563",
            borderwidth=0,
        )
        style.map(
            "TButton",
            background=[("active", "#E6EEF1")],
            foreground=[("disabled", "#A9B4BB")],
        )
        style.configure(
            "Accent.TButton",
            background="#159AA5",
            foreground="#FFFFFF",
        )
        style.map(
            "Accent.TButton",
            background=[("active", "#10838D"), ("disabled", "#A9D7DB")],
            foreground=[("disabled", "#FFFFFF")],
        )
        style.configure(
            "Treeview",
            background="#FFFFFF",
            fieldbackground="#FFFFFF",
            foreground="#344955",
            rowheight=40,
            font=("Segoe UI", 10),
            bordercolor="#E5EAEE",
        )
        style.configure(
            "Treeview.Heading",
            background="#F7F9FA",
            foreground="#52616D",
            font=("Segoe UI", 9, "bold"),
            padding=(10, 12),
        )
        style.map("Treeview.Heading", background=[("active", "#EFF5F6")])
        for orientation in ("Vertical", "Horizontal"):
            style.configure(
                f"Slim.{orientation}.TScrollbar",
                width=7,
                arrowsize=8,
                background="#DCE5E9",
                troughcolor="#F3F6F8",
                bordercolor="#F3F6F8",
                arrowcolor="#71838D",
                relief="flat",
            )
            style.map(
                f"Slim.{orientation}.TScrollbar",
                background=[("active", "#C6D5DB"), ("pressed", "#B6C8CF")],
            )

    def _build_interface(self):
        root = self.root
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        content = ttk.Frame(root, style="App.TFrame", padding=(28, 20, 28, 20))
        content.grid(row=0, column=0, sticky="nsew")
        content.columnconfigure(0, weight=1)
        content.rowconfigure(2, weight=1)

        connection = ttk.Frame(content, style="Card.TFrame", padding=(20, 16))
        connection.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        connection.columnconfigure(0, weight=1)
        ttk.Label(
            connection, text="Danh sách công việc", style="SectionTitle.TLabel"
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 10))
        ttk.Label(
            connection,
            text="Kết nối Google Sheets để tải dữ liệu container",
            style="Card.TLabel",
        ).grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 10))
        url_field = RoundedInput(connection, self.sheet_url)
        url_field.grid(row=2, column=0, sticky="ew", padx=(0, 10))
        ttk.Button(
            connection, text="Kết nối Sheet", style="Accent.TButton", command=self.connect
        ).grid(row=2, column=1, sticky="e")

        controls = ttk.Frame(content, style="Card.TFrame", padding=(20, 14))
        controls.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(3, weight=1)
        ttk.Label(controls, text="Tab Sheet", style="Card.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        self.month_combo = ttk.Combobox(
            controls,
            textvariable=self.month,
            state="readonly",
            width=16,
            style="TCombobox",
        )
        self.month_combo.grid(row=0, column=1, sticky="ew", padx=(8, 20))
        self.month_combo.bind("<<ComboboxSelected>>", self.load_month)
        ttk.Label(controls, text="Lọc cảng", style="Card.TLabel").grid(
            row=0, column=2, sticky="w"
        )
        self.port_combo = ttk.Combobox(
            controls,
            textvariable=self.port_filter,
            state="readonly",
            values=PORT_FILTERS,
            width=16,
            style="TCombobox",
        )
        self.port_combo.grid(row=0, column=3, sticky="ew", padx=(8, 0))
        self.port_combo.bind("<<ComboboxSelected>>", self._render_jobs)

        search = ttk.Frame(content, style="Card.TFrame", padding=(20, 16))
        search.grid(row=2, column=0, sticky="nsew")
        search.columnconfigure(0, weight=1)
        search.rowconfigure(2, weight=1)
        search_header = ttk.Frame(search, style="Inner.TFrame")
        search_header.grid(row=0, column=0, columnspan=5, sticky="ew", pady=(0, 10))
        search_header.columnconfigure(0, weight=1)
        ttk.Label(
            search_header, text="Dữ liệu container", style="SectionTitle.TLabel"
        ).grid(row=0, column=0, sticky="w")
        self.count_label = ttk.Label(
            search_header, text="Chưa tải dữ liệu", style="Card.TLabel"
        )
        self.count_label.grid(row=0, column=1, sticky="e", padx=(12, 0))
        ttk.Button(
            search_header,
            text="Chạy dòng đã chọn",
            style="Accent.TButton",
            command=self.start,
        ).grid(row=0, column=2, sticky="e", padx=(16, 0))
        filters = ttk.Frame(search, style="Inner.TFrame")
        filters.grid(row=1, column=0, columnspan=5, sticky="w", pady=(4, 0))
        ttk.Label(filters, text="Ngày", style="Card.TLabel").grid(
            row=0, column=0, sticky="w"
        )
        date_field = RoundedInput(filters, self.search_date, canvas_width=140)
        self.date_entry = date_field.entry
        date_field.grid(row=0, column=1, sticky="ew", padx=(8, 18))
        self.date_entry.bind("<Return>", self._render_jobs)
        ttk.Label(filters, text="Số Booking", style="Card.TLabel").grid(
            row=0, column=2, sticky="w"
        )
        booking_field = RoundedInput(filters, self.search_booking, canvas_width=150)
        self.booking_entry = booking_field.entry
        booking_field.grid(row=0, column=3, sticky="ew", padx=(8, 18))
        self.booking_entry.bind("<Return>", self._render_jobs)
        ttk.Label(filters, text="Container", style="Card.TLabel").grid(
            row=0, column=4, sticky="w"
        )
        container_field = RoundedInput(filters, self.search_container, canvas_width=150)
        self.container_entry = container_field.entry
        container_field.grid(row=0, column=5, sticky="ew", padx=(8, 0))
        self.container_entry.bind("<Return>", self._render_jobs)
        ttk.Label(filters, text="Trạng thái", style="Card.TLabel").grid(
            row=0, column=6, sticky="w", padx=(18, 0)
        )
        self.status_combo = ttk.Combobox(
            filters,
            textvariable=self.status_filter,
            state="readonly",
            values=STATUS_FILTERS,
            width=16,
            style="TCombobox",
        )
        self.status_combo.grid(row=0, column=7, sticky="ew", padx=(8, 0))
        self.status_combo.bind("<<ComboboxSelected>>", self._render_jobs)
        self.search_date.trace_add("write", lambda *_args: self._render_jobs())
        self.search_booking.trace_add("write", lambda *_args: self._render_jobs())
        self.search_container.trace_add("write", lambda *_args: self._render_jobs())

        columns = (
            "selected", "date", "mst", "customer", "booking", "container",
            "port_transship", "port_to", "ship_name", "voyage", "vgm",
            "port", "status",
        )
        self.tree = ttk.Treeview(
            search, columns=columns, show="headings", selectmode="none"
        )
        headings = {
            "selected": "Chọn",
            "date": "Ngày",
            "mst": "MST",
            "customer": "Khách",
            "booking": "Booking",
            "container": "Container",
            "port_transship": "Port transship",
            "port_to": "Port to",
            "ship_name": "Tên tàu",
            "voyage": "Chuyến tàu",
            "vgm": "VGM",
            "port": "Cảng ePort",
            "status": "Trạng thái",
        }
        widths = {
            "selected": 58, "date": 110, "mst": 120, "customer": 180,
            "booking": 160, "container": 160, "port_transship": 150,
            "port_to": 150, "ship_name": 180, "voyage": 120,
            "vgm": 100, "port": 145, "status": 120,
        }
        for column in columns:
            self.tree.heading(column, text=headings[column])
            self.tree.column(
                column,
                width=widths[column],
                minwidth=50,
                stretch=(column == "status"),
                anchor="center" if column in ("selected", "date", "port") else "w",
            )
        self.tree.grid(row=2, column=0, columnspan=4, sticky="nsew", pady=(12, 0))
        scrollbar = ttk.Scrollbar(
            search,
            orient="vertical",
            command=self.tree.yview,
            style="Slim.Vertical.TScrollbar",
        )
        scrollbar.grid(row=2, column=4, sticky="ns", pady=(12, 0))
        self.tree.configure(yscrollcommand=scrollbar.set)
        horizontal = ttk.Scrollbar(
            search,
            orient="horizontal",
            command=self.tree.xview,
            style="Slim.Horizontal.TScrollbar",
        )
        horizontal.grid(row=3, column=0, columnspan=4, sticky="ew", pady=(6, 0))
        self.tree.configure(xscrollcommand=horizontal.set)
        self.tree.tag_configure("even", background="#FFFFFF")
        self.tree.tag_configure("odd", background="#FBFCFD")
        self.tree.tag_configure("checked", background="#E7F5F6", foreground="#137E87")
        self.tree.bind("<Button-1>", self._toggle_row)

    def connect(self):
        url = self.sheet_url.get().strip() or DEFAULT_SHEET_URL
        self.spreadsheet_id = None
        self.month_combo["values"] = ()
        self.month.set("")
        self.jobs = []
        self.selected_rows.clear()
        self._render_jobs()
        try:
            spreadsheet_id, titles = list_month_sheets(url)
        except Exception as exc:
            messagebox.showerror("Không thể kết nối Google Sheets", str(exc), parent=self.root)
            return
        if not titles:
            messagebox.showerror(
                "Không tìm thấy Sheet",
                "Spreadsheet không có tab nào.",
                parent=self.root,
            )
            return
        self.spreadsheet_id = spreadsheet_id
        self.month_combo["values"] = titles
        self.month.set(titles[0])
        self.jobs = []
        self.selected_rows.clear()
        self._render_jobs()
        self.load_month()

    def load_month(self, _event=None):
        if not self.spreadsheet_id or not self.month.get():
            return
        self.jobs = []
        self.selected_rows.clear()
        self._render_jobs()
        try:
            self.jobs = read_month_jobs(self.spreadsheet_id, self.month.get())
        except Exception as exc:
            messagebox.showerror("Không thể đọc Sheet", str(exc), parent=self.root)
            return
        self._render_jobs()

    def _render_jobs(self, _event=None):
        if not hasattr(self, "tree"):
            return
        for item in self.tree.get_children():
            self.tree.delete(item)
        selected_port = self.port_filter.get()
        selected_status = self.status_filter.get()
        date_query = self.search_date.get()
        booking_query = self.search_booking.get().strip().casefold()
        container_query = self.search_container.get().strip().casefold()
        self.visible_jobs = [
            job for job in self.jobs
            if selected_port == "Tất cả" or _port_group(job.get("port")) == selected_port
            if _matches_status(job.get("status"), selected_status)
            if _matches_date(job.get("date"), date_query)
            if booking_query in str(job.get("booking") or "").casefold()
            if container_query in str(job.get("container") or "").casefold()
        ]
        for index, job in enumerate(self.visible_jobs):
            row_key = job.get("row_number", index)
            checked = row_key in self.selected_rows
            tags = ["even" if index % 2 == 0 else "odd"]
            if checked:
                tags.append("checked")
            self.tree.insert(
                "", "end", iid=str(index),
                values=(
                    "[x]" if checked else "[ ]",
                    job.get("date", ""),
                    job.get("mst", ""),
                    job.get("customer", ""),
                    job.get("booking", ""),
                    job.get("container", ""),
                    job.get("port_transship", ""),
                    job.get("port_to", ""),
                    job.get("ship_name", ""),
                    job.get("voyage", ""),
                    job.get("vgm", ""),
                    job.get("port", ""),
                    job.get("status", ""),
                ),
                tags=tuple(tags),
            )
        self.count_label.configure(
            text=(
                f"Hiển thị {len(self.visible_jobs)} / {len(self.jobs)} dòng"
                f"    •    Đã chọn {len(self.selected_rows)} dòng"
            )
        )

    def _toggle_row(self, event):
        if self.tree.identify("region", event.x, event.y) != "cell":
            return
        if self.tree.identify_column(event.x) != "#1":
            return
        item = self.tree.identify_row(event.y)
        if not item:
            return
        job = self.visible_jobs[int(item)]
        row_key = job.get("row_number", int(item))
        if row_key in self.selected_rows:
            self.selected_rows.remove(row_key)
        else:
            self.selected_rows.add(row_key)
        self._render_jobs()

    def start(self):
        selected = [
            job for job in self.jobs
            if job.get("row_number") in self.selected_rows
        ]
        if not selected:
            messagebox.showwarning("Chưa chọn công việc", "Hãy tích chọn ít nhất một dòng.", parent=self.root)
            return
        issues = validate_jobs(selected)
        if issues:
            messagebox.showerror(
                "Dữ liệu chưa hợp lệ", "\n".join(issues), parent=self.root
            )
            return
        self.selected_rows.clear()
        self._render_jobs()
        self.root.withdraw()
        try:
            FloatingToolbar(
                worker_function=lambda toolbar: _run_selected_jobs(selected, toolbar)
            ).run()
        finally:
            if self.root.winfo_exists():
                self.root.deiconify()
                self.root.state("zoomed")
                self.root.lift()

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    SheetJobSelector().run()
