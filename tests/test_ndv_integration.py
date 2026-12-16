import unittest
from unittest.mock import Mock

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from automation.NDV import (
    build_booking_data,
    build_job_data,
    resolve_port_option,
    select_voyage,
    select_option_by_value_or_label,
)
from common.constants import SELECT_SEARCH_DELAY, TIMEOUT


class NDVSheetMappingTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "ship_name": "SHIP-NAME",
            "voyage": "1134106",
            "vessel": "VESSEL",
            "booking": "BOOKING",
            "port_transship": "PORT",
            "container": "CONTAINER",
            "seal": "SEAL",
            "iso": "40HC",
            "vgm": "22000",
            "mst": "0123456789",
            "customer": "Công ty Đặng",
            "commodity": "Ceramic tiles",
        }

    def test_maps_selected_sheet_job_fields_and_40hc_iso_to_ndv_data(self):
        data = build_job_data(self.job)

        self.assertEqual(data["vessel_search"], "SHIP-NAME")
        self.assertEqual(data["voyage"], "1134106")
        self.assertEqual(data["shipper_name"], "Cong ty Dang")
        self.assertEqual(data["booking"], "BOOKING")
        self.assertEqual(data["operation_code"], "VESSEL")
        self.assertEqual(data["port_transship"], "PORT")
        self.assertEqual(data["containers"], [{
            "container": "CONTAINER",
            "seal": "SEAL",
            "iso_sizetype": "45G0|GP",
            "commodity": "Ceramic tiles",
            "mc_weight": "22000",
        }])
        self.assertEqual(data["tax_code"], "0123456789")

    def test_maps_ndv_iso_values_from_sheet_container_type(self):
        for sheet_type, expected_option in (
            ("20", "22G0|GP"),
            ("40", "42G0|GP"),
            ("40HC", "45G0|GP"),
        ):
            with self.subTest(sheet_type=sheet_type):
                data = build_job_data(dict(self.job, iso=sheet_type))

                self.assertEqual(
                    data["containers"][0]["iso_sizetype"],
                    expected_option,
                )

    def test_keeps_containers_with_the_same_booking_together(self):
        second_job = dict(self.job, container="CONTAINER-2", seal="SEAL-2")

        groups = build_booking_data([self.job, second_job])

        self.assertEqual(len(groups), 1)
        self.assertEqual(
            [container["container"] for container in groups[0]["containers"]],
            ["CONTAINER", "CONTAINER-2"],
        )

    def test_separates_different_bookings(self):
        second_job = dict(self.job, booking="BOOKING-2", container="CONTAINER-2")

        groups = build_booking_data([self.job, second_job])

        self.assertEqual(len(groups), 2)

    def test_separates_different_voyages_for_the_same_booking(self):
        second_job = dict(self.job, voyage="350S", container="CONTAINER-2")

        groups = build_booking_data([self.job, second_job])

        self.assertEqual(len(groups), 2)


class NDVSelectVoyageTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.dialog = Mock()
        self.page.get_by_role.return_value = self.dialog
        self.rows = Mock()
        self.dialog.get_by_role.return_value = self.rows
        self.row = Mock()
        self.row.is_visible.return_value = True
        self.rows.count.return_value = 1
        self.rows.nth.return_value = self.row
        self.cells = Mock()
        self.row.get_by_role.return_value = self.cells
        self.cells.count.return_value = 0

    def test_clicks_exact_voyage_cell_in_dialog(self):
        cell = Mock()
        cell.is_visible.return_value = True
        self.cells.count.return_value = 1
        self.cells.nth.return_value = cell

        selected, reason = select_voyage(self.page, "1134106")

        self.assertTrue(selected)
        self.assertEqual(reason, "")
        self.page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)
        self.page.get_by_role.assert_called_once_with(
            "dialog", name="Chọn tàu - Chuyến"
        )
        self.dialog.get_by_role.assert_called_once_with("row")
        self.row.get_by_role.assert_called_once_with(
            "cell", name="1134106", exact=True
        )
        cell.click.assert_called_once_with(timeout=TIMEOUT)

    def test_clicks_second_duplicate_cell_in_a_single_row(self):
        cells = [Mock(), Mock()]
        for cell in cells:
            cell.is_visible.return_value = True
        self.cells.count.return_value = 2
        self.cells.nth.side_effect = cells

        selected, reason = select_voyage(self.page, "1134106")

        self.assertTrue(selected)
        self.assertEqual(reason, "")
        cells[0].click.assert_not_called()
        cells[1].click.assert_called_once_with(timeout=TIMEOUT)

    def test_does_not_select_voyage_from_multiple_rows(self):
        rows = [Mock(), Mock()]
        cells = [Mock(), Mock()]
        for row, cell in zip(rows, cells):
            row.is_visible.return_value = True
            row_cells = Mock()
            row_cells.count.return_value = 1
            row_cells.nth.return_value = cell
            row.get_by_role.return_value = row_cells
        self.rows.count.return_value = 2
        self.rows.nth.side_effect = rows

        selected, reason = select_voyage(self.page, "1134106")

        self.assertFalse(selected)
        self.assertIn("nhiều dòng dữ liệu", reason)
        for cell in cells:
            cell.click.assert_not_called()

    def test_reports_missing_voyage(self):
        selected, reason = select_voyage(self.page, "")

        self.assertFalse(selected)
        self.assertIn("chưa có số chuyến", reason)
        self.page.wait_for_timeout.assert_not_called()


class NDVSelectOptionTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.select = Mock()
        self.option_locator = Mock()
        self.page.locator.return_value = self.select
        self.select.locator.return_value = self.option_locator

    def test_selects_using_sheet_value_matching_option_label(self):
        self.option_locator.evaluate_all.return_value = [
            {"value": "SGSIN", "label": "SGSIN : Singapore"},
        ]

        select_option_by_value_or_label(self.page, "#input_POD", "Singapore")

        self.select.select_option.assert_called_once_with(value="SGSIN")

    def test_selects_using_exact_option_value(self):
        self.option_locator.evaluate_all.return_value = [
            {"value": "SGSIN", "label": "SGSIN : Singapore"},
        ]

        select_option_by_value_or_label(self.page, "#input_POD", "SGSIN")

        self.select.select_option.assert_called_once_with(value="SGSIN")

    def test_reports_available_options_when_sheet_value_is_not_found(self):
        self.page.wait_for_function.side_effect = PlaywrightTimeoutError("timeout")
        self.option_locator.evaluate_all.return_value = [
            {"value": "SGSIN", "label": "Singapore"},
        ]

        with self.assertRaisesRegex(ValueError, "Unknown port.*SGSIN"):
            select_option_by_value_or_label(self.page, "#input_POD", "Unknown port")

    def test_resolves_manual_port_alias_case_insensitively(self):
        self.assertEqual(resolve_port_option(" LAEM CHABANG "), "THLCH")

    def test_keeps_unconfigured_port_names_unchanged(self):
        self.assertEqual(resolve_port_option("Singapore"), "Singapore")


if __name__ == "__main__":
    unittest.main()
