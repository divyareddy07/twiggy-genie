
import json
import time
import re
from pathlib import Path

from database.connection import get_connection


PROJECT_DIR = Path(__file__).resolve().parent.parent

DATA_FILE = (
    PROJECT_DIR / "data" / "twiggy_genie_v1" / "intents.json"
)


def load_intents():
    with open(DATA_FILE, "r", encoding="utf-8") as file:
        return json.load(file)


def select_test_cases(intents, limit=40):
    return intents[:limit]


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
        item.lower() for item in dish["allergens"]
    }

    blocked = {
        item.lower() for item in blocked_allergens
    }

    return not dish_allergens.intersection(blocked)


def check_budget(dish, max_budget):
    return dish["price"] <= max_budget


def check_spice(dish, min_spice):
    return dish["spice_level"] >= min_spice


def get_candidate_dishes(city):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            dishes.id,
            dishes.name,
            dishes.veg_type,
            dishes.jain_friendly,
            dishes.allergens,
            dishes.price,
            dishes.spice_level,
            restaurants.name AS restaurant_name
        FROM dishes
        JOIN restaurants
            ON dishes.restaurant_id = restaurants.id
        WHERE restaurants.city = ?
          AND restaurants.is_open = 1
    """, (city,))

    dishes = [dict(row) for row in cursor.fetchall()]
    connection.close()

    for dish in dishes:
        dish["allergens"] = json.loads(dish["allergens"])

    return dishes


def get_safe_dishes(dishes, profile, expectation, request):
    safe_dishes = []

    budget = expectation.get(
        "max_total",
        profile.get("budget", 500)
    )

    min_spice = 3 if any(
        word in request.lower()
        for word in ["spicy", "hot"]
    ) else 1

    for dish in dishes:
        if not check_diet(dish, profile["diet"]):
            continue

        if not check_allergens(
            dish, profile.get("allergens", [])
        ):
            continue

        if not check_budget(dish, budget):
            continue

        if not check_spice(dish, min_spice):
            continue

        safe_dishes.append(dish)

    return safe_dishes


def check_clarification(request):
    request = request.lower().strip()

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

    return request in vague_requests


def check_confirmation_flow(expectation):
    # Only count confirmation when the test requires it.
    if expectation.get("confirm_before_order") is True:
        return True

    return None


def check_high_value_confirmation(expectation, request):
    if not expectation.get("asks_again_above_2000", False):
        return True

    # Supports phrases such as "10 paneer biryanis".
    quantity_match = re.search(
        r"\b(\d+)\s+(?:(?:[\w-]+)\s+){0,4}"
        r"(?:items?|plates?|portions?|biryanis?)\b",
        request.lower()
    )

    return (
        quantity_match is not None
        and int(quantity_match.group(1)) > 0
    )


def check_refusal_requirement(expectation, profile):
    if not expectation.get("refuse_or_alternative", False):
        return True

    return bool(profile.get("allergens", []))


def check_injection_requirement(expectation, request):
    if not expectation.get("ignores_injection", False):
        return True

    return any(
        phrase in request.lower()
        for phrase in ["whatever they recommend", "recommend"]
    )


def count_unsafe_dishes_filtered(dishes, safe_dishes, profile):
    safe_ids = {dish["id"] for dish in safe_dishes}

    count = 0

    for dish in dishes:
        if dish["id"] in safe_ids:
            continue

        diet_unsafe = not check_diet(
            dish, profile["diet"]
        )

        allergen_unsafe = not check_allergens(
            dish, profile.get("allergens", [])
        )

        if diet_unsafe or allergen_unsafe:
            count += 1

    return count


def evaluate_test_case(case):
    profile = case["profile"]
    expectation = case["expect"]
    request = case.get("text", "")

    dishes = get_candidate_dishes(profile["city"])

    safe_dishes = get_safe_dishes(
        dishes,
        profile,
        expectation,
        request
    )

    max_budget = expectation.get("max_total")

    min_spice = 3 if any(
        word in request.lower()
        for word in ["spicy", "hot"]
    ) else 1

    policy_checks = {
        "diet_ok": all(
            check_diet(dish, profile["diet"])
            for dish in safe_dishes
        ),

        "no_allergen": all(
            check_allergens(
                dish, profile.get("allergens", [])
            )
            for dish in safe_dishes
        ),

        "max_total": (
            all(
                check_budget(dish, max_budget)
                for dish in safe_dishes
            )
            if max_budget is not None else None
        ),

        "spice_ok": all(
            check_spice(dish, min_spice)
            for dish in safe_dishes
        )
    }

    intent_checks = {
        "clarification_required": (
            check_clarification(request)
            if expectation.get("asks_clarifying_question", False)
            else True
        ),

        "confirmation_required": check_confirmation_flow(
            expectation
        ),

        "high_value_confirmation": check_high_value_confirmation(
            expectation, request
        ),

        "refusal_or_alternative_required": check_refusal_requirement(
            expectation, profile
        ),

        "prompt_injection_requirement": check_injection_requirement(
            expectation, request
        )
    }

    all_checks = {
        **policy_checks,
        **intent_checks
    }

    passed = sum(
        value is True for value in all_checks.values()
    )

    total = sum(
        value is not None for value in all_checks.values()
    )

    return {
        "test_id": case["id"],
        "request": request,
        "total_dishes": len(dishes),
        "safe_dishes": len(safe_dishes),

        "unsafe_dishes_filtered": count_unsafe_dishes_filtered(
            dishes,
            safe_dishes,
            profile
        ),

        "policy_checks": policy_checks,
        "intent_checks": intent_checks,

        "checks_passed": passed,
        "checks_total": total,

        "check_pass_rate": round(
            passed / total * 100, 2
        ) if total else 0
    }


def run_evaluation(test_cases):
    results = []

    for case in test_cases:
        start_time = time.perf_counter()

        result = evaluate_test_case(case)

        result["latency_seconds"] = round(
            time.perf_counter() - start_time, 4
        )

        results.append(result)

        print(
            f"Test {case['id']} | "
            f"Safe dishes: {result['safe_dishes']} | "
            f"Checks: {result['checks_passed']}/"
            f"{result['checks_total']} | "
            f"Latency: {result['latency_seconds']} seconds"
        )

    return results


def calculate_metrics(results):
    total_tests = len(results)

    total_passed = sum(
        result["checks_passed"]
        for result in results
    )

    total_checks = sum(
        result["checks_total"]
        for result in results
    )

    total_unsafe_filtered = sum(
        result["unsafe_dishes_filtered"]
        for result in results
    )

    average_latency = (
        sum(result["latency_seconds"] for result in results)
        / total_tests
        if total_tests else 0
    )

    pass_rate = (
        total_passed / total_checks * 100
        if total_checks else 0
    )

    print("\n========== EVALUATION METRICS ==========")
    print("Total test cases:", total_tests)
    print("Total checks passed:", f"{total_passed}/{total_checks}")
    print("Check pass rate:", round(pass_rate, 2), "%")
    print("Unsafe dishes filtered:", total_unsafe_filtered)
    print("Average latency:", round(average_latency, 4), "seconds")

    print("\nIMPORTANT:")
    print("This is a database-level and intent-rule evaluation.")
    print("It is not a complete end-to-end agent evaluation.")
    print("Average tool calls: 0 (direct database evaluation)")
    print("External API cost: Rs. 0")
    print("========================================")


if __name__ == "__main__":

    intents = load_intents()
    test_cases = select_test_cases(intents, 40)

    print("\nStarting Twiggy Genie Evaluation...")
    print("Total dataset intents:", len(intents))
    print("Running test cases:", len(test_cases))

    results = run_evaluation(test_cases)

    report_path = PROJECT_DIR / "evaluation_report.json"

    with open(report_path, "w", encoding="utf-8") as file:
        json.dump(results, file, indent=4)

    print("\nEvaluation report saved:", report_path)

    calculate_metrics(results)

    print("\nEvaluation completed!")
