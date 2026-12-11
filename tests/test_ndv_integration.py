import unittest
from unittest.mock import Mock

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from automation.NDV import (
    build_booking_data,
    build_job_data,
    select_option_by_value_or_label,
)


class NDVSheetMappingTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "ship_name": "SHIP-NAME",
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


if __name__ == "__main__":
    unittest.main()
