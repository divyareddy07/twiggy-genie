
import unittest
from unittest.mock import AsyncMock, patch

import agent.agent as genie


class TestOrderPreview(unittest.IsolatedAsyncioTestCase):

    async def test_high_value_order_rejected(self):
        session = type("Session", (), {})()
        session.call_tool = AsyncMock()

        with patch(
            "builtins.input",
            side_effect=["no"]
        ), patch(
            "agent.agent.parse_tool_json",
            return_value={
                "total": 2501,
                "confirmation_id": "TEST123",
                "high_value_order": True
            }
        ), patch(
            "agent.agent.USER_PREFERENCES",
            {"budget": 500}
        ):
            await genie.preview_order(session, "TEST_TOKEN")

        self.assertEqual(
            session.call_tool.await_count, 1
        )

    async def test_high_value_requires_final_confirmation(self):
        session = type("Session", (), {})()
        session.call_tool = AsyncMock()

        with patch(
            "builtins.input",
            side_effect=["yes", "no"]
        ), patch(
            "agent.agent.parse_tool_json",
            side_effect=[
                {
                    "total": 2501,
                    "confirmation_id": "TEST123",
                    "high_value_order": True
                },
                {"approved": True}
            ]
        ), patch(
            "agent.agent.USER_PREFERENCES",
            {"budget": 3000}
        ):
            await genie.preview_order(session, "TEST_TOKEN")

        self.assertEqual(
            session.call_tool.await_count, 2
        )

    async def test_normal_order_requires_confirmation(self):
        session = type("Session", (), {})()
        session.call_tool = AsyncMock()

        with patch(
            "builtins.input",
            return_value="no"
        ), patch(
            "agent.agent.parse_tool_json",
            return_value={
                "total": 200,
                "confirmation_id": "TEST456",
                "high_value_order": False
            }
        ), patch(
            "agent.agent.USER_PREFERENCES",
            {"budget": 500}
        ):
            await genie.preview_order(session, "TEST_TOKEN")

        self.assertEqual(
            session.call_tool.await_count, 1
        )

    async def test_approved_order_can_be_placed(self):
        session = type("Session", (), {})()
        session.call_tool = AsyncMock()

        with patch(
            "builtins.input",
            side_effect=["yes", "yes"]
        ), patch(
            "agent.agent.parse_tool_json",
            side_effect=[
                {
                    "total": 2501,
                    "confirmation_id": "TEST789",
                    "high_value_order": True
                },
                {"approved": True},
                {"order_id": 999, "status": "PLACED"}
            ]
        ), patch(
            "agent.agent.USER_PREFERENCES",
            {"budget": 3000}
        ):
            await genie.preview_order(session, "TEST_TOKEN")

        self.assertEqual(
            session.call_tool.await_count, 3
        )


class TestAllergySearch(unittest.IsolatedAsyncioTestCase):

    async def asyncSetUp(self):
        self.session = type("Session", (), {})()
        self.session.call_tool = AsyncMock()

        self.preferences = {
            "diet": "veg",
            "budget": 500,
            "min_spice": 1,
            "allergens": ["peanut"]
        }

    async def test_rejecting_safe_alternatives_stops_search(self):
        with patch(
            "agent.agent.understand_request",
            return_value=self.preferences
        ), patch(
            "builtins.input",
            return_value="no"
        ), patch(
            "builtins.print"
        ):
            await genie.search_food(
                self.session,
                "TEST_TOKEN",
                "I want peanut noodles"
            )

        self.session.call_tool.assert_not_awaited()

    async def test_accepting_safe_alternatives_applies_allergen_filter(self):
        with patch(
            "agent.agent.understand_request",
            return_value=self.preferences
        ), patch(
            "builtins.input",
            return_value="yes"
        ), patch(
            "agent.agent.parse_tool_json",
            return_value=[]
        ), patch(
            "builtins.print"
        ):
            await genie.search_food(
                self.session,
                "TEST_TOKEN",
                "I want peanut noodles"
            )

        self.session.call_tool.assert_awaited_once()

        tool_name = self.session.call_tool.await_args.args[0]
        arguments = self.session.call_tool.await_args.args[1]

        self.assertEqual(tool_name, "filter_dishes")
        self.assertIn("peanut", arguments["allergens"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
