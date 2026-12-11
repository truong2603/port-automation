import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import Mock, patch

from google.auth.exceptions import RefreshError

from common.google_sheet import (
    _authorized_service,
    _is_yellow_background,
    extract_spreadsheet_id,
    parse_sheet_values,
    read_month_jobs,
)


class GoogleSheetParsingTests(unittest.TestCase):
    def test_reads_requested_fields_from_columns_starting_at_row_12(self):
        jobs = parse_sheet_values([
            ["2026-12-03", "CUSTOMER-1", "", "0123456789", "", "ONE", "", "", "",
             "BOOK-1\nExtra note", "CONT-1", "SEAL-1", "40HC", "22000", "HICT",
             "DRIVER-1", "", "TRANSIT-PORT", "DESTINATION-PORT",
             "SHIP-NAME-1", "VOYAGE-1", "Ceramic tiles"],
        ])

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["row_number"], 12)
        self.assertEqual(jobs[0]["date"], "2026-12-03")
        self.assertEqual(jobs[0]["customer"], "CUSTOMER-1")
        self.assertEqual(jobs[0]["mst"], "0123456789")
        self.assertEqual(jobs[0]["vessel"], "ONE")
        self.assertEqual(jobs[0]["booking"], "BOOK-1")
        self.assertEqual(jobs[0]["container"], "CONT-1")
        self.assertEqual(jobs[0]["seal"], "SEAL-1")
        self.assertEqual(jobs[0]["type_cont"], "40HC")
        self.assertEqual(jobs[0]["iso"], "40HC")
        self.assertEqual(jobs[0]["vgm"], "22000")
        self.assertEqual(jobs[0]["eport"], "HICT")
        self.assertEqual(jobs[0]["port"], "HICT")
        self.assertEqual(jobs[0]["driver"], "DRIVER-1")
        self.assertEqual(jobs[0]["port_transship"], "TRANSIT-PORT")
        self.assertEqual(jobs[0]["port_to"], "DESTINATION-PORT")
        self.assertEqual(jobs[0]["ship_name"], "SHIP-NAME-1")
        self.assertEqual(jobs[0]["voyage"], "VOYAGE-1")
        self.assertEqual(jobs[0]["commodity"], "Ceramic tiles")
        self.assertEqual(jobs[0]["notes"], "Extra note")

    def test_skips_rows_without_booking_and_container(self):
        jobs = parse_sheet_values([
            ["", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
            ["", "", "", "", "", "", "", "", "", "BOOK-1", "CONT-1"],
        ])

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["row_number"], 13)

    def test_marks_yellow_rows_as_completed(self):
        jobs = parse_sheet_values(
            [
                ["", "", "", "", "", "", "", "", "", "", "CONT-1"],
                ["", "", "", "", "", "", "", "", "", "", "CONT-2"],
            ],
            completed_rows=[True, False],
        )

        self.assertEqual(jobs[0]["status"], "Hoàn thành")
        self.assertEqual(jobs[1]["status"], "")

    def test_detects_yellow_but_not_white_or_pink_backgrounds(self):
        self.assertTrue(_is_yellow_background({"red": 1, "green": 0.95, "blue": 0.8}))
        self.assertFalse(_is_yellow_background({"red": 1, "green": 1, "blue": 1}))
        self.assertFalse(_is_yellow_background({"red": 1, "green": 0.78, "blue": 0.81}))

    def test_reads_yellow_format_from_google_sheets(self):
        service = Mock()
        spreadsheet_api = service.spreadsheets.return_value
        formatted_row = [""] * 14
        formatted_row[10] = "CONT-1"
        formatted_row[13] = "10,100"
        spreadsheet_api.values.return_value.get.return_value.execute.return_value = {
            "values": [formatted_row]
        }
        cells = [{} for _ in range(14)]
        cells[0] = {
            "effectiveFormat": {
                "backgroundColor": {"red": 1, "green": 1, "blue": 0}
            }
        }
        cells[13] = {"effectiveValue": {"numberValue": 10100}}
        spreadsheet_api.get.return_value.execute.return_value = {
            "sheets": [{
                "data": [{
                    "rowData": [{"values": cells}]
                }]
            }]
        }
        with patch("common.google_sheet._authorized_service", return_value=service):
            jobs = read_month_jobs("sheet-id", "December")

        self.assertEqual(jobs[0]["status"], "Hoàn thành")
        self.assertEqual(jobs[0]["vgm"], "10100")
        self.assertEqual(
            spreadsheet_api.get.call_args.kwargs["ranges"],
            ["'December'!B12:V12"],
        )
        self.assertEqual(
            spreadsheet_api.values.return_value.get.call_args.kwargs["range"],
            "'December'!B12:W",
        )
        self.assertTrue(spreadsheet_api.get.call_args.kwargs["includeGridData"])

    def test_extracts_id_from_google_sheet_url_or_raw_id(self):
        self.assertEqual(
            extract_spreadsheet_id(
                "https://docs.google.com/spreadsheets/d/abc_123/edit#gid=0"
            ),
            "abc_123",
        )
        self.assertEqual(extract_spreadsheet_id("abc_123"), "abc_123")

    def test_replaces_revoked_refresh_token_by_starting_o_auth_again(self):
        with TemporaryDirectory() as temp_dir:
            token_path = Path(temp_dir) / "google_token.json"
            secrets_path = Path(temp_dir) / "credentials.json"
            token_path.write_text("{}", encoding="utf-8")
            secrets_path.write_text("{}", encoding="utf-8")

            stale_credentials = Mock(
                expired=True,
                refresh_token="revoked-token",
            )
            stale_credentials.refresh.side_effect = RefreshError(
                "Token has been expired or revoked"
            )

            new_credentials = Mock(valid=True)
            new_credentials.to_json.return_value = '{"token": "new"}'

            credentials_class = Mock()
            credentials_class.from_authorized_user_file.return_value = stale_credentials
            flow_instance = Mock()
            flow_instance.run_local_server.return_value = new_credentials
            flow_class = Mock()
            flow_class.from_client_secrets_file.return_value = flow_instance

            build = Mock()
            service = Mock()
            build.return_value = service

            with (
                patch("common.google_sheet._google_modules",
                      return_value=(Mock(), credentials_class, flow_class, build)),
                patch("common.google_sheet.get_token_path", return_value=token_path),
                patch("common.google_sheet.get_credentials_path",
                      return_value=secrets_path),
            ):
                result = _authorized_service()

            self.assertIs(result, service)
            self.assertFalse(token_path.read_text(encoding="utf-8") == "{}")
            stale_credentials.refresh.assert_called_once()
            flow_class.from_client_secrets_file.assert_called_once()
            flow_instance.run_local_server.assert_called_once_with(port=0)


if __name__ == "__main__":
    unittest.main()
