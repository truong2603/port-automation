import unittest

from common.google_sheet import extract_spreadsheet_id, parse_sheet_values


class GoogleSheetParsingTests(unittest.TestCase):
    def test_reads_requested_fields_from_columns_starting_at_row_12(self):
        jobs = parse_sheet_values([
            ["2026-12-03", "", "", "0123456789", "", "ONE", "", "", "",
             "BOOK-1\nExtra note", "CONT-1", "SEAL-1", "40HC", "22000", "HICT"],
        ])

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["row_number"], 12)
        self.assertEqual(jobs[0]["date"], "2026-12-03")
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
        self.assertEqual(jobs[0]["notes"], "Extra note")

    def test_skips_rows_without_booking_and_container(self):
        jobs = parse_sheet_values([
            ["", "", "", "", "", "", "", "", "", "", "", "", "", "", ""],
            ["", "", "", "", "", "", "", "", "", "BOOK-1", "CONT-1"],
        ])

        self.assertEqual(len(jobs), 1)
        self.assertEqual(jobs[0]["row_number"], 13)

    def test_extracts_id_from_google_sheet_url_or_raw_id(self):
        self.assertEqual(
            extract_spreadsheet_id(
                "https://docs.google.com/spreadsheets/d/abc_123/edit#gid=0"
            ),
            "abc_123",
        )
        self.assertEqual(extract_spreadsheet_id("abc_123"), "abc_123")


if __name__ == "__main__":
    unittest.main()
