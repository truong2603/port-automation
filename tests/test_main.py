import unittest
from datetime import datetime

from main import (
    _matches_date,
    _matches_status,
    _port_group,
    _today_search_date,
)


class PortRoutingTests(unittest.TestCase):
    def test_recognizes_ndv_port_names(self):
        self.assertEqual(_port_group("NDV"), "NDV")
        self.assertEqual(_port_group("Cảng Nam Đình Vũ"), "NDV")
        self.assertEqual(_port_group("Nam Dinh Vu"), "NDV")

    def test_recognizes_hateco_port_names(self):
        self.assertEqual(_port_group("HATECO"), "HATECO")
        self.assertEqual(_port_group("Cảng HATECO"), "HATECO")


class DateSearchTests(unittest.TestCase):
    def test_default_search_date_uses_day_month_year_format(self):
        self.assertEqual(
            _today_search_date(datetime(2026, 12, 15, 14, 58)),
            "15/12/2026",
        )

    def test_matches_equivalent_sheet_date_formats(self):
        self.assertTrue(_matches_date("2026-12-03 00:00:00", "03/12/2026"))

    def test_matches_partial_date_and_empty_query(self):
        self.assertTrue(_matches_date("2026-12-03", "2026-12"))
        self.assertTrue(_matches_date("2026-12-03", ""))

    def test_rejects_a_different_date(self):
        self.assertFalse(_matches_date("2026-12-03", "2026-12-04"))


class StatusFilterTests(unittest.TestCase):
    def test_filters_completed_jobs(self):
        self.assertTrue(_matches_status("Hoàn thành", "Hoàn thành"))
        self.assertFalse(_matches_status("", "Hoàn thành"))

    def test_filters_incomplete_jobs(self):
        self.assertTrue(_matches_status("", "Chưa hoàn thành"))
        self.assertFalse(_matches_status("Hoàn thành", "Chưa hoàn thành"))

    def test_all_statuses(self):
        self.assertTrue(_matches_status("", "Tất cả"))
        self.assertTrue(_matches_status("Hoàn thành", "Tất cả"))


if __name__ == "__main__":
    unittest.main()
