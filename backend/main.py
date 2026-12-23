
from fastapi import FastAPI, Query
from pydantic import BaseModel

from database.connection import get_connection
from fastapi import Header, HTTPException

from fastapi import Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from backend.cart import (
    add_to_cart,
    view_cart,
    preview_cart,
    place_order,
    track_order,
    cancel_order,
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
    budget: float = 500


@app.post("/api/eval/token")
def generate_token(profile: UserProfile):
    return create_user(
        diet=profile.diet,
        allergens=profile.allergens,
        city=profile.city,
        budget=profile.budget
    )


@app.get("/")
def home():
    return {"message": "Welcome to Twiggy Genie!"}


@app.get("/health")
def health_check():
    return {"status": "healthy"}


@app.get("/restaurants")
def search_restaurants(city: str = Query(...)):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT id, name, city, cuisine, rating, is_open, price_band
        FROM restaurants
        WHERE LOWER(city) = LOWER(?)
        """,
        (city,)
    )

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

import json


@app.get("/filter-dishes")
def filter_dishes(
    restaurant_id: str,
    diet: str,
    allergen: str = "",
    max_budget: float = 500,
    min_spice: int = 0,
    max_prep_minutes: int = 60
):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        SELECT *
        FROM dishes
        WHERE restaurant_id = ?
        AND price <= ?
        AND spice_level >= ?
        AND prep_minutes <= ?
        """,
        (restaurant_id, max_budget, min_spice, max_prep_minutes)
    )

    all_dishes = cursor.fetchall()
    connection.close()

    filtered_dishes = []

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

        dish_allergens = json.loads(dish["allergens"])

        if allergen.lower() in [
            item.lower() for item in dish_allergens
        ]:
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
        raise HTTPException(status_code=400, detail=result["error"])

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
        raise HTTPException(status_code=400, detail=result["error"])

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
        raise HTTPException(status_code=400, detail=result["error"])

    return result
@app.get("/app", include_in_schema=False)
def web_app():
    frontend_file = Path(__file__).resolve().parent.parent / "frontend" / "index.html"
    return FileResponse(frontend_file)
app.mount("/", mcp_app)


    
