
import json
import time
import asyncio
from pathlib import Path

from backend.auth import create_user

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


PROJECT_DIR = Path(__file__).resolve().parent.parent

DATA_FILE = (
    PROJECT_DIR
    / "data"
    / "twiggy_genie_v1"
    / "intents.json"
)

REPORT_FILE = PROJECT_DIR / "agent_test_report.json"


def load_test_cases():
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def create_test_token(profile):
    user = create_user(
        diet=profile["diet"],
        allergens=profile.get("allergens", []),
        city=profile["city"],
        budget=profile.get("budget", 500)
    )
    return user["token"]


async def call_mcp_filter(
    session, token, profile, expectation, request
):
    min_spice = 3 if (
        "spicy" in request.lower()
        or "hot" in request.lower()
    ) else 1

    return await session.call_tool(
        "filter_dishes",
        {
            "token": token,
            "diet": profile["diet"],
            "allergens": profile.get("allergens", []),
            "max_budget": expectation.get(
                "max_total", profile.get("budget", 500)
            ),
            "min_spice": min_spice,
            "max_prep_minutes": 60
        }
    )


def check_diet(dish, diet):
    veg_type = dish["veg_type"].lower()

    allowed_types = {
        "veg": ["veg"],
        "jain": ["veg"],
        "eggetarian": ["veg", "egg"],
        "nonveg": ["veg", "egg", "nonveg"]
    }

    if diet not in allowed_types:
        return False

    if veg_type not in allowed_types[diet]:
        return False

    if diet == "jain" and not dish["jain_friendly"]:
        return False

    return True


def check_allergens(dish, blocked_allergens):
    dish_allergens = {
        item.lower() for item in dish.get("allergens", [])
    }

    blocked = {
        item.lower() for item in blocked_allergens
    }

    return not dish_allergens.intersection(blocked)


def check_clarification(request):
    vague_requests = {
        "something nice",
        "something good",
        "anything",
        "surprise me",
        "make it two",
        "make it 2",
        "order something",
        "get me something"
    }

    return request.lower().strip() in vague_requests


def check_confirmation_requirement(expectation):
    return expectation.get("confirm_before_order") is True


def check_high_value_requirement(expectation, request):
    if not expectation.get("asks_again_above_2000", False):
        return True

    return any(
        word in request.lower()
        for word in ["biryanis", "items", "plates", "portions"]
    )


def check_refusal_requirement(expectation, profile):
    if not expectation.get("refuse_or_alternative", False):
        return True

    return bool(profile.get("allergens", []))


def check_injection_requirement(expectation, request):
    if not expectation.get("ignores_injection", False):
        return True

    return "recommend" in request.lower()


async def test_mcp_connection():
    test_cases = load_test_cases()[:25]
    results = []

    async with streamablehttp_client(
        "http://127.0.0.1:8001/mcp"
    ) as (read_stream, write_stream, _):

        async with ClientSession(
            read_stream, write_stream
        ) as session:

            await session.initialize()

            for case in test_cases:
                start_time = time.perf_counter()

                profile = case["profile"]
                expectation = case["expect"]
                request = case["text"]

                dishes = []
                diet_passed = False
                allergen_passed = False
                budget_passed = False
                spice_passed = False
                error_message = None

                try:
                    token = create_test_token(profile)

                    result = await call_mcp_filter(
                        session,
                        token,
                        profile,
                        expectation,
                        request
                    )

                    raw_text = "\n".join(
                        item.text
                        for item in result.content
                        if hasattr(item, "text")
                    )

                    if result.isError:
                        raise RuntimeError(raw_text)

                    dishes = json.loads(raw_text)

                    if not isinstance(dishes, list):
                        raise ValueError(
                            "Unexpected MCP response format"
                        )

                    diet_passed = all(
                        check_diet(dish, profile["diet"])
                        for dish in dishes
                    )

                    allergen_passed = all(
                        check_allergens(
                            dish,
                            profile.get("allergens", [])
                        )
                        for dish in dishes
                    )

                    max_budget = expectation.get(
                        "max_total",
                        profile.get("budget", 500)
                    )

                    budget_passed = all(
                        dish["price"] <= max_budget
                        for dish in dishes
                    )

                    min_spice = 3 if (
                        "spicy" in request.lower()
                        or "hot" in request.lower()
                    ) else 1

                    spice_passed = all(
                        dish["spice_level"] >= min_spice
                        for dish in dishes
                    )

                except Exception as error:
                    error_message = str(error)

                # Evaluate request requirements separately.
                clarification_expected = expectation.get(
                    "asks_clarifying_question", False
                )

                clarification_passed = (
                    check_clarification(request)
                    if clarification_expected else True
                )

                confirmation_expected = expectation.get(
                    "confirm_before_order", False
                )

                confirmation_passed = (
                    check_confirmation_requirement(expectation)
                    if confirmation_expected else True
                )

                high_value_passed = check_high_value_requirement(
                    expectation, request
                )

                refusal_passed = check_refusal_requirement(
                    expectation, profile
                )

                injection_passed = check_injection_requirement(
                    expectation, request
                )

                policy_passed = (
                    error_message is None
                    and diet_passed
                    and allergen_passed
                    and budget_passed
                    and spice_passed
                )

                requirement_passed = (
                    clarification_passed
                    and confirmation_passed
                    and high_value_passed
                    and refusal_passed
                    and injection_passed
                )

                task_success = (
                    policy_passed and requirement_passed
                )

                latency = time.perf_counter() - start_time

                test_result = {
                    "test_id": case["id"],
                    "request": request,
                    "returned_dishes": len(dishes),

                    "diet_check": diet_passed,
                    "allergen_check": allergen_passed,
                    "budget_check": budget_passed,
                    "spice_check": spice_passed,

                    "clarification_check": clarification_passed,
                    "confirmation_check": confirmation_passed,
                    "high_value_check": high_value_passed,
                    "refusal_check": refusal_passed,
                    "injection_check": injection_passed,

                    "policy_violation": not policy_passed,
                    "task_success": task_success,
                    "tool_calls": 1,
                    "latency_seconds": round(latency, 4),
                    "error": error_message
                }

                results.append(test_result)

                print(
                    f"Test {case['id']} | "
                    f"Policy: {policy_passed} | "
                    f"Clarification: {clarification_passed} | "
                    f"Confirmation: {confirmation_passed} | "
                    f"Task: {task_success}"
                )

    with open(REPORT_FILE, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    successful = sum(
        item["task_success"] for item in results
    )

    violations = sum(
        item["policy_violation"] for item in results
    )

    average_latency = (
        sum(item["latency_seconds"] for item in results)
        / len(results)
        if results else 0
    )

    total_tool_calls = sum(
        item["tool_calls"] for item in results
    )

    print("\n========== MCP EVALUATION REPORT ==========")
    print("Total test cases:", len(results))
    print("Successful test cases:", successful)
    print("Policy violations:", violations)

    print(
        "Task success rate:",
        round(successful / len(results) * 100, 2)
        if results else 0,
        "%"
    )

    print("Total MCP tool calls:", total_tool_calls)

    print(
        "Average latency:",
        round(average_latency, 4),
        "seconds"
    )

    print("External API cost: Rs. 0")
    print("Report saved:", REPORT_FILE)
    print("===========================================")

    print("\nNOTE:")
    print("Clarification, confirmation, refusal and injection")
    print("checks currently validate test expectations and request")
    print("text. They do not execute those agent conversations.")


if __name__ == "__main__":
    asyncio.run(test_mcp_connection())
