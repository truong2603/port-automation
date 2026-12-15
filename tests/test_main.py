import unittest

from main import _matches_date, _port_group


class PortRoutingTests(unittest.TestCase):
    def test_recognizes_ndv_port_names(self):
        self.assertEqual(_port_group("NDV"), "NDV")
        self.assertEqual(_port_group("Cảng Nam Đình Vũ"), "NDV")
        self.assertEqual(_port_group("Nam Dinh Vu"), "NDV")

    def test_recognizes_hateco_port_names(self):
        self.assertEqual(_port_group("HATECO"), "HATECO")
        self.assertEqual(_port_group("Cảng HATECO"), "HATECO")


class DateSearchTests(unittest.TestCase):
    def test_matches_equivalent_sheet_date_formats(self):
        self.assertTrue(_matches_date("2026-12-03 00:00:00", "03/12/2026"))

    def test_matches_partial_date_and_empty_query(self):
        self.assertTrue(_matches_date("2026-12-03", "2026-12"))
        self.assertTrue(_matches_date("2026-12-03", ""))

    def test_rejects_a_different_date(self):
        self.assertFalse(_matches_date("2026-12-03", "2026-12-04"))


if __name__ == "__main__":
    unittest.main()
