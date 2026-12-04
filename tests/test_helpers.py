import unittest
from unittest.mock import Mock

from common.constants import SELECT_SEARCH_DELAY
from common.helpers import (
    fill_if_empty,
    kilograms_to_tons,
    select_if_empty,
    select_port_if_needed,
)


class AutomationFieldHelperTests(unittest.TestCase):
    def test_fill_if_empty_preserves_existing_value(self):
        locator = Mock()
        locator.input_value.return_value = "already filled"

        changed = fill_if_empty(locator, "new value")

        self.assertFalse(changed)
        locator.fill.assert_not_called()

    def test_select_if_empty_waits_for_search_results(self):
        page = Mock()
        combo = Mock()
        combo.input_value.return_value = ""
        dropdown_item = Mock()
        results = Mock()
        results.first = dropdown_item
        page.locator.side_effect = [Mock(get_by_role=Mock(return_value=combo)), results]

        changed = select_if_empty(page, "#slxVessel", "Ship name")

        self.assertTrue(changed)
        combo.fill.assert_called_once_with("Ship name")
        page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)
        dropdown_item.click.assert_called_once_with()

    def test_port_selection_skips_existing_port_name(self):
        page = Mock()
        field = Mock()
        field.input_value.return_value = "Los Angeles"
        page.locator.return_value = field

        changed = select_port_if_needed(page, "#slxPortTo", "Destination")

        self.assertFalse(changed)
        field.fill.assert_not_called()
        page.wait_for_timeout.assert_not_called()

    def test_port_selection_clears_non_letter_value_before_search(self):
        page = Mock()
        field = Mock()
        field.input_value.return_value = "12345"
        dropdown_item = Mock()
        results = Mock()
        results.first = dropdown_item
        page.locator.side_effect = [field, results]

        changed = select_port_if_needed(page, "#slxPortTo", "Destination")

        self.assertTrue(changed)
        self.assertEqual(field.fill.call_args_list[0].args, ("",))
        self.assertEqual(field.fill.call_args_list[1].args, ("Destination",))
        page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)

    def test_port_selection_waits_for_search_results(self):
        page = Mock()
        field = Mock()
        field.input_value.return_value = ""
        dropdown_item = Mock()
        results = Mock()
        results.first = dropdown_item
        page.locator.side_effect = [field, results]

        changed = select_port_if_needed(page, "#slxPortFrom", "Origin")

        self.assertTrue(changed)
        field.fill.assert_called_once_with("Origin")
        page.wait_for_timeout.assert_called_once_with(SELECT_SEARCH_DELAY)
        dropdown_item.click.assert_called_once_with()

    def test_converts_vgm_kilograms_to_tonnes(self):
        self.assertEqual(kilograms_to_tons(10100), "10.1")
        self.assertEqual(kilograms_to_tons(9100), "9.1")
        self.assertEqual(kilograms_to_tons(8300), "8.3")

    def test_rejects_non_numeric_vgm(self):
        with self.assertRaises(ValueError):
            kilograms_to_tons("not a number")


if __name__ == "__main__":
    unittest.main()
