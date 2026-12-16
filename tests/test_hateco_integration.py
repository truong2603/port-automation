import unittest
from unittest.mock import Mock, patch

from automation.hateco import (
    build_booking_data,
    build_job_data,
    add_container,
    choose_dropdown,
    select_vessel,
    select_voyage,
    port_option_pattern,
    port_search_term,
    shipping_line_option_pattern,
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

    def test_matches_configured_carrier_labels_exactly(self):
        for code, label in (
            ("emc", "EMC : EVER GREEN"),
            ("msk", "MAE : MAERSK LINE"),
            ("hpl", "HLC : Hapag Lloyd"),
        ):
            with self.subTest(code=code):
                pattern = shipping_line_option_pattern(code)

                self.assertRegex(label, pattern)
                self.assertNotRegex(f"{label} EXTRA", pattern)

    def test_uses_abbreviation_matching_for_unconfigured_carrier(self):
        pattern = shipping_line_option_pattern("abc")

        self.assertRegex("ABC : Example Carrier", pattern)

    @patch("automation.hateco.wait_for_user")
    @patch("automation.hateco.choose_dropdown")
    @patch("automation.hateco.fill_field")
    def test_container_form_selects_sheet_carrier_by_configured_label(
        self, fill_field_mock, choose_dropdown_mock, wait_for_user_mock
    ):
        page = Mock()
        data = {
            "booking": "BOOKING-1",
            "shipping_line": "HPL",
            "port_of_discharge": "Los Angeles",
            "final_port": "Los Angeles",
            "containers": [{"number": "CONT-1"}],
        }
        container = {
            "number": "CONT-1",
            "commodity": "Cargo",
            "weight": "1000",
            "container_type": "40HC",
            "seal": "SEAL-1",
        }

        with patch("builtins.print"):
            add_container(page, data, container, 1, Mock())

        carrier_choice = choose_dropdown_mock.call_args_list[0].args
        self.assertEqual(carrier_choice[1], "#rc_select_0")
        self.assertEqual(carrier_choice[2], "hlc")
        self.assertRegex("HLC : Hapag Lloyd", carrier_choice[3])
        wait_for_user_mock.assert_called_once()


class HATECOPortOptionTests(unittest.TestCase):
    def test_keeps_existing_search_and_matching_for_unconfigured_ports(self):
        self.assertEqual(port_search_term("Los Angeles"), "Los")
        self.assertRegex("USLAX : Los Angeles", port_option_pattern("Los Angeles"))

    def test_uses_configured_search_and_exact_label(self):
        configured_ports = {
            "sheet name": {
                "search": "CODE",
                "label": "CODE : Actual Port",
            },
        }

        with patch("automation.hateco.PORT_OPTIONS", configured_ports):
            self.assertEqual(port_search_term(" SHEET NAME "), "CODE")
            pattern = port_option_pattern("Sheet Name")

        self.assertRegex("CODE : Actual Port", pattern)
        self.assertNotRegex("CODE : Actual Port EXTRA", pattern)

    @patch("automation.hateco.wait_for_user")
    @patch("automation.hateco.choose_dropdown")
    @patch("automation.hateco.fill_field")
    def test_container_form_uses_port_aliases_for_pod_and_final_port(
        self, fill_field_mock, choose_dropdown_mock, wait_for_user_mock
    ):
        page = Mock()
        data = {
            "booking": "BOOKING-1",
            "shipping_line": "HPL",
            "port_of_discharge": "Sheet POD",
            "final_port": "Sheet FPOD",
            "containers": [{"number": "CONT-1"}],
        }
        container = {
            "number": "CONT-1",
            "commodity": "Cargo",
            "weight": "1000",
            "container_type": "40HC",
            "seal": "SEAL-1",
        }
        configured_ports = {
            "sheet pod": {"search": "POD", "label": "POD1 : Real POD"},
            "sheet fpod": {"search": "FPOD", "label": "FPOD1 : Real FPOD"},
        }

        with patch("automation.hateco.PORT_OPTIONS", configured_ports), patch(
            "builtins.print"
        ):
            add_container(page, data, container, 1, Mock())

        pod_call = choose_dropdown_mock.call_args_list[1]
        self.assertEqual(pod_call.args[1:3], ("#rc_select_3", "POD"))
        self.assertRegex("POD1 : Real POD", pod_call.args[3])
        self.assertEqual(pod_call.kwargs["manual_port_name"], "Sheet POD")
        fpod_call = choose_dropdown_mock.call_args_list[2]
        self.assertEqual(fpod_call.args[1:3], ("#rc_select_4", "FPOD"))
        self.assertRegex("FPOD1 : Real FPOD", fpod_call.args[3])
        self.assertEqual(fpod_call.kwargs["result_index"], 2)
        self.assertEqual(fpod_call.kwargs["manual_port_name"], "Sheet FPOD")

    @patch("automation.hateco.wait_for_user")
    @patch("builtins.print")
    def test_prints_copyable_port_option_after_manual_selection(
        self, print_mock, wait_for_user_mock
    ):
        page = Mock()
        search = Mock()
        select = Mock()
        selection_item = Mock()
        options = Mock()
        page.locator.return_value = search
        search.locator.return_value = select
        select.locator.return_value = selection_item
        selection_item.count.return_value = 1
        selection_item.inner_text.return_value = "CODE : Actual Port"
        page.get_by_text.return_value = options
        options.count.return_value = 0

        choose_dropdown(
            page,
            "#rc_select_3",
            "CODE",
            port_option_pattern("Sheet Port"),
            toolbar=Mock(),
            manual_port_name="Sheet Port",
        )

        output = "\n".join(str(call.args[0]) for call in print_mock.call_args_list)
        self.assertIn(
            "'Sheet Port': {'search': 'CODE', 'label': 'CODE : Actual Port'},",
            output,
        )
        wait_for_user_mock.assert_called_once()


class HATECOSelectVoyageTests(unittest.TestCase):
    def setUp(self):
        self.page = Mock()
        self.rows = Mock()
        self.page.get_by_role.return_value = self.rows
        self.row = Mock()
        self.rows.count.return_value = 1
        self.rows.nth.return_value = self.row
        self.row.is_visible.return_value = True
        self.cells = Mock()
        self.cells.count.return_value = 0
        self.row.get_by_role.return_value = self.cells

    def test_selects_unique_exact_visible_voyage(self):
        cell = Mock()
        cell.is_visible.return_value = True
        self.cells.count.return_value = 1
        self.cells.nth.return_value = cell

        selected, reason = select_voyage(self.page, "651S")

        self.assertTrue(selected)
        self.assertEqual(reason, "")
        self.page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)
        self.page.get_by_role.assert_called_once_with("row")
        self.row.get_by_role.assert_called_once_with(
            "gridcell", name="651S", exact=True
        )
        cell.dblclick.assert_called_once_with(timeout=TIMEOUT)

    def test_selects_duplicate_voyage_cells_in_a_single_row(self):
        cells = [Mock(), Mock()]
        for cell in cells:
            cell.is_visible.return_value = True
        self.cells.count.return_value = len(cells)
        self.cells.nth.side_effect = cells

        selected, reason = select_voyage(self.page, "651S")

        self.assertTrue(selected)
        self.assertEqual(reason, "")
        cells[0].dblclick.assert_called_once_with(timeout=TIMEOUT)
        cells[1].dblclick.assert_not_called()

    def test_does_not_select_when_voyage_matches_multiple_rows(self):
        cells = [Mock(), Mock()]
        for cell in cells:
            cell.is_visible.return_value = True
        rows = [Mock(), Mock()]
        for row, cell in zip(rows, cells):
            row.is_visible.return_value = True
            matching_cells = Mock()
            matching_cells.count.return_value = 1
            matching_cells.nth.return_value = cell
            row.get_by_role.return_value = matching_cells
        self.rows.count.return_value = len(rows)
        self.rows.nth.side_effect = rows

        selected, reason = select_voyage(self.page, "651S")

        self.assertFalse(selected)
        self.assertIn("nhiều dòng dữ liệu", reason)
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

    @patch("automation.hateco.wait_for_user")
    @patch("automation.hateco.fill_field")
    @patch("automation.hateco.select_voyage", return_value=(True, ""))
    def test_searches_sheet_vessel_before_selecting_sheet_voyage(
        self, select_voyage_mock, fill_field_mock, wait_for_user_mock
    ):
        toolbar = Mock()
        data = {"vessel_search": "ARCHIPELAGO", "voyage": "651S"}

        with patch("builtins.print"):
            select_vessel(self.page, data, toolbar)

        self.assertEqual(fill_field_mock.call_args.args[2], "ARCHIPELAGO")
        select_voyage_mock.assert_called_once_with(self.page, "651S")
        wait_for_user_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
