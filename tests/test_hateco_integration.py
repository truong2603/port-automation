import unittest
from unittest.mock import Mock, patch

from automation.hateco import (
    build_booking_data,
    build_job_data,
    select_vessel,
    select_voyage,
    shipping_line_search_term,
)
from common.constants import SELECT_SEARCH_DELAY, TIMEOUT


class HATECOSheetMappingTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "ship_name": "CMA CGM ANDROMEDA",
            "voyage": "PRA1K0E19",
            "customer": "Công ty Phúc Mậu",
            "shipper_represent": "Người đại diện từ Sheet",
            "shipper_tel": "0900000000",
            "vessel": "EMC",
            "booking": "237600760173",
            "port_transship": "Los Angeles",
            "port_to": "Los Angeles",
            "container": "EMCU0037286",
            "seal": "EMCHHT7275",
            "type_cont": "40HC",
            "commodity": "FOOTWEARS",
            "vgm": "9000",
            "mst": "1001131977",
        }

    def test_maps_selected_sheet_job_fields_to_hateco_data(self):
        data = build_job_data(self.job)

        self.assertEqual(data["vessel_search"], "CMA CGM ANDROMEDA")
        self.assertEqual(data["voyage"], "PRA1K0E19")
        self.assertEqual(data["shipper_name"], "Cong ty Phuc Mau")
        self.assertEqual(data["shipper_represent"], "Người đại diện từ Sheet")
        self.assertEqual(data["shipper_tel"], "0900000000")
        self.assertEqual(data["booking"], "237600760173")
        self.assertEqual(data["shipping_line"], "EMC")
        self.assertEqual(data["port_of_discharge"], "Los Angeles")
        self.assertEqual(data["final_port"], "Los Angeles")
        self.assertEqual(data["tax_code"], "1001131977")
        self.assertEqual(data["containers"], [{
            "number": "EMCU0037286",
            "container_type": "40HC",
            "commodity": "FOOTWEARS",
            "weight": "9000",
            "seal": "EMCHHT7275",
        }])

    def test_does_not_fill_missing_sheet_values_with_sample_data(self):
        data = build_job_data({})

        self.assertEqual(data["vessel_search"], "")
        self.assertEqual(data["voyage"], "")
        self.assertEqual(data["shipper_name"], "")
        self.assertEqual(data["shipper_represent"], "")
        self.assertEqual(data["shipper_tel"], "")
        self.assertEqual(data["booking"], "")
        self.assertEqual(data["shipping_line"], "")
        self.assertEqual(data["port_of_discharge"], "")
        self.assertEqual(data["final_port"], "")
        self.assertEqual(data["tax_code"], "")
        self.assertEqual(data["containers"], [{
            "number": "",
            "container_type": "",
            "commodity": "",
            "weight": "",
            "seal": "",
        }])

    def test_keeps_same_booking_containers_together(self):
        second = dict(self.job, container="EMCU0151220", seal="EMCHHT6365")

        groups = build_booking_data([self.job, second])

        self.assertEqual(len(groups), 1)
        self.assertEqual(
            [container["number"] for container in groups[0]["containers"]],
            ["EMCU0037286", "EMCU0151220"],
        )

    def test_separates_different_bookings(self):
        second = dict(self.job, booking="BOOKING-2", container="EMCU0151220")

        groups = build_booking_data([self.job, second])

        self.assertEqual(len(groups), 2)


class HATECOShippingLineSearchTests(unittest.TestCase):
    def test_uses_configured_alias_for_msk(self):
        self.assertEqual(shipping_line_search_term("msk"), "mae")
        self.assertEqual(shipping_line_search_term(" MSK "), "mae")

    def test_uses_original_code_when_no_alias_is_configured(self):
        self.assertEqual(shipping_line_search_term("emc"), "emc")


class HATECOSelectVoyageTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.cells = Mock()
        self.page.get_by_role.return_value = self.cells

    def test_selects_unique_exact_visible_voyage(self):
        cell = Mock()
        cell.is_visible.return_value = True
        self.cells.count.return_value = 1
        self.cells.nth.return_value = cell

        selected, reason = select_voyage(self.page, "651S")

        self.assertTrue(selected)
        self.assertEqual(reason, "")
        self.page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)
        self.page.get_by_role.assert_called_once_with(
            "gridcell", name="651S", exact=True
        )
        cell.dblclick.assert_called_once_with(timeout=TIMEOUT)

    def test_does_not_select_when_voyage_is_ambiguous(self):
        cells = [Mock(), Mock()]
        for cell in cells:
            cell.is_visible.return_value = True
        self.cells.count.return_value = len(cells)
        self.cells.nth.side_effect = cells

        selected, reason = select_voyage(self.page, "651S")

        self.assertFalse(selected)
        self.assertIn("nhiều kết quả", reason)
        for cell in cells:
            cell.dblclick.assert_not_called()

    def test_falls_back_to_manual_selection_when_no_exact_match_exists(self):
        self.cells.count.return_value = 0

        selected, reason = select_voyage(self.page, "651S")

        self.assertFalse(selected)
        self.assertIn("không tìm thấy", reason)

    @patch("automation.hateco.wait_for_user")
    @patch("automation.hateco.fill_field")
    @patch(
        "automation.hateco.select_voyage",
        return_value=(False, "không tìm thấy số chuyến"),
    )
    def test_requests_manual_selection_after_auto_selection_fails(
        self, select_voyage_mock, fill_field_mock, wait_for_user_mock
    ):
        toolbar = Mock()
        data = {"vessel_search": "ARCHIPELAGO", "voyage": "651S"}

        with patch("builtins.print"):
            select_vessel(self.page, data, toolbar)

        select_voyage_mock.assert_called_once_with(self.page, "651S")
        fill_field_mock.assert_called_once()
        wait_for_user_mock.assert_called_once()
        self.assertIn("số chuyến", wait_for_user_mock.call_args.args[1])
        self.assertIn("651S", wait_for_user_mock.call_args.args[1])


if __name__ == "__main__":
    unittest.main()
