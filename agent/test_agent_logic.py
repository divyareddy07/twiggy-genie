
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

    def test_budget_without_currency_symbol(self):
        result = genie.understand_request(
            "veg food under 300"
        )
        self.assertEqual(result["budget"], 300)

    def test_budget_with_rupee_symbol(self):
        result = genie.understand_request(
            "food under ₹250"
        )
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

    def test_safe_dish_has_no_conflict(self):
        result = genie.detect_allergy_conflict(
            "I want masala dosa",
            {"allergens": ["peanut"]}
        )
        self.assertIsNone(result)

    def test_budget_update_preserves_allergy(self):
        genie.understand_request(
            "I am allergic to peanuts"
        )
        genie.update_preferences(
            "change budget to 300"
        )

        self.assertEqual(
            genie.USER_PREFERENCES["budget"], 300
        )
        self.assertIn(
            "peanut", genie.USER_PREFERENCES["allergens"]
        )


if __name__ == "__main__":
    unittest.main(verbosity=2)
