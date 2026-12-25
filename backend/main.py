
from fastapi import FastAPI, Query, Request
import os
import re
import json

from mcp import ClientSession
from mcp.client.streamable_http import streamablehttp_client
from pydantic import BaseModel

from database.connection import get_connection

from fastapi import Header, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from backend.cart import (
    add_to_cart,
    remove_from_cart,
    view_cart,
    preview_cart,
    place_order,
    track_order,
    cancel_order,
    approve_high_value_order,
    update_order_status
)

from backend.auth import create_user, get_user_by_token, revoke_token

from contextlib import asynccontextmanager
from mcp_server.server import mcp
from pathlib import Path
from fastapi.responses import FileResponse


mcp_app = mcp.streamable_http_app()


@asynccontextmanager
async def lifespan(app: FastAPI):
    async with mcp.session_manager.run():
        yield


app = FastAPI(
    title="Twiggy Genie API",
    lifespan=lifespan
)


security = HTTPBearer()


def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    token = credentials.credentials

    user = get_user_by_token(token)

    if user is None:
        raise HTTPException(
            status_code=401,
            detail="Invalid or expired token"
        )

    return user


def get_current_admin(
    user: dict = Depends(get_current_user)
):
    if user.get("role") != "admin":
        raise HTTPException(
            status_code=403,
            detail="Admin access required"
        )

    return user


class UserProfile(BaseModel):
    diet: str
    allergens: list[str] = []
    city: str
    address: str = ""
    budget: float = 500


class ChatRequest(BaseModel):
    message: str


@app.post("/api/eval/token")
def generate_token(profile: UserProfile):
    return create_user(
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget,
        address=profile.address
    )
@app.get("/api/profile")
def get_profile(current_user: dict = Depends(get_current_user)):
    return {
        "id": current_user["id"],
        "diet": current_user["diet"],
        "allergens": current_user["allergens"],
        "city": current_user["city"],
        "address": current_user["address"],
        "budget": current_user["budget"]
    }
@app.get("/")
def home():
    return {"message": "Welcome to Twiggy Genie!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}



@app.get("/restaurants")
def search_restaurants(
    city: str = Query(...),
    cuisine: str | None = Query(default=None),
    min_rating: float | None = Query(default=None, ge=0, le=5),
    price_band: int | None = Query(default=None, ge=1, le=3)
):
    connection = get_connection()
    cursor = connection.cursor()

    query = """
        SELECT id, name, city, cuisine, rating, is_open, price_band
        FROM restaurants
        WHERE LOWER(city) = LOWER(?)
    """
    params = [city]

    if cuisine:
        query += " AND LOWER(cuisine) = LOWER(?)"
        params.append(cuisine.strip())

    if min_rating is not None:
        query += " AND rating >= ?"
        params.append(min_rating)

    if price_band is not None:
        query += " AND price_band = ?"
        params.append(price_band)

    query += " ORDER BY rating DESC"

    cursor.execute(query, params)

    restaurants = [dict(row) for row in cursor.fetchall()]
    connection.close()

    return {
        "city": city,
        "total": len(restaurants),
        "restaurants": restaurants
    }


@app.get("/menu/{restaurant_id}")
def get_menu(restaurant_id: str):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT id, name, is_open FROM restaurants WHERE id = ?",
        (restaurant_id,)
    )

    restaurant = cursor.fetchone()

    if restaurant is None:
        connection.close()
        return {"error": "Restaurant not found"}

    if restaurant["is_open"] == 0:
        connection.close()
        return {
            "error": "This restaurant is currently closed. You cannot place an order."
        }

    cursor.execute(
        """
        SELECT id, restaurant_id, name, veg_type,
               jain_friendly, spice_level, allergens,
               price, prep_minutes, rating
        FROM dishes
        WHERE restaurant_id = ?
        """,
        (restaurant_id,)
    )

    dishes = [dict(row) for row in cursor.fetchall()]
    connection.close()

    return {
        "restaurant_id": restaurant_id,
        "total_dishes": len(dishes),
        "menu": dishes
    }


@app.get("/filter-dishes")
def filter_dishes(
    diet: str,
    restaurant_id: str | None = None,
    allergen: str = "",
    max_budget: float = 500,
    min_spice: int = 0,
    max_prep_minutes: int = 60
):
    connection = get_connection()
    cursor = connection.cursor()

    query = """
        SELECT *
        FROM dishes
        WHERE price <= ?
        AND spice_level >= ?
        AND prep_minutes <= ?
    """

    params = [max_budget, min_spice, max_prep_minutes]

    if restaurant_id:
        query += " AND restaurant_id = ?"
        params.append(restaurant_id)

    cursor.execute(query, params)
    all_dishes = cursor.fetchall()
    connection.close()

    filtered_dishes = []

    requested_allergens = {
        item.strip().lower()
        for item in allergen.split(",")
        if item.strip()
    }

    for dish in all_dishes:
        dish = dict(dish)

        if diet == "veg" and dish["veg_type"] != "veg":
            continue

        if diet == "jain" and (
            dish["veg_type"] != "veg"
            or not dish["jain_friendly"]
        ):
            continue

        if diet == "eggetarian" and dish["veg_type"] == "nonveg":
            continue

        try:
            dish_allergens = json.loads(dish["allergens"] or "[]")
        except (json.JSONDecodeError, TypeError):
            continue

        if requested_allergens:
            if not isinstance(dish_allergens, list) or not dish_allergens:
                continue

        dish_allergens = {
            item.strip().lower()
            for item in dish_allergens
            if isinstance(item, str)
        }

        if requested_allergens.intersection(dish_allergens):
            continue

        filtered_dishes.append(dish)

    return {
        "restaurant_id": restaurant_id,
        "diet": diet,
        "allergen_excluded": allergen,
        "max_budget": max_budget,
        "min_spice": min_spice,
        "max_prep_minutes": max_prep_minutes,
        "total_dishes": len(filtered_dishes),
        "dishes": filtered_dishes
    }


@app.post("/cart/add")
def add_cart_item(
    dish_id: str,
    quantity: int = 1,
    user: dict = Depends(get_current_user)
):
    result = add_to_cart(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


# Remove a dish or reduce its quantity from the cart.
@app.delete("/cart/{dish_id}")
def remove_cart_item(
    dish_id: str,
    quantity: int | None = Query(default=None, ge=1),
    user: dict = Depends(get_current_user)
):
    result = remove_from_cart(
        user_id=user["id"],
        dish_id=dish_id,
        quantity=quantity
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.get("/cart")
def get_cart(user: dict = Depends(get_current_user)):
    return view_cart(user_id=user["id"])


@app.get("/cart/preview")
def get_cart_preview(
    user: dict = Depends(get_current_user)
):
    result = preview_cart(user_id=user["id"])

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.post("/orders/confirm")
def confirm_order(
    confirmation_id: str,
    user: dict = Depends(get_current_user)
):
    result = place_order(
        user_id=user["id"],
        confirmation_id=confirmation_id
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.get("/orders/{order_id}")
def get_order_tracking(
    order_id: int,
    user: dict = Depends(get_current_user)
):
    result = track_order(
        user_id=user["id"],
        order_id=order_id
    )

    if "error" in result:
        raise HTTPException(
            status_code=404,
            detail=result["error"]
        )

    return result


@app.post("/orders/{order_id}/cancel")
def cancel_customer_order(
    order_id: int,
    user: dict = Depends(get_current_user)
):
    result = cancel_order(
        user_id=user["id"],
        order_id=order_id
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.put("/orders/{order_id}/status")
def change_order_status(
    order_id: int,
    new_status: str,
    user: dict = Depends(get_current_admin)
):
    result = update_order_status(
        user_id=user["id"],
        order_id=order_id,
        new_status=new_status
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.post("/api/token/revoke")
def revoke_current_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    user: dict = Depends(get_current_user)
):
    revoked = revoke_token(credentials.credentials)

    if not revoked:
        raise HTTPException(
            status_code=401,
            detail="Token could not be revoked"
        )

    return {
        "message": "Token revoked successfully"
    }


@app.post("/orders/approve-high-value")
def approve_high_value(
    confirmation_id: str,
    user: dict = Depends(get_current_user)
):
    result = approve_high_value_order(
        user_id=user["id"],
        confirmation_id=confirmation_id
    )

    if "error" in result:
        raise HTTPException(
            status_code=400,
            detail=result["error"]
        )

    return result


@app.get("/app", include_in_schema=False)
def web_app():
    frontend_file = (
        Path(__file__).resolve().parent.parent
        / "frontend"
        / "index.html"
    )

    return FileResponse(frontend_file)


# Chat session state, separated by user ID.
chat_sessions = {}


async def call_mcp_tool(token, tool_name, arguments=None):
    """Call an existing Twiggy Genie MCP tool."""

    port = os.environ.get("PORT", "8002")
    mcp_url = f"http://127.0.0.1:{port}/mcp"

    tool_arguments = {"token": token}

    if arguments:
        tool_arguments.update(arguments)

    async with streamablehttp_client(mcp_url) as (
        read_stream,
        write_stream,
        _
    ):
        async with ClientSession(read_stream, write_stream) as session:
            await session.initialize()

            result = await session.call_tool(
                tool_name,
                arguments=tool_arguments
            )

            if result.isError:
                raise Exception(f"MCP tool failed: {tool_name}")

            response_text = "\n".join(
                item.text
                for item in result.content
                if hasattr(item, "text")
            )

            try:
                return json.loads(response_text)
            except json.JSONDecodeError:
                return response_text


@app.post("/api/chat")
async def genie_chat(
    chat: ChatRequest,
    user: dict = Depends(get_current_user),
    credentials: HTTPAuthorizationCredentials = Depends(security)
):
    message = chat.message.strip()

    if not message:
        raise HTTPException(
            status_code=400,
            detail="Message cannot be empty."
        )

    user_id = user["id"]
    token = credentials.credentials

    session = chat_sessions.setdefault(user_id, {
        "candidates": [],
        "confirmation_id": None,
        "pending": None
    })

    session.setdefault("awaiting_order_id", None)
    tool_calls = []

    async def run_tool(tool_name, arguments=None):
        tool_calls.append({
            "tool": tool_name,
            "arguments": arguments or {},
            "status": "running"
        })

        try:
            result = await call_mcp_tool(
                token,
                tool_name,
                arguments
            )

            tool_calls[-1]["status"] = "success"
            return result

        except Exception as exc:
            tool_calls[-1]["status"] = "failed"

            raise HTTPException(
                status_code=502,
                detail=f"MCP tool {tool_name} failed: {str(exc)}"
            )

    lower_message = message.lower()

    yes_words = {
        "yes", "yes please", "confirm", "confirm order",
        "place order", "proceed", "go ahead", "okay", "ok"
    }

    no_words = {
        "no", "no thanks", "cancel", "stop", "not now",
        "don't", "do not"
    }

    # Handle pending order confirmation.
    if session["pending"]:
        if lower_message in no_words:
            session["pending"] = None
            session["confirmation_id"] = None

            return {
                "reply": "Okay. I have not placed the order.",
                "tool_calls": tool_calls,
                "cart": None
            }

        if lower_message in yes_words:
            confirmation_id = session["confirmation_id"]

            if session["pending"] == "approve_high_value":
                result = await run_tool(
                    "approve_high_value_order",
                    {"confirmation_id": confirmation_id}
                )

                if isinstance(result, dict) and result.get("error"):
                    session["pending"] = None
                    session["confirmation_id"] = None

                    return {
                        "reply": result["error"],
                        "tool_calls": tool_calls,
                        "cart": None
                    }

                session["pending"] = "place_order"

                return {
                    "reply": (
                        "Additional approval completed. "
                        "Please say yes again to place your order."
                    ),
                    "tool_calls": tool_calls,
                    "cart": None
                }

            if session["pending"] == "place_order":
                result = await run_tool(
                    "place_order",
                    {"confirmation_id": confirmation_id}
                )

                session["pending"] = None
                session["confirmation_id"] = None
                session["candidates"] = []

                cart = await run_tool("view_cart")

                return {
                    "reply": f"Order placed successfully: {result}",
                    "tool_calls": tool_calls,
                    "cart": cart
                }

        return {
            "reply": "Please reply yes to confirm or no to stop.",
            "tool_calls": tool_calls,
            "cart": None
        }

    # Handle an order ID supplied after a follow-up question.
    if session["awaiting_order_id"]:
        order_match = re.search(r"\b(\d+)\b", message)

        if not order_match:
            return {
                "reply": "Please enter a valid numeric order ID.",
                "tool_calls": tool_calls,
                "cart": None
            }

        order_id = int(order_match.group(1))
        action = session["awaiting_order_id"]
        session["awaiting_order_id"] = None

        tool_name = (
            "track_order" if action == "track"
            else "cancel_order"
        )

        result = await run_tool(
            tool_name,
            {"order_id": order_id}
        )

        if action == "track":
            reply = f"Order tracking details: {result}"
        else:
            reply = f"Order cancellation result: {result}"

        return {
            "reply": reply,
            "tool_calls": tool_calls,
            "cart": None
        }

    # Greeting and help.
    if lower_message in {"hi", "hello", "hey", "help"}:
        return {
            "reply": (
                "Welcome to Twiggy Genie! You can ask me to find food, "
                "show restaurants, add a dish by ID, view your cart, "
                "remove a dish from your cart, preview an order, "
                "track an order, or cancel an order."
            ),
            "tool_calls": tool_calls,
            "cart": None
        }

    # Remove an item from the cart.
    if "remove" in lower_message or "delete" in lower_message:
        dish_match = re.search(r"\bD\d+\b", message, re.IGNORECASE)

        if not dish_match:
            return {
                "reply": (
                    "Please provide the dish ID you want to remove, "
                    "for example: remove D0001."
                ),
                "tool_calls": tool_calls,
                "cart": None
            }

        dish_id = dish_match.group(0).upper()

        quantity_match = re.search(
            r"\b(?:quantity|qty|remove)\s*(\d+)\b",
            lower_message
        )

        arguments = {"dish_id": dish_id}

        if quantity_match:
            quantity = int(quantity_match.group(1))

            if quantity < 1 or quantity > 20:
                return {
                    "reply": "Choose a quantity between 1 and 20.",
                    "tool_calls": tool_calls,
                    "cart": None
                }

            arguments["quantity"] = quantity

        result = await run_tool(
            "remove_from_cart",
            arguments
        )

        cart = await run_tool("view_cart")

        return {
            "reply": f"Cart removal result: {result}",
            "tool_calls": tool_calls,
            "cart": cart
        }

    # Cancel an existing order.
    if "cancel" in lower_message:
        order_match = re.search(
            r"\border(?:\s+of)?\s*#?\s*(\d+)\b",
            lower_message
        )

        if not order_match:
            session["awaiting_order_id"] = "cancel"

            return {
                "reply": "Please provide an order ID.",
                "tool_calls": tool_calls,
                "cart": None
            }

        order_id = int(order_match.group(1))

        result = await run_tool(
            "cancel_order",
            {"order_id": order_id}
        )

        return {
            "reply": f"Order cancellation result: {result}",
            "tool_calls": tool_calls,
            "cart": None
        }

    # Track an existing order.
    if "track" in lower_message:
        order_match = re.search(
            r"\border(?:\s+of)?\s*#?\s*(\d+)\b",
            lower_message
        )

        if not order_match:
            session["awaiting_order_id"] = "track"

            return {
                "reply": "Please provide an order ID.",
                "tool_calls": tool_calls,
                "cart": None
            }

        order_id = int(order_match.group(1))

        result = await run_tool(
            "track_order",
            {"order_id": order_id}
        )

        return {
            "reply": f"Order tracking details: {result}",
            "tool_calls": tool_calls,
            "cart": None
        }

    # View cart.
    if "cart" in lower_message:
        cart = await run_tool("view_cart")

        return {
            "reply": f"Your current cart: {cart}",
            "tool_calls": tool_calls,
            "cart": cart
        }

    # Preview order.
    if any(phrase in lower_message for phrase in [
        "preview",
        "checkout",
        "place order",
        "confirm order",
        "order it",
        "order now",
        "proceed to order",
        "ready to order"
    ]):
        preview = await run_tool("preview_order")

        if isinstance(preview, dict) and preview.get("error"):
            return {
                "reply": preview["error"],
                "tool_calls": tool_calls,
                "cart": None
            }

        if not isinstance(preview, dict):
            return {
                "reply": f"Order preview: {preview}",
                "tool_calls": tool_calls,
                "cart": None
            }

        confirmation_id = preview.get("confirmation_id")

        if not confirmation_id:
            return {
                "reply": f"Order preview: {preview}",
                "tool_calls": tool_calls,
                "cart": None
            }

        session["confirmation_id"] = confirmation_id

        high_value = (
            preview.get("requires_extra_confirmation", False)
            or preview.get("high_value_order", False)
        )

        if high_value:
            session["pending"] = "approve_high_value"

            reply = (
                f"Order preview: {preview}\n"
                "This order is above ₹2,000. Say yes to approve it. "
                "I will ask for another confirmation before placing it."
            )
        else:
            session["pending"] = "place_order"

            reply = (
                f"Order preview: {preview}\n"
                "Say yes to place the order, or no to stop."
            )

        return {
            "reply": reply,
            "tool_calls": tool_calls,
            "cart": None
        }

    # Add a dish using its dish ID.
    dish_match = re.search(r"\bD\d+\b", message, re.IGNORECASE)

    if dish_match:
        dish_id = dish_match.group(0).upper()

        explicit_add = any(phrase in lower_message for phrase in [
            "add",
            "select",
            "choose"
        ])

        if (
            not explicit_add
            and lower_message.strip() != dish_id.lower()
        ):
            return {
                "reply": (
                    f"Do you want to add {dish_id} to your cart? "
                    f"Say 'add {dish_id}' to confirm."
                ),
                "tool_calls": tool_calls,
                "cart": None
            }

        quantity_match = re.search(
            r"\b(?:quantity|qty|add)\s*(\d+)\b",
            lower_message
        )

        quantity = int(quantity_match.group(1)) if quantity_match else 1

        if quantity < 1 or quantity > 20:
            return {
                "reply": "Choose a quantity between 1 and 20.",
                "tool_calls": tool_calls,
                "cart": None
            }

        result = await run_tool(
            "add_to_cart",
            {
                "dish_id": dish_id,
                "quantity": quantity
            }
        )

        cart = await run_tool("view_cart")

        return {
            "reply": f"Cart updated: {result}",
            "tool_calls": tool_calls,
            "cart": cart
        }

    # Show restaurants.
    if "restaurant" in lower_message:
        restaurants = await run_tool("search_restaurants")

        return {
            "reply": f"Restaurants in your city: {restaurants}",
            "tool_calls": tool_calls,
            "cart": None
        }

    # Search dishes using the user's saved profile.
    budget = float(user.get("budget") or 500)

    requested_budget = re.search(
        r"(?:under|below|less than|within)\s*₹?\s*(\d+)",
        lower_message
    )

    if requested_budget:
        budget = min(
            budget,
            float(requested_budget.group(1))
        )

    diet = user.get("diet") or "veg"

    if "jain" in lower_message:
        diet = "jain"
    elif "non veg" in lower_message or "non-veg" in lower_message:
        diet = "nonveg"
    elif "eggetarian" in lower_message:
        diet = "eggetarian"
    elif "vegetarian" in lower_message or "veg food" in lower_message:
        diet = "veg"

    dishes = await run_tool(
        "filter_dishes",
        {
            "diet": diet,
            "allergens": [],
            "max_budget": budget,
            "min_spice": 1,
            "max_prep_minutes": 60
        }
    )

    if not isinstance(dishes, list):
        return {
            "reply": f"Could not read dish results: {dishes}",
            "tool_calls": tool_calls,
            "cart": None
        }

    session["candidates"] = dishes[:20]

    if not dishes:
        reply = (
            f"No matching dishes found within your budget of ₹{budget:.0f}."
        )
    else:
        options = []

        for dish in dishes[:8]:
            dish_id = dish.get("id", dish.get("dish_id", ""))
            name = dish.get("name", "Unnamed dish")
            price = dish.get("price", "Price unavailable")
            restaurant = dish.get("restaurant_name", "")

            options.append(
                f"{dish_id}: {name} — ₹{price} ({restaurant})"
            )

        reply = (
            "Here are matching dishes:\n"
            + "\n".join(options)
            + "\n\nSend a dish ID to add it to your cart, "
            "for example D0001."
        )

    return {
        "reply": reply,
        "tool_calls": tool_calls,
        "cart": None
    }


app.mount("/", mcp_app)
