

import json
import os

from mcp.server.fastmcp import FastMCP
from database.connection import get_connection
from backend.auth import get_user_by_token
from backend.cart import (
    add_to_cart,
    remove_from_cart,
    view_cart,
    preview_cart,
    place_order,
    approve_high_value_order as approve_high_value_order_backend,
    track_order,
    cancel_order
)



# Create MCP server
mcp = FastMCP(
    "Twiggy Genie",
    host="0.0.0.0",
    port=int(os.environ.get("PORT", 8001))
)



@mcp.tool()
def search_restaurants(
    token: str,
    cuisine: str = "",
    min_rating: float = 0,
    price_band: int = 0
) -> str:
    """Search restaurants in the user's city with optional cuisine, rating and price filters."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    if min_rating < 0 or min_rating > 5:
        return "Error: Minimum rating must be between 0 and 5."

    if price_band not in (0, 1, 2, 3):
        return "Error: Price band must be 1, 2, or 3."

    connection = get_connection()
    cursor = connection.cursor()

    query = """
        SELECT id, name, city, cuisine, rating, is_open, price_band
        FROM restaurants
        WHERE LOWER(city) = LOWER(?)
    """
    params = [user["city"]]

    if cuisine.strip():
        query += " AND LOWER(cuisine) = LOWER(?)"
        params.append(cuisine.strip())

    if min_rating > 0:
        query += " AND rating >= ?"
        params.append(min_rating)

    if price_band > 0:
        query += " AND price_band = ?"
        params.append(price_band)

    query += " ORDER BY rating DESC"

    cursor.execute(query, params)

    restaurants = [dict(row) for row in cursor.fetchall()]
    connection.close()

    return json.dumps(restaurants, indent=2)


@mcp.tool()
def get_menu(token: str, restaurant_id: str) -> str:
    """Get the menu of an open restaurant."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id, name, is_open FROM restaurants WHERE id = ?",
        (restaurant_id,)
    )
    restaurant = cursor.fetchone()

    if restaurant is None:
        connection.close()
        return "Error: Restaurant not found."

    if not restaurant["is_open"]:
        connection.close()
        return "Error: This restaurant is currently closed."

    cursor.execute(
        """
        SELECT id, name, veg_type, jain_friendly,
               spice_level, allergens, price, prep_minutes, rating
        FROM dishes
        WHERE restaurant_id = ?
        """,
        (restaurant_id,)
    )

    dishes = [dict(row) for row in cursor.fetchall()]
    connection.close()

    for dish in dishes:
        dish["allergens"] = json.loads(dish["allergens"])

    return json.dumps({
        "restaurant": restaurant["name"],
        "dishes": dishes
    }, indent=2)


@mcp.tool()
def filter_dishes(
    token: str,
    diet: str = "",
    allergens: list[str] | None = None,
    max_budget: float = 500,
    min_spice: int = 1,
    max_prep_minutes: int = 60
) -> str:
    """Find suitable dishes while enforcing dietary and allergen restrictions."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    profile_diet = user["diet"].lower()
    requested_diet = diet.lower().strip()

    allowed_types = {
        "veg": {"veg"},
        "jain": {"veg"},
        "eggetarian": {"veg", "egg"},
        "nonveg": {"veg", "egg", "nonveg"}
    }

    if profile_diet not in allowed_types:
        return "Error: Invalid diet in user profile."

    if requested_diet and requested_diet not in allowed_types:
        return "Error: Invalid requested diet."

    # Never weaken saved dietary restrictions.
    allowed = allowed_types[profile_diet]

    if requested_diet:
        allowed = allowed.intersection(
            allowed_types[requested_diet]
        )

    if not allowed:
        return json.dumps([])

    jain_required = (
        profile_diet == "jain" or requested_diet == "jain"
    )

    if max_budget < 0 or min_spice < 1 or min_spice > 5:
        return "Error: Invalid budget or spice level."

    if max_prep_minutes < 1:
        return "Error: Preparation time must be positive."

    # Enforce saved user budget.
    budget = min(float(user["budget"]), max_budget)

    # Combine saved allergens with request allergens.
    blocked_allergens = {
        item.lower() for item in user["allergens"]
    }

    if allergens:
        blocked_allergens.update(
            item.lower() for item in allergens
        )

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT
            dishes.id,
            dishes.name,
            dishes.veg_type,
            dishes.jain_friendly,
            dishes.spice_level,
            dishes.allergens,
            dishes.price,
            dishes.prep_minutes,
            dishes.rating,
            restaurants.id AS restaurant_id,
            restaurants.name AS restaurant_name,
            restaurants.lat AS restaurant_lat,
            restaurants.lng AS restaurant_lng
        FROM dishes
        JOIN restaurants
            ON dishes.restaurant_id = restaurants.id
        WHERE restaurants.city = ?
          AND restaurants.is_open = 1
          AND dishes.price <= ?
          AND dishes.spice_level >= ?
          AND dishes.prep_minutes <= ?
        """,
        (
            user["city"],
            budget,
            min_spice,
            max_prep_minutes
        )
    )

    rows = cursor.fetchall()
    connection.close()

    matching_dishes = []

    for row in rows:
        dish = dict(row)

        # Safely read allergen information.
        try:
            raw_allergens = dish.get("allergens")
            dish_allergens_list = json.loads(raw_allergens or "[]")

            if not isinstance(dish_allergens_list, list):
                dish_allergens_list = []
        except (json.JSONDecodeError, TypeError):
            dish_allergens_list = []

        # Fail closed when allergy information is missing.
        if blocked_allergens and not dish_allergens_list:
            continue

        dish_allergens = {
            item.strip().lower()
            for item in dish_allergens_list
            if isinstance(item, str)
        }

        if dish["veg_type"] not in allowed:
            continue

        if jain_required and not dish["jain_friendly"]:
            continue

        if blocked_allergens.intersection(dish_allergens):
            continue

        dish["allergens"] = dish_allergens_list
        matching_dishes.append(dish)


    return json.dumps(matching_dishes, indent=2)


@mcp.tool(name="add_to_cart")
def add_dish_to_cart(
    token: str,
    dish_id: str,
    quantity: int = 1
) -> str:
    """Add a dish after dietary and allergen checks."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = add_to_cart(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity
    )

    return json.dumps(result, indent=2)
@mcp.tool(name="remove_from_cart")
def remove_user_cart_item(
    token: str,
    dish_id: str,
    quantity: int | None = None
) -> str:
    """Remove a dish or reduce its quantity in the authenticated user's cart."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = remove_from_cart(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity
    )

    return json.dumps(result, indent=2)

@mcp.tool(name="view_cart")
def view_user_cart(token: str) -> str:
    """View the authenticated user's cart."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = view_cart(user_id=user["id"])

    return json.dumps(result, indent=2)



@mcp.tool()
def preview_order(token: str) -> str:
    """Preview the cart and generate an order confirmation ID."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = preview_cart(user_id=user["id"])

    return json.dumps(result, indent=2)


@mcp.tool()
def approve_high_value_order(
    token: str,
    confirmation_id: str
) -> str:
    """Record explicit approval for an order above Rs. 2000."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = approve_high_value_order_backend(
        user_id=user["id"],
        confirmation_id=confirmation_id
    )

    return json.dumps(result, indent=2)


@mcp.tool(name="place_order")
def place_user_order(
    token: str,
    confirmation_id: str
) -> str:
    """Place an order using a valid confirmation ID."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = place_order(
        user_id=user["id"],
        confirmation_id=confirmation_id
    )

    return json.dumps(result, indent=2)


@mcp.tool(name="track_order")
def track_user_order(token: str, order_id: int) -> str:
    """Track an order belonging to the authenticated user."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = track_order(
        user_id=user["id"],
        order_id=order_id
    )

    return json.dumps(result, indent=2)


@mcp.tool(name="cancel_order")
def cancel_user_order(token: str, order_id: int) -> str:
    """Cancel an order belonging to the authenticated user."""

    user = get_user_by_token(token)

    if user is None:
        return "Error: Invalid or expired token."

    result = cancel_order(
        user_id=user["id"],
        order_id=order_id
    )

    return json.dumps(result, indent=2)


if __name__ == "__main__":
    mcp.run(transport="streamable-http")
