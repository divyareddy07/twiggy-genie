
import unittest
from unittest.mock import patch

import agent.agent as genie


class TestAgentLogic(unittest.TestCase):

    def setUp(self):
        with patch("builtins.print"):
            genie.reset_preferences()

    def test_vague_request_needs_clarification(self):
        self.assertTrue(
            genie.needs_clarification("surprise me")
        )

    def test_clear_request_does_not_need_clarification(self):
        self.assertFalse(
            genie.needs_clarification("show veg dosa")
        )

    def test_clarifying_question_for_vague_request(self):
        with patch("builtins.print") as mock_print:
            genie.ask_clarifying_question("surprise me")

        output = " ".join(
            str(call.args[0])
            for call in mock_print.call_args_list
        ).lower()

        self.assertIn("what type of food", output)
        self.assertIn("south indian", output)
        self.assertIn("chinese", output)

    def test_clarifying_question_for_quantity(self):
        with patch("builtins.print") as mock_print:
            genie.ask_clarifying_question("make it two")

        output = " ".join(
            str(call.args[0])
            for call in mock_print.call_args_list
        ).lower()

        self.assertIn("which dish", output)
        self.assertIn("two portions", output)
        self.assertIn("dish id", output)

    def test_budget_without_currency_symbol(self):
        result = genie.understand_request("veg food under 300")
        self.assertEqual(result["budget"], 300)

    def test_budget_with_rupee_symbol(self):
        result = genie.understand_request("food under ₹250")
        self.assertEqual(result["budget"], 250)

    def test_multiple_allergies(self):
        result = genie.understand_request(
            "I am allergic to peanuts and gluten"
        )
        self.assertIn("peanut", result["allergens"])
        self.assertIn("gluten", result["allergens"])

    def test_peanut_conflict_detected(self):
        result = genie.detect_allergy_conflict(
            "I want peanut noodles",
            {"allergens": ["peanut"]}
        )
        self.assertEqual(result, "peanut")

    def test_allergy_conflict_for_eggs(self):
        result = genie.detect_allergy_conflict(
            "I want egg fried rice",
            {"allergens": ["egg"]}
        )
        self.assertEqual(result, "egg")

    def test_safe_dish_has_no_conflict(self):
        result = genie.detect_allergy_conflict(
            "I want masala dosa",
            {"allergens": ["peanut"]}
        )
        self.assertIsNone(result)

    def test_budget_update_preserves_allergy(self):
        genie.understand_request("I am allergic to peanuts")
        genie.update_preferences("change budget to 300")

        self.assertEqual(
            genie.USER_PREFERENCES["budget"], 300
        )
        self.assertIn(
            "peanut", genie.USER_PREFERENCES["allergens"]
        )

    def test_zero_distance(self):
        distance = genie.calculate_distance(
            12.840711, 77.676369,
            12.840711, 77.676369
        )
        self.assertEqual(distance, 0)

    def test_extract_eta_under_mins(self):
        self.assertEqual(
            genie.extract_max_eta("deliver under 20 mins"), 20
        )

    def test_extract_eta_missing(self):
        self.assertIsNone(
            genie.extract_max_eta("show me veg dosa")
        )

    def test_delivery_eta_calculation(self):
        eta = genie.calculate_delivery_eta(10, 25)
        self.assertEqual(eta, 70)

    def test_extract_eta_within_minutes(self):
        self.assertEqual(
            genie.extract_max_eta("food within 30 minutes"), 30
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
