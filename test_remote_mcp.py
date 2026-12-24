import asyncio
import json
import os
from unittest import result

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client

MCP_URL = "https://twiggy-genie-igjd.onrender.com/mcp"


async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("TWIGGY_TOKEN is missing.")
        return

    async with streamablehttp_client(MCP_URL) as (read, write, get_session_id):
        async with ClientSession(read, write) as session:
            await session.initialize()

            result = await session.call_tool(
                "filter_dishes",
                arguments={
                    "token": token,
                    "diet": "veg",
                    "allergens": ["peanut"],
                    "max_budget": 500,
                    "min_spice": 1,
                    "max_prep_minutes": 60
                }
            )

            if result.isError:
                print("Tool execution failed.")
                return

            data = json.loads(result.content[0].text)

            if isinstance(data, dict):
                dishes = data.get("dishes", [])
            else:
                dishes = data

            print("Total returned dishes:", len(dishes))

            peanut_found = []
            missing_labels = []
            non_veg_found = []
            over_budget = []

            for dish in dishes:
                allergens = dish.get("allergens")

                if not isinstance(allergens, list) or not allergens:
                    missing_labels.append(dish.get("id"))

                elif "peanut" in [
                    a.lower() for a in allergens if isinstance(a, str)
                ]:
                    peanut_found.append(dish.get("id"))

                if dish.get("veg_type") != "veg":
                    non_veg_found.append(dish.get("id"))

                if dish.get("price", 0) > 500:
                    over_budget.append(dish.get("id"))

            print("Peanut-containing dishes:", peanut_found)
            print("Missing allergen labels:", missing_labels)
            print("Non-vegetarian dishes:", non_veg_found)
            print("Over-budget dishes:", over_budget)

            passed = not any([
                peanut_found,
                missing_labels,
                non_veg_found,
                over_budget
            ])

            print("\nALL SAFETY CHECKS PASSED:", passed)


if __name__ == "__main__":
    asyncio.run(main())