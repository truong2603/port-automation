import unittest
from unittest.mock import Mock, patch

from playwright.sync_api import Error as PlaywrightError

from automation.vipGreen import (
    OPTION_SELECT_TIMEOUT,
    build_booking_data,
    build_job_data,
    select_option_or_manual,
)


class VIPGreenSheetMappingTests(unittest.TestCase):
    def setUp(self):
        self.job = {
            "mst": "0201816006",
            "ship_name": "EVER CONFORM",
            "voyage": "0183-093N",
            "vessel": "EMC",
            "booking": "236600935498",
            "commodity": "CERAMIC TILES",
            "container": "MSNU5124597",
            "seal": "FX50486651",
            "vgm": "9000",
            "type_cont": "20",
            "port_to": "TAIPEI",
        }

    def test_maps_selected_sheet_job_fields_to_vip_green_data(self):
        data = build_job_data(self.job)

        self.assertEqual(data["customer_id"], "0201816006")
        self.assertEqual(data["phone"], "0866070919")
        self.assertEqual(data["vessel"], "EVER CONFORM")
        self.assertEqual(data["voyage"], "0183-093N")
        self.assertEqual(data["operation_code"], "EMC")
        self.assertEqual(data["terminal"], "TAIPEI")
        self.assertEqual(data["booking"], "236600935498")
        self.assertEqual(data["commodity"], "CERAMIC TILES")
        self.assertEqual(data["containers"], [{
            "container": "MSNU5124597",
            "seal": "FX50486651",
            "weight": "9000",
            "container_type": "20GP",
        }])

    def test_groups_containers_with_the_same_booking_fields(self):
        second = dict(
            self.job,
            container="MSNU5124598",
            seal="FX50486652",
        )

        groups = build_booking_data([self.job, second])

        self.assertEqual(len(groups), 1)
        self.assertEqual(
            [container["container"] for container in groups[0]["containers"]],
            ["MSNU5124597", "MSNU5124598"],
        )

    def test_separates_different_bookings(self):
        second = dict(
            self.job,
            booking="BOOKING-2",
            container="MSNU5124598",
        )

        groups = build_booking_data([self.job, second])

        self.assertEqual(len(groups), 2)

    def test_requires_environment_credentials(self):
        with patch.dict(
            "os.environ",
            {"VIPGREEN_USERNAME": "user@example.com", "VIPGREEN_PASSWORD": ""},
            clear=True,
        ):
            from automation.vipGreen import get_login_credentials

            with self.assertRaisesRegex(ValueError, "VIPGREEN_PASSWORD"):
                get_login_credentials()


class VIPGreenOptionSelectionTests(unittest.TestCase):
    @patch("builtins.print")
    def test_selects_configured_carrier_value_case_insensitively(self, _print_mock):
        page = Mock()
        field = page.locator.return_value

        select_option_or_manual(
            page,
            "#OprID",
            "  MSK ",
            {"msk": {"value": "MAE"}},
            "CARRIER_OPTIONS",
            "hãng tàu",
            Mock(),
        )

        field.select_option.assert_called_once_with(
            "MAE",
            timeout=OPTION_SELECT_TIMEOUT,
        )

    @patch("automation.vipGreen.wait_for_user")
    @patch("builtins.print")
    def test_waits_for_manual_choice_and_prints_config_line(
        self, print_mock, wait_for_user_mock
    ):
        page = Mock()
        page.is_closed.return_value = False
        field = Mock()
        field.select_option.side_effect = PlaywrightError("option not found")
        field.locator.return_value.get_attribute.return_value = "TPE"
        toolbar = Mock()

        select_option_or_manual(
            page,
            field,
            "Taipei",
            {},
            "TERMINAL_OPTIONS",
            "cảng tiếp",
            toolbar,
        )

        wait_for_user_mock.assert_called_once_with(
            toolbar,
            "Không thể tự chọn cảng tiếp 'Taipei'. "
            "Hãy chọn thủ công trên VIP Green, sau đó nhấn PLAY một lần "
            "để tự động nhập các trường tiếp theo.",
        )
        print_mock.assert_any_call(
            "Không tự chọn được cảng tiếp. "
            "Hãy chọn trên trình duyệt và nhấn PLAY; chương trình sẽ tiếp tục."
        )
        print_mock.assert_any_call(
            "Thêm vào TERMINAL_OPTIONS: 'taipei': {'value': 'TPE'},"
        )
        print_mock.assert_any_call(
            "Đã chọn thủ công cảng tiếp; tiếp tục tự động."
        )


if __name__ == "__main__":
    unittest.main()
