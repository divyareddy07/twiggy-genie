
import json
import secrets
import time

from database.connection import get_connection


def normalize_allergen(value):
    if not isinstance(value, str):
        return ""

    value = value.strip().lower()

    aliases = {
        "peanuts": "peanut"
    }

    return aliases.get(value, value)


def add_to_cart(user_id, dish_id, quantity=1):
    if quantity < 1:
        return {"error": "Quantity must be at least 1"}

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    )
    user = cursor.fetchone()

    if user is None:
        connection.close()
        return {"error": "User not found"}

    cursor.execute("""
        SELECT dishes.*, restaurants.is_open
        FROM dishes
        JOIN restaurants ON dishes.restaurant_id = restaurants.id
        WHERE dishes.id = ?
    """, (dish_id,))

    dish = cursor.fetchone()

    if dish is None:
        connection.close()
        return {"error": "Dish not found"}

    if dish["is_open"] == 0:
        connection.close()
        return {"error": "Restaurant is closed"}

    diet = user["diet"]

    if diet == "veg" and dish["veg_type"] != "veg":
        connection.close()
        return {
            "error": "This dish does not match your vegetarian diet"
        }

    if diet == "jain" and (
        dish["veg_type"] != "veg" or not dish["jain_friendly"]
    ):
        connection.close()
        return {"error": "This dish is not Jain-friendly"}

    if diet == "eggetarian" and dish["veg_type"] == "nonveg":
        connection.close()
        return {
            "error": "This dish does not match your eggetarian diet"
        }

    user_allergens = {
        normalize_allergen(item)
        for item in json.loads(user["allergens"] or "[]")
        if normalize_allergen(item)
    }

    dish_allergens = {
        normalize_allergen(item)
        for item in json.loads(dish["allergens"] or "[]")
        if normalize_allergen(item)
    }

    if user_allergens.intersection(dish_allergens):
        connection.close()
        return {
            "error": "This dish contains an allergen in your profile"
        }

    cursor.execute("""
        INSERT INTO cart_items (user_id, dish_id, quantity)
        VALUES (?, ?, ?)
        ON CONFLICT(user_id, dish_id)
        DO UPDATE SET quantity = quantity + excluded.quantity
    """, (user_id, dish_id, quantity))

    connection.commit()
    connection.close()

    return {
        "message": "Item added to cart successfully",
        "dish_id": dish_id,
        "quantity_added": quantity
    }


def view_cart(user_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT
            cart_items.dish_id,
            dishes.name,
            dishes.price,
            cart_items.quantity,
            dishes.price * cart_items.quantity AS subtotal
        FROM cart_items
        JOIN dishes ON cart_items.dish_id = dishes.id
        WHERE cart_items.user_id = ?
    """, (user_id,))

    items = [dict(row) for row in cursor.fetchall()]
    total = sum(item["subtotal"] for item in items)

    connection.close()

    return {
        "user_id": user_id,
        "items": items,
        "total": total
    }


def preview_cart(user_id):
    cart = view_cart(user_id)

    if not cart["items"]:
        return {"error": "Your cart is empty"}

    total = cart["total"]
    high_value_order = total > 2000

    confirmation_id = secrets.token_urlsafe(32)
    expires_at = time.time() + 300

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        INSERT INTO order_confirmations
        (confirmation_id, user_id, total, expires_at, high_value_approved)
        VALUES (?, ?, ?, ?, 0)
    """, (confirmation_id, user_id, total, expires_at))

    connection.commit()
    connection.close()

    return {
        "user_id": user_id,
        "items": cart["items"],
        "subtotal": total,
        "delivery_fee": 0,
        "total": total,
        "high_value_order": high_value_order,
        "requires_extra_confirmation": high_value_order,
        "confirmation_id": confirmation_id,
        "expires_in_seconds": 300,
        "message": (
            "High-value order: additional explicit confirmation required."
            if high_value_order
            else "Please review your cart and confirm before placing the order."
        )
    }


def place_order(user_id, confirmation_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE id = ?",
        (user_id,)
    )
    user = cursor.fetchone()

    if user is None:
        connection.close()
        return {"error": "User not found"}

    diet = user["diet"]

    user_allergens = {
        normalize_allergen(item)
        for item in json.loads(user["allergens"] or "[]")
        if normalize_allergen(item)
    }

    user_budget = float(user["budget"])

    cursor.execute("""
        SELECT * FROM order_confirmations
        WHERE confirmation_id = ? AND user_id = ?
    """, (confirmation_id, user_id))

    confirmation = cursor.fetchone()

    if confirmation is None:
        connection.close()
        return {"error": "Invalid confirmation ID"}

    if confirmation["used"]:
        connection.close()
        return {"error": "This confirmation has already been used"}

    if confirmation["expires_at"] < time.time():
        connection.close()
        return {"error": "Confirmation has expired"}

    cursor.execute("""
        SELECT
            cart_items.dish_id,
            cart_items.quantity,
            dishes.name,
            dishes.price,
            dishes.veg_type,
            dishes.jain_friendly,
            dishes.allergens,
            restaurants.is_open
        FROM cart_items
        JOIN dishes ON cart_items.dish_id = dishes.id
        JOIN restaurants ON dishes.restaurant_id = restaurants.id
        WHERE cart_items.user_id = ?
    """, (user_id,))

    items = cursor.fetchall()

    if not items:
        connection.close()
        return {"error": "Your cart is empty"}

    for item in items:
        veg_type = item["veg_type"]
        jain_friendly = item["jain_friendly"]

        if diet == "veg" and veg_type != "veg":
            connection.close()
            return {
                "error": "Diet violation: Vegetarian users can only order vegetarian food"
            }

        if diet == "jain" and (
            veg_type != "veg" or not jain_friendly
        ):
            connection.close()
            return {
                "error": "Diet violation: This dish is not Jain-friendly"
            }

        if diet == "eggetarian" and veg_type == "nonveg":
            connection.close()
            return {
                "error": "Diet violation: Eggetarian users cannot order non-vegetarian food"
            }

        dish_allergens = {
            normalize_allergen(allergen)
            for allergen in json.loads(item["allergens"] or "[]")
            if normalize_allergen(allergen)
        }

        matching_allergens = user_allergens & dish_allergens

        if matching_allergens:
            connection.close()
            return {
                "error": "Allergen violation: Dish contains restricted allergens",
                "allergens": list(matching_allergens)
            }

        if not item["is_open"]:
            connection.close()
            return {
                "error": "Restaurant is closed. Please remove this dish."
            }

    total = sum(
        item["price"] * item["quantity"]
        for item in items
    )

    if total > user_budget:
        connection.close()
        return {
            "error": (
                f"Order exceeds your saved budget of "
                f"Rs. {user_budget:.2f}."
            ),
            "budget": user_budget,
            "total": total
        }

    if abs(total - confirmation["total"]) > 0.01:
        connection.close()
        return {"error": "Cart changed. Please preview it again."}

    if total > 2000 and not confirmation["high_value_approved"]:
        connection.close()
        return {
            "error": "High-value order requires additional confirmation.",
            "requires_extra_confirmation": True
        }

    cursor.execute("""
        INSERT INTO orders (user_id, total, status)
        VALUES (?, ?, 'PLACED')
    """, (user_id, total))

    order_id = cursor.lastrowid

    for item in items:
        cursor.execute("""
            INSERT INTO order_items (order_id, dish_id, quantity, price)
            VALUES (?, ?, ?, ?)
        """, (
            order_id,
            item["dish_id"],
            item["quantity"],
            item["price"]
        ))

    cursor.execute("""
        UPDATE order_confirmations
        SET used = 1
        WHERE confirmation_id = ? AND user_id = ?
    """, (confirmation_id, user_id))

    cursor.execute(
        "DELETE FROM cart_items WHERE user_id = ?",
        (user_id,)
    )

    connection.commit()
    connection.close()

    return {
        "message": "Order placed successfully",
        "order_id": order_id,
        "total": total,
        "status": "PLACED"
    }


def track_order(user_id, order_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, user_id))

    order = cursor.fetchone()

    if order is None:
        connection.close()
        return {"error": "Order not found"}

    cursor.execute("""
        SELECT
            order_items.dish_id,
            dishes.name,
            order_items.quantity,
            order_items.price
        FROM order_items
        JOIN dishes ON order_items.dish_id = dishes.id
        WHERE order_items.order_id = ?
    """, (order_id,))

    items = [dict(row) for row in cursor.fetchall()]

    connection.close()

    return {
        "order_id": order["id"],
        "total": order["total"],
        "status": order["status"],
        "created_at": order["created_at"],
        "items": items
    }


def cancel_order(user_id, order_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM orders
        WHERE id = ? AND user_id = ?
    """, (order_id, user_id))

    order = cursor.fetchone()

    if order is None:
        connection.close()
        return {"error": "Order not found"}

    if order["status"] not in ["PLACED", "ACCEPTED"]:
        connection.close()
        return {
            "error": "Order cannot be cancelled at this stage"
        }

    cursor.execute("""
        UPDATE orders
        SET status = 'CANCELLED'
        WHERE id = ? AND user_id = ?
    """, (order_id, user_id))

    connection.commit()
    connection.close()

    return {
        "message": "Order cancelled successfully",
        "order_id": order_id,
        "status": "CANCELLED"
    }


def update_order_status(user_id, order_id, new_status):
    """
    Admin-only service function.
    Admin authorization is checked by the FastAPI endpoint.
    """

    allowed_statuses = [
        "ACCEPTED",
        "PREPARING",
        "OUT_FOR_DELIVERY",
        "DELIVERED"
    ]

    if new_status not in allowed_statuses:
        return {"error": "Invalid order status"}

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT status FROM orders WHERE id = ?",
        (order_id,)
    )

    order = cursor.fetchone()

    if order is None:
        connection.close()
        return {"error": "Order not found"}

    current_status = order["status"]

    transitions = {
        "PLACED": "ACCEPTED",
        "ACCEPTED": "PREPARING",
        "PREPARING": "OUT_FOR_DELIVERY",
        "OUT_FOR_DELIVERY": "DELIVERED"
    }

    if transitions.get(current_status) != new_status:
        connection.close()
        return {"error": "Invalid status transition"}

    cursor.execute(
        "UPDATE orders SET status = ? WHERE id = ?",
        (new_status, order_id)
    )

    connection.commit()
    connection.close()

    return {
        "order_id": order_id,
        "previous_status": current_status,
        "current_status": new_status,
        "message": "Order status updated successfully"
    }


def approve_high_value_order(user_id, confirmation_id):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute("""
        SELECT * FROM order_confirmations
        WHERE confirmation_id = ? AND user_id = ?
    """, (confirmation_id, user_id))

    confirmation = cursor.fetchone()

    if confirmation is None:
        connection.close()
        return {"error": "Invalid confirmation ID"}

    if confirmation["used"]:
        connection.close()
        return {"error": "This confirmation has already been used"}

    if confirmation["high_value_approved"]:
        connection.close()
        return {
            "message": "High-value order was already approved",
            "approved": True
        }

    if confirmation["expires_at"] < time.time():
        connection.close()
        return {"error": "Confirmation has expired"}

    if confirmation["total"] <= 2000:
        connection.close()
        return {
            "message": "Additional approval is not required"
        }

    cursor.execute("""
        UPDATE order_confirmations
        SET high_value_approved = 1
        WHERE confirmation_id = ? AND user_id = ?
    """, (confirmation_id, user_id))

    connection.commit()
    connection.close()

    return {
        "message": "High-value order approved successfully",
        "approved": True
    }


def remove_from_cart(user_id, dish_id, quantity=None):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT quantity
        FROM cart_items
        WHERE user_id = ? AND dish_id = ?
        """,
        (user_id, dish_id)
    )

    item = cursor.fetchone()

    if item is None:
        connection.close()
        return {"error": "This dish is not in your cart"}

    current_quantity = item["quantity"]

    if quantity is not None:
        if quantity < 1:
            connection.close()
            return {"error": "Quantity must be at least 1"}

        if quantity < current_quantity:
            new_quantity = current_quantity - quantity

            cursor.execute(
                """
                UPDATE cart_items
                SET quantity = ?
                WHERE user_id = ? AND dish_id = ?
                """,
                (new_quantity, user_id, dish_id)
            )

            connection.commit()
            connection.close()

            return {
                "message": "Cart quantity reduced successfully",
                "dish_id": dish_id,
                "quantity_removed": quantity,
                "remaining_quantity": new_quantity
            }

    cursor.execute(
        """
        DELETE FROM cart_items
        WHERE user_id = ? AND dish_id = ?
        """,
        (user_id, dish_id)
    )

    connection.commit()
    connection.close()

    return {
        "message": "Item removed from cart successfully",
        "dish_id": dish_id,
        "quantity_removed": current_quantity
    }
