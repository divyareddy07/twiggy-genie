import asyncio
import json
import os
import re
import math
import traceback

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


# Local MCP server
MCP_URL = "http://127.0.0.1:8001/mcp"

# Demo delivery location: Electronic City, Bengaluru
USER_LAT = 12.840711
USER_LNG = 77.676369
AVERAGE_SPEED = 25

USER_PREFERENCES = {
    "diet": "veg",
    "budget": 500,
    "min_spice": 1,
    "allergens": []
}

CONVERSATION_STATE = {
    "last_added_dish": None,
    "last_added_quantity": 0
}

ALLERGEN_WORDS = {
    "peanut": ["peanut", "peanuts"],
    "milk": ["milk"],
    "dairy": ["dairy"],
    "egg": ["egg", "eggs"],
    "gluten": ["gluten"],
    "soy": ["soy", "soya"],
    "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
    "tree_nut": ["tree nut", "tree nuts"]
}


# ==================================================
# DISTANCE AND DELIVERY ETA
# ==================================================

def calculate_distance(lat1, lon1, lat2, lon2):
    earth_radius = 6371

    lat1, lon1, lat2, lon2 = map(
        math.radians, [lat1, lon1, lat2, lon2]
    )

    dlat = lat2 - lat1
    dlon = lon2 - lon1

    a = (
        math.sin(dlat / 2) ** 2
        + math.cos(lat1) * math.cos(lat2)
        * math.sin(dlon / 2) ** 2
    )

    a = min(1, max(0, a))

    c = 2 * math.atan2(
        math.sqrt(a),
        math.sqrt(1 - a)
    )

    return earth_radius * c


def calculate_delivery_eta(prep_minutes, distance_km):
    travel_minutes = (distance_km / AVERAGE_SPEED) * 60
    return round(prep_minutes + travel_minutes)


def extract_max_eta(request):
    request = request.lower()

    patterns = [
        r"(?:within|in|under|below|less than)\s*(\d+)\s*"
        r"(?:minutes?|mins?)\b",

        r"(?:arrive|arrives|delivered|delivery)\s*"
        r"(?:in|within|under)\s*(\d+)\s*"
        r"(?:minutes?|mins?)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, request)

        if match:
            return int(match.group(1))

    return None


# ==================================================
# CLARIFICATION AND PREFERENCES
# ==================================================

def needs_clarification(request):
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


def ask_clarifying_question(request):
    request = request.lower().strip()

    if request in {"make it two", "make it 2"}:
        print(
            "\nWhich dish would you like two portions of? "
            "Please tell me the dish name or Dish ID."
        )

    elif request in {
        "something nice", "something good",
        "anything", "surprise me"
    }:
        print(
            "\nWhat type of food would you prefer? "
            "For example, South Indian, Chinese, "
            "North Indian or biryani."
        )

    else:
        print(
            "\nWhat food would you like? "
            "Please tell me a dish or cuisine."
        )


def update_allergens(request):
    allergy_phrases = [
        "allergic to",
        "allergy to",
        "allergies to",
        "cannot eat",
        "can't eat",
        "avoid",
        "without",
        "no "
    ]

    if not any(phrase in request for phrase in allergy_phrases):
        return

    for allergen, words in ALLERGEN_WORDS.items():
        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", request):
                if allergen not in USER_PREFERENCES["allergens"]:
                    USER_PREFERENCES["allergens"].append(allergen)
                break


def understand_request(request):
    request = request.lower()

    # Dietary preference
    if "jain" in request:
        USER_PREFERENCES["diet"] = "jain"

    elif "nonveg" in request or "non-veg" in request:
        USER_PREFERENCES["diet"] = "nonveg"

    elif "eggetarian" in request:
        USER_PREFERENCES["diet"] = "eggetarian"

    elif "vegetarian" in request or re.search(r"\bveg\b", request):
        USER_PREFERENCES["diet"] = "veg"

    # Budget
    budget_match = re.search(
        r"(?:under|below|less than|budget(?:\s+to)?)"
        r"\s*(?:₹|rs\.?|inr)?\s*(\d+)",
        request,
        re.IGNORECASE
    )

    if budget_match:
        USER_PREFERENCES["budget"] = int(budget_match.group(1))

    # Spice preference
    if "not spicy" in request or "mild" in request:
        USER_PREFERENCES["min_spice"] = 1

    elif any(word in request for word in ["spicy", "hot", "spice"]):
        USER_PREFERENCES["min_spice"] = 3

    update_allergens(request)

    return USER_PREFERENCES.copy()


def detect_allergy_conflict(request, preferences):
    request = request.lower()

    for allergen in preferences.get("allergens", []):
        words = ALLERGEN_WORDS.get(allergen, [allergen])

        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", request):
                return allergen

    return None


def reset_preferences():
    USER_PREFERENCES.update({
        "diet": "veg",
        "budget": 500,
        "min_spice": 1,
        "allergens": []
    })

    print("\nYour preferences have been reset!")
    print(json.dumps(USER_PREFERENCES, indent=4))


def update_preferences(request):
    understand_request(request)

    print("\nYour preferences have been updated!")
    print(json.dumps(USER_PREFERENCES, indent=4))


# ==================================================
# MCP RESPONSE HELPERS
# ==================================================

def get_tool_text(result):
    if not result or not hasattr(result, "content"):
        return ""

    text_parts = []

    for content in result.content:
        if hasattr(content, "text"):
            text_parts.append(content.text)

    return "\n".join(text_parts)


def parse_tool_json(result, error_message):
    if result.isError:
        print(error_message)
        print(get_tool_text(result))
        return None

    tool_text = get_tool_text(result)

    if not tool_text:
        print(error_message)
        print("The MCP tool returned an empty response.")
        return None

    try:
        data = json.loads(tool_text)

    except json.JSONDecodeError:
        print(error_message)
        print("Actual tool response:")
        print(tool_text)
        return None

    if isinstance(data, dict) and "error" in data:
        print(error_message)
        print(data["error"])
        return None

    return data


# ==================================================
# VIEW CART
# ==================================================

async def show_cart(session, token):
    print("\nFetching your cart...")

    result = await session.call_tool(
        "view_cart",
        {"token": token}
    )

    cart = parse_tool_json(
        result,
        "Unable to read your cart."
    )

    if cart is not None:
        print("\n========== YOUR CART ==========")
        print(json.dumps(cart, indent=4))
        print("===============================")


# ==================================================
# REMOVE FROM CART
# ==================================================

async def handle_remove_from_cart(session, token, request):
    parts = request.split()

    if not parts or parts[0] not in {"remove", "delete"}:
        return False

    if len(parts) != 2:
        print("\nUse: remove D0463")
        print("This removes all quantities of that dish.")
        return True

    dish_id = parts[1].upper()

    confirmation = input(
        f"\nRemove all of {dish_id} from your cart? (yes/no): "
    ).strip().lower()

    if confirmation not in {"yes", "y"}:
        print("\nNo changes made to your cart.")
        return True

    result = await session.call_tool(
        "remove_from_cart",
        {
            "token": token,
            "dish_id": dish_id
        }
    )

    if result.isError:
        print("\nUnable to remove the dish.")
        print(get_tool_text(result))
        return True

    response = parse_tool_json(
        result,
        "Unable to remove the dish."
    )

    if response is None:
        return True

    print("\n========== REMOVE ITEM RESULT ==========")
    print(json.dumps(response, indent=4))
    print("========================================")

    last_dish = CONVERSATION_STATE["last_added_dish"]

    if last_dish and last_dish["id"].upper() == dish_id:
        CONVERSATION_STATE["last_added_dish"] = None
        CONVERSATION_STATE["last_added_quantity"] = 0

    await show_cart(session, token)

    return True


# ==================================================
# TRACK ORDER
# ==================================================

async def track_order(session, token, order_id=None):
    if order_id is None:
        order_id = input(
            "\nPlease enter your order ID: "
        ).strip()

    order_id = str(order_id).strip()

    if not order_id.isdigit():
        print("Invalid order ID. Please enter a numeric ID.")
        return

    print(f"\nTracking order {order_id}...")

    result = await session.call_tool(
        "track_order",
        {
            "token": token,
            "order_id": int(order_id)
        }
    )

    order = parse_tool_json(
        result,
        "Unable to read order tracking details."
    )

    if order is not None:
        print("\n========== ORDER TRACKING ==========")
        print(json.dumps(order, indent=4))
        print("====================================")


# ==================================================
# CANCEL ORDER
# ==================================================

async def cancel_order(session, token, order_id=None):
    if order_id is None:
        order_id = input(
            "\nPlease enter the order ID to cancel: "
        ).strip()

    order_id = str(order_id).strip()

    if not order_id.isdigit():
        print("Invalid order ID. Please enter a numeric ID.")
        return

    approval = input(
        f"\nAre you sure you want to cancel order "
        f"{order_id}? (yes/no): "
    ).strip().lower()

    if approval not in {"yes", "y"}:
        print("\nCancellation stopped. Your order was not changed.")
        return

    print(f"\nCancelling order {order_id}...")

    result = await session.call_tool(
        "cancel_order",
        {
            "token": token,
            "order_id": int(order_id)
        }
    )

    order = parse_tool_json(
        result,
        "Unable to cancel the order."
    )

    if order is not None:
        print("\n========== CANCELLATION RESULT ==========")
        print(json.dumps(order, indent=4))
        print("=========================================")


# ==================================================
# PREVIEW AND PLACE ORDER
# ==================================================

async def preview_order(session, token):
    print("\nPreparing your order preview...")

    result = await session.call_tool(
        "preview_order",
        {"token": token}
    )

    preview = parse_tool_json(
        result,
        "Unable to read the order preview."
    )

    if preview is None:
        return

    current_budget = USER_PREFERENCES["budget"]
    cart_total = float(preview.get("total", 0))

    if cart_total > current_budget:
        print("\n========== BUDGET WARNING ==========")
        print(f"Your budget: Rs. {current_budget}")
        print(f"Cart total: Rs. {cart_total}")
        print("Your cart exceeds your budget.")
        print("Please remove some items before placing the order.")
        print("No order has been placed.")
        print("====================================")
        return

    confirmation_id = preview.get("confirmation_id")

    if not confirmation_id:
        print("Confirmation ID was not generated.")
        return

    print("\n========== ORDER PREVIEW ==========")
    print(json.dumps(preview, indent=4))
    print("===================================")

    print("\nYour order preview is ready.")
    print("Confirmation ID is valid for 5 minutes.")
    print("Your order has NOT been placed.")

    high_value = (
        preview.get("high_value_order", False)
        or preview.get("requires_extra_confirmation", False)
        or cart_total > 2000
    )

    if high_value:
        print("\nWARNING: This is a high-value order.")

        high_value_approval = input(
            "Do you explicitly approve this high-value order? "
            "(yes/no): "
        ).strip().lower()

        if high_value_approval not in {"yes", "y"}:
            print("\nHigh-value order not approved. Nothing was placed.")
            return

        print("\nRecording high-value approval...")

        approval_result = await session.call_tool(
            "approve_high_value_order",
            {
                "token": token,
                "confirmation_id": confirmation_id
            }
        )

        approval_data = parse_tool_json(
            approval_result,
            "High-value approval failed."
        )

        if approval_data is None:
            return

        if not approval_data.get("approved", False):
            print("High-value approval was not successful.")
            print(json.dumps(approval_data, indent=4))
            return

        print("High-value order approved successfully.")

    approval = input(
        "\nDo you want to place this order? (yes/no): "
    ).strip().lower()

    if approval not in {"yes", "y"}:
        print("\nOrder cancelled. Nothing was placed.")
        return

    print("\nPlacing your order...")

    order_result = await session.call_tool(
        "place_order",
        {
            "token": token,
            "confirmation_id": confirmation_id
        }
    )

    order = parse_tool_json(
        order_result,
        "Order placement failed."
    )

    if order is not None:
        print("\n========== ORDER RESULT ==========")
        print(json.dumps(order, indent=4))
        print("==================================")

        CONVERSATION_STATE["last_added_dish"] = None
        CONVERSATION_STATE["last_added_quantity"] = 0


# ==================================================
# SEARCH FOOD AND ADD TO CART
# ==================================================

async def search_food(session, token, request):
    if not request:
        print("Please tell me what food you would like.")
        return

    preferences = understand_request(request)

    conflict = detect_allergy_conflict(request, preferences)

    if conflict:
        print(
            f"\nWarning: Your requested food may contain "
            f"{conflict}, which you are allergic to."
        )

        choice = input(
            "Would you like me to find safe alternatives? (yes/no): "
        ).strip().lower()

        if choice not in {"yes", "y"}:
            print("Search stopped. No dish was selected.")
            return

    max_eta = extract_max_eta(request)

    print("\nYour preferences:")
    print(json.dumps(preferences, indent=4))

    if max_eta is not None:
        print(f"Maximum delivery time: {max_eta} minutes")

    print("\nSearching for matching dishes...")

    result = await session.call_tool(
        "filter_dishes",
        {
            "token": token,
            "diet": preferences["diet"],
            "allergens": preferences["allergens"],
            "max_budget": preferences["budget"],
            "min_spice": preferences["min_spice"],
            "max_prep_minutes": 60
        }
    )

    dishes = parse_tool_json(
        result,
        "Error while searching for dishes."
    )

    if dishes is None:
        return

    if isinstance(dishes, dict):
        dishes = dishes.get(
            "dishes",
            dishes.get("results", [])
        )

    if not isinstance(dishes, list):
        print("Unexpected dish results format.")
        return

    if not dishes:
        print("\nNo dishes match your preferences.")

        if preferences["allergens"]:
            print(
                "Your allergen restrictions were applied:",
                ", ".join(preferences["allergens"])
            )

        print("I will not recommend an unverified alternative.")
        return

    # Calculate estimated delivery time.
    for dish in dishes:
        lat = dish.get("restaurant_lat")
        lng = dish.get("restaurant_lng")

        if lat is None or lng is None:
            dish["distance_km"] = None
            dish["delivery_eta"] = None
            continue

        distance = calculate_distance(
            USER_LAT, USER_LNG, lat, lng
        )

        dish["distance_km"] = round(distance, 2)

        dish["delivery_eta"] = calculate_delivery_eta(
            dish["prep_minutes"],
            distance
        )

    # Enforce requested maximum ETA.
    if max_eta is not None:
        dishes = [
            dish for dish in dishes
            if dish["delivery_eta"] is not None
            and dish["delivery_eta"] <= max_eta
        ]

        if not dishes:
            print(
                f"\nNo matching dishes can be estimated to "
                f"arrive within {max_eta} minutes."
            )
            print(
                "You can try a longer delivery time "
                "or a different request."
            )
            return

    # Final allergen check.
    blocked_allergens = {
        item.strip().lower()
        for item in preferences.get("allergens", [])
        if isinstance(item, str)
    }

    safe_dishes = []

    for dish in dishes:
        raw_allergens = dish.get("allergens")

        if not isinstance(raw_allergens, list):
            continue

        dish_allergens = {
            item.strip().lower()
            for item in raw_allergens
            if isinstance(item, str)
        }

        if blocked_allergens.intersection(dish_allergens):
            continue

        safe_dishes.append(dish)

    dishes = safe_dishes

    if not dishes:
        print("\nNo dishes match all your safety preferences.")
        print("I will not recommend an unverified alternative.")
        return

    # Sort by fastest estimated delivery.
    dishes.sort(
        key=lambda dish: (
            dish["delivery_eta"]
            if dish["delivery_eta"] is not None
            else float("inf")
        )
    )

    print("\nHere are your fastest delivery options:")

    displayed_dishes = dishes[:10]

    for dish in displayed_dishes:
        print(f"\nDish ID: {dish['id']}")
        print(f"Dish: {dish['name']}")
        print(f"Restaurant: {dish['restaurant_name']}")
        print(f"Price: Rs. {dish['price']}")
        print(f"Spice level: {dish['spice_level']}")
        print(f"Preparation time: {dish['prep_minutes']} minutes")

        if dish["delivery_eta"] is not None:
            print(f"Distance: {dish['distance_km']} km")
            print(f"Estimated delivery: {dish['delivery_eta']} minutes")
        else:
            print("Delivery ETA unavailable.")

    selected_id = input(
        "\nEnter the Dish ID you want to add to cart "
        "(or type 'no' to cancel): "
    ).strip().upper()

    if selected_id in {"NO", "CANCEL", "EXIT"}:
        print("\nDish selection cancelled. Your cart was not changed.")
        return

    selected_dish = next(
        (
            dish for dish in displayed_dishes
            if dish["id"].upper() == selected_id
        ),
        None
    )

    if selected_dish is None:
        print("Invalid selection.")
        return

    quantity_text = input(
        "Enter quantity (default 1): "
    ).strip()

    if not quantity_text:
        quantity = 1

    elif not quantity_text.isdigit() or int(quantity_text) < 1:
        print("Invalid quantity.")
        return

    else:
        quantity = int(quantity_text)

    total_price = selected_dish["price"] * quantity

    if total_price > USER_PREFERENCES["budget"]:
        print("\nBudget warning!")
        print(f"Your budget: Rs. {USER_PREFERENCES['budget']}")
        print(f"Selected dish total: Rs. {total_price}")
        print("Please select a smaller quantity.")
        return

    print("\n========== ORDER SUMMARY ==========")
    print(f"Dish: {selected_dish['name']}")
    print(f"Restaurant: {selected_dish['restaurant_name']}")
    print(f"Quantity: {quantity}")
    print(f"Price per item: Rs. {selected_dish['price']}")
    print(f"Total price: Rs. {total_price}")

    if selected_dish["delivery_eta"] is not None:
        print(
            f"Estimated delivery: "
            f"{selected_dish['delivery_eta']} minutes"
        )
    else:
        print("Estimated delivery: Unavailable")

    print("===================================")

    confirmation = input(
        "\nDo you want to add this dish to your cart? (yes/no): "
    ).strip().lower()

    if confirmation not in {"yes", "y"}:
        print("\nOkay! Your cart has not been changed.")
        return

    print("\nAdding your selected dish to cart...")

    cart_result = await session.call_tool(
        "add_to_cart",
        {
            "token": token,
            "dish_id": selected_id,
            "quantity": quantity
        }
    )

    cart_response = parse_tool_json(
        cart_result,
        "Unable to add the dish to your cart."
    )

    if cart_response is None:
        return

    print("\nCart response:")
    print(json.dumps(cart_response, indent=4))

    CONVERSATION_STATE["last_added_dish"] = selected_dish
    CONVERSATION_STATE["last_added_quantity"] = quantity


# ==================================================
# QUANTITY FOLLOW-UP
# ==================================================

async def handle_quantity_followup(session, token, request):
    last_dish = CONVERSATION_STATE["last_added_dish"]
    previous_quantity = CONVERSATION_STATE["last_added_quantity"]

    if last_dish is None:
        return False

    number_words = {
        "one": 1,
        "two": 2,
        "three": 3,
        "four": 4,
        "five": 5
    }

    words = request.split()
    target_quantity = None
    additional_quantity = None

    if "more" in words:
        for word in words:
            if word.isdigit():
                additional_quantity = int(word)
                break

            if word in number_words:
                additional_quantity = number_words[word]
                break

        if additional_quantity is None:
            additional_quantity = 1

    elif any(word in words for word in ["make", "change", "increase"]):
        for word in words:
            if word.isdigit():
                target_quantity = int(word)
                break

            if word in number_words:
                target_quantity = number_words[word]
                break

    else:
        return False

    if target_quantity is not None:
        additional_quantity = target_quantity - previous_quantity

        if additional_quantity <= 0:
            print(
                f"\nYour last added quantity is {previous_quantity} "
                f"of {last_dish['name']}."
            )
            print("Use the remove command to remove the dish.")
            return True

    if additional_quantity is None or additional_quantity < 1:
        return False

    new_quantity = previous_quantity + additional_quantity
    extra_price = last_dish["price"] * additional_quantity
    new_total = last_dish["price"] * new_quantity

    if new_total > USER_PREFERENCES["budget"]:
        print("\nBudget warning!")
        print(f"Your budget: Rs. {USER_PREFERENCES['budget']}")
        print(f"New dish total: Rs. {new_total}")
        print("This quantity exceeds your budget.")
        return True

    print("\n========== QUANTITY UPDATE ==========")
    print(f"Dish: {last_dish['name']}")
    print(f"Current quantity: {previous_quantity}")
    print(f"Additional quantity: {additional_quantity}")
    print(f"New total quantity: {new_quantity}")
    print(f"Additional cost: Rs. {extra_price}")
    print("=====================================")

    confirmation = input(
        "\nConfirm adding the extra quantity? (yes/no): "
    ).strip().lower()

    if confirmation not in {"yes", "y"}:
        print("No changes made to your cart.")
        return True

    result = await session.call_tool(
        "add_to_cart",
        {
            "token": token,
            "dish_id": last_dish["id"],
            "quantity": additional_quantity
        }
    )

    response = parse_tool_json(
        result,
        "Unable to update your cart."
    )

    if response is None:
        return True

    CONVERSATION_STATE["last_added_quantity"] = new_quantity

    print("\nQuantity updated successfully!")
    print(json.dumps(response, indent=4))

    return True


# ==================================================
# MAIN AGENT
# ==================================================

async def main():
    token = os.getenv("TWIGGY_TOKEN")

    if not token:
        print("Please set the TWIGGY_TOKEN environment variable.")
        return

    cart_commands = {
        "show my cart", "view my cart", "display my cart",
        "check my cart", "show cart", "view cart"
    }

    preview_commands = {
        "preview my order", "preview order",
        "review my order", "checkout", "checkout my cart"
    }

    tracking_commands = {
        "track my order", "track order", "track my orders",
        "check order status", "where is my order", "order status"
    }

    cancel_commands = {
        "cancel my order", "cancel order",
        "cancel my orders", "cancel order number"
    }

    help_commands = {"help", "menu", "what can you do"}

    reset_commands = {
        "reset preferences", "clear preferences",
        "forget my preferences"
    }

    preference_commands = {
        "show my preferences", "view my preferences",
        "my preferences", "check preferences"
    }

    update_commands = {
        "update my preferences", "change my preferences",
        "update preferences"
    }

    async with streamablehttp_client(
        MCP_URL
    ) as (read_stream, write_stream, _):

        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            print("\nWelcome to Twiggy Genie!")
            print("I can help you search food, manage your cart and orders.")
            print("Type 'help' to see commands or 'exit' to stop.")

            while True:
                try:
                    request = input(
                        "\nWhat would you like to do? "
                    ).strip().lower()

                except (EOFError, KeyboardInterrupt):
                    print("\nGoodbye! Thank you for using Twiggy Genie.")
                    break

                if request in {"exit", "quit", "bye"}:
                    print("\nGoodbye! Thank you for using Twiggy Genie.")
                    break

                if not request:
                    print("Please enter a request.")
                    continue

                if request in help_commands:
                    print("\n========== TWIGGY GENIE HELP ==========")
                    print("- Find spicy vegetarian food under 300")
                    print("- Find food that arrives within 30 minutes")
                    print("- I am allergic to peanuts")
                    print("- Show my cart")
                    print("- Remove D0463")
                    print("- Make it 2")
                    print("- Add 1 more")
                    print("- Preview my order")
                    print("- Track my order")
                    print("- Cancel my order")
                    print("- Show my preferences")
                    print("- Update my preferences")
                    print("- Reset preferences")
                    print("- Exit")
                    print("=======================================")
                    continue

                try:
                    if request in reset_commands:
                        reset_preferences()

                    elif request in preference_commands:
                        print("\nYour current preferences:")
                        print(json.dumps(USER_PREFERENCES, indent=4))

                    elif request in update_commands:
                        update_request = input(
                            "\nWhat preference would you like to change? "
                        ).strip()

                        update_preferences(update_request)

                    elif request in cart_commands:
                        await show_cart(session, token)

                    elif request in tracking_commands:
                        await track_order(session, token)

                    elif (
                        request.startswith("track order ")
                        or request.startswith("track my order ")
                    ):
                        order_id = request.split()[-1]
                        await track_order(session, token, order_id)

                    elif request in preview_commands:
                        await preview_order(session, token)

                    elif request in cancel_commands:
                        await cancel_order(session, token)

                    elif (
                        request.startswith("cancel order ")
                        or request.startswith("cancel my order ")
                    ):
                        order_id = request.split()[-1]
                        await cancel_order(session, token, order_id)

                    elif await handle_remove_from_cart(
                        session, token, request
                    ):
                        continue

                    elif await handle_quantity_followup(
                        session, token, request
                    ):
                        continue

                    elif needs_clarification(request):
                        ask_clarifying_question(request)

                    else:
                        await search_food(session, token, request)

                except Exception as error:
                    print(
                        "\nSomething went wrong while "
                        "processing your request."
                    )
                    print(f"Details: {error}")
                    traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())