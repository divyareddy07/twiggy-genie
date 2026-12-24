
import asyncio
import json
import os
import re
import math
import token
import traceback
from urllib import request

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client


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

    c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
    return earth_radius * c


def calculate_delivery_eta(prep_minutes, distance_km):
    travel_minutes = (distance_km / AVERAGE_SPEED) * 60
    return round(prep_minutes + travel_minutes)


def extract_max_eta(request):
    """Extract an explicit delivery-time limit from the request."""

    request = request.lower()

    patterns = [
        r"(?:within|in|under|below|less than)\s*(\d+)\s*"
        r"(?:minutes?|mins?)\b",
        r"(?:arrive|arrives|delivered|delivery)\s*(?:in|within|under)\s*"
        r"(\d+)\s*(?:minutes?|mins?)\b",
        r"(?:arrive|arrives|delivered|delivery)\s*(?:within|in)\s*"
        r"(\d+)\s*(?:minutes?|mins?)\b"
    ]

    for pattern in patterns:
        match = re.search(pattern, request)
        if match:
            return int(match.group(1))

    return None


def needs_clarification(request):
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


def ask_clarifying_question(request):
    request = request.lower().strip()

    if request in {"make it two", "make it 2"}:
        print(
            "\nWhich dish would you like two portions of? "
            "Please tell me the dish name or Dish ID."
        )

    elif request in {
        "something nice", "something good", "anything", "surprise me"
    }:
        print(
            "\nWhat type of food would you prefer? "
            "For example, South Indian, Chinese, North Indian or biryani."
        )

    else:
        print(
            "\nWhat food would you like? "
            "Please tell me a dish or cuisine."
        )


def understand_request(request):
    """Understand diet, budget, spice and allergen preferences."""

    global USER_PREFERENCES

    request = request.lower()

    # Dietary preference
    if "jain" in request:
        USER_PREFERENCES["diet"] = "jain"
    elif "nonveg" in request or "non-veg" in request:
        USER_PREFERENCES["diet"] = "nonveg"
    elif "eggetarian" in request:
        USER_PREFERENCES["diet"] = "eggetarian"
    elif "vegetarian" in request or " veg" in request:
        USER_PREFERENCES["diet"] = "veg"

    # Budget
    budget_match = re.search(
    r"(?:under|below|less than)\s*(?:₹|rs\.?|inr)?\s*(\d+)",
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

    # Allergen recognition
    allergen_words = {
        "peanut": ["peanut", "peanuts"],
        "milk": ["milk"],
        "dairy": ["dairy"],
        "egg": ["egg", "eggs"],
        "gluten": ["gluten"],
        "soy": ["soy", "soya"],
        "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
        "tree_nut": ["tree nut", "tree nuts"]
    }

    allergy_phrases = [
        "allergic to",
        "allergy to",
        "allergies to",
        "cannot eat",
        "can't eat",
        "avoid",
        "without",
        "no"
    ]

    has_allergy_context = any(
        phrase in request for phrase in allergy_phrases
    )

    if has_allergy_context:
        for allergen, words in allergen_words.items():
            for word in words:
                pattern = rf"\b{re.escape(word)}\b"

                if re.search(pattern, request):
                    if allergen not in USER_PREFERENCES["allergens"]:
                        USER_PREFERENCES["allergens"].append(allergen)

    # IMPORTANT: Return the updated preferences
    return USER_PREFERENCES.copy()



def detect_allergy_conflict(request, preferences):
    """Check whether requested food mentions a declared allergen."""

    request = request.lower()

    allergen_words = {
        "peanut": ["peanut", "peanuts"],
        "milk": ["milk"],
        "dairy": ["dairy"],
        "egg": ["egg", "eggs"],
        "gluten": ["gluten"],
        "soy": ["soy"],
        "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
        "tree_nut": ["tree nut", "tree nuts"]
    }

    for allergen in preferences.get("allergens", []):
        words = allergen_words.get(allergen, [allergen])

        for word in words:
            if re.search(rf"\b{re.escape(word)}\b", request):
                return allergen

    return None


def reset_preferences():
    global USER_PREFERENCES

    USER_PREFERENCES = {
        "diet": "veg",
        "budget": 500,
        "min_spice": 1,
        "allergens": []
    }

    print("\nYour preferences have been reset!")
    print(json.dumps(USER_PREFERENCES, indent=4))


def update_preferences(request):
    global USER_PREFERENCES

    request = request.lower()

    budget_match = re.search(
    r"(?:to|under|below)\s*(?:₹|rs\.?|inr)?\s*(\d+)",
    request,
    re.IGNORECASE
)

    if "budget" in request and budget_match:
        USER_PREFERENCES["budget"] = int(budget_match.group(1))

    if "diet" in request:
        if "jain" in request:
            USER_PREFERENCES["diet"] = "jain"
        elif "nonveg" in request or "non-veg" in request:
            USER_PREFERENCES["diet"] = "nonveg"
        elif "eggetarian" in request:
            USER_PREFERENCES["diet"] = "eggetarian"
        elif "vegetarian" in request or "veg" in request:
            USER_PREFERENCES["diet"] = "veg"

    if "mild" in request or "not spicy" in request:
        USER_PREFERENCES["min_spice"] = 1
    elif "spicy" in request:
        USER_PREFERENCES["min_spice"] = 3

    allergen_words = {
        "peanut": ["peanut", "peanuts"],
        "milk": ["milk"],
        "dairy": ["dairy"],
        "egg": ["egg", "eggs"],
        "gluten": ["gluten"],
        "soy": ["soy", "soya"],
        "shellfish": ["shellfish", "prawn", "prawns", "shrimp"],
        "tree_nut": ["tree nut", "tree nuts"]
    }

    allergy_phrases = [
        "allergic to",
        "allergy to",
        "allergies to",
        "cannot eat",
        "can't eat"
    ]

    if any(phrase in request for phrase in allergy_phrases):
        for allergen, words in allergen_words.items():
            for word in words:
                if re.search(rf"\b{re.escape(word)}\b", request):
                    if allergen not in USER_PREFERENCES["allergens"]:
                        USER_PREFERENCES["allergens"].append(allergen)

    print("\nYour preferences have been updated!")
    print(json.dumps(USER_PREFERENCES, indent=4))


def get_tool_text(result):
    """Extract text from an MCP tool response."""

    if not result or not hasattr(result, "content"):
        return ""

    text_parts = []

    for content in result.content:
        if hasattr(content, "text"):
            text_parts.append(content.text)

    return "\n".join(text_parts)


def parse_tool_json(result, error_message):
    """Safely parse JSON returned by an MCP tool."""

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


async def show_cart(session, token):
    print("\nFetching your cart...")

    result = await session.call_tool(
        "view_cart",
        {"token": token}
    )

    if result.isError:
        print("Unable to fetch your cart.")
        print(get_tool_text(result))
        return

    cart = parse_tool_json(
        result,
        "Unable to read your cart."
    )

    if cart is not None:
        print("\n========== YOUR CART ==========")
        print(json.dumps(cart, indent=4))
        print("===============================")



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

    if result.isError:
        print("Unable to track your order.")
        print(get_tool_text(result))
        return

    order = parse_tool_json(
        result,
        "Unable to read order tracking details."
    )

    if order is not None:
        print("\n========== ORDER TRACKING ==========")
        print(json.dumps(order, indent=4))
        print("====================================")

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
        f"\nAre you sure you want to cancel order {order_id}? (yes/no): "
    ).strip().lower()

    if approval not in ["yes", "y"]:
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

    if result.isError:
        print("Unable to cancel the order.")
        print(get_tool_text(result))
        return

    order = parse_tool_json(
        result,
        "Unable to read the cancellation response."
    )

    if order is not None:
        print("\n========== CANCELLATION RESULT ==========")
        print(json.dumps(order, indent=4))
        print("=========================================")


async def preview_order(session, token):
    print("\nPreparing your order preview...")

    result = await session.call_tool(
        "preview_order",
        {"token": token}
    )

    if result.isError:
        print("Unable to preview your order.")
        print(get_tool_text(result))
        return

    preview = parse_tool_json(
        result,
        "Unable to read the order preview."
    )

    if preview is None:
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
        or float(preview.get("total", 0)) > 2000
    )

    if high_value:
        print("\nWARNING: This order is above Rs. 2,000.")

        high_value_approval = input(
            "Do you explicitly approve this high-value order? (yes/no): "
        ).strip().lower()

        if high_value_approval not in ["yes", "y"]:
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

        if approval_result.isError:
            print("High-value approval failed.")
            print(get_tool_text(approval_result))
            return

        approval_data = parse_tool_json(
            approval_result,
            "Unable to read the approval response."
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

    if approval not in ["yes", "y"]:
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

    if order_result.isError:
        print("Order placement failed.")
        print(get_tool_text(order_result))
        return

    order = parse_tool_json(
        order_result,
        "Unable to read the order result."
    )

    if order is not None:
        print("\n========== ORDER RESULT ==========")
        print(json.dumps(order, indent=4))
        print("==================================")


async def search_food(session, token, request):
    if not request:
        print("Please tell me what food you would like.")
        return

    preferences = understand_request(request)

    conflict = detect_allergy_conflict(request, preferences)

    if conflict:
        print(
            f"\nWarning: Your requested food may contain {conflict}, "
            "which you are allergic to."
        )

        choice = input(
            "Would you like me to find safe alternatives? (yes/no): "
        ).strip().lower()

        if choice not in ["yes", "y"]:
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

    if result.isError:
        print("Error while searching for dishes.")
        print(get_tool_text(result))
        return

    try:
        tool_text = get_tool_text(result)

        if not tool_text:
            print("Dish search returned an empty response.")
            return

        dishes = json.loads(tool_text)

        if isinstance(dishes, dict):
            if "error" in dishes:
                print("Dish search failed:", dishes["error"])
                return

            dishes = dishes.get(
                "dishes",
                dishes.get("results", [])
            )

        if not isinstance(dishes, list):
            print("Unexpected dish results format:")
            print(dishes)
            return

    except json.JSONDecodeError:
        print("Dish search response could not be decoded as JSON.")
        print("Actual tool response:")
        print(tool_text)
        return

    except Exception as e:
        print("Error reading dish results:", str(e))
        return

    if not dishes:
        print("\nNo dishes match all your safety preferences.")

        if preferences["allergens"]:
            print(
                "Your allergen restrictions were applied:",
                ", ".join(preferences["allergens"])
            )

        print("I will not recommend an unverified alternative.")
        return

    # Calculate estimated delivery time for each dish.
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
            dish["prep_minutes"], distance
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
                f"\nNo matching dishes can be estimated to arrive "
                f"within {max_eta} minutes."
            )
            print(
                "You can try a longer delivery time or a different request."
            )
            return

    # Final safety check: exclude dishes with blocked allergens.
    blocked_allergens = {
        item.strip().lower()
        for item in preferences.get("allergens", [])
        if isinstance(item, str)
    }

    safe_dishes = []

    for dish in dishes:
        raw_allergens = dish.get("allergens")

        # Reject dishes when allergen information is missing.
        if blocked_allergens and not raw_allergens:
            continue

        # Reject malformed allergen information.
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
            if dish["id"] == selected_id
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

    if confirmation not in ["yes", "y"]:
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

    if cart_result.isError:
        print("Unable to add the dish to your cart.")
        print(get_tool_text(cart_result))
        return

    print("\nCart response:")
    print(get_tool_text(cart_result))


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
        "http://127.0.0.1:8002/mcp"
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
                    print("\nYou can try these commands:")
                    print("- Find spicy vegetarian food under 300")
                    print("- Find food that arrives within 30 minutes")
                    print("- Show my cart")
                    print("- Preview my order")
                    print("- Track my order")
                    print("- Cancel my order")
                    print("- Reset preferences")
                    print("- Exit")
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

                    elif request in tracking_commands:
                        await track_order(session, token)

                    elif request.startswith("track order ") or request.startswith("track my order "):
                        order_id = request.split()[-1]
                    
                        await track_order(session, token, order_id)

                    elif request in preview_commands:
                        await preview_order(session, token)

                    elif request in tracking_commands:
                        await track_order(session, token)

                    
                    elif request in cancel_commands:
                        await cancel_order(session, token)

                    
                    elif request.startswith("cancel order ") or request.startswith("cancel my order "):
                        order_id = request.split()[-1]
                        await cancel_order(session, token, order_id)

                    elif needs_clarification(request):
                        ask_clarifying_question(request)

                    else:
                        await search_food(session, token, request)

                except Exception as error:
                    print("\nSomething went wrong while processing your request.")
                    print(f"Details: {error}")
                    traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
