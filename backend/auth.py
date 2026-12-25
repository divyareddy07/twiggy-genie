
import secrets
import json

from database.connection import get_connection
from database.models import create_tables


def create_user(diet, allergens, city, budget=500, address=""):
    create_tables()

    # Generate a secure random token
    token = secrets.token_urlsafe(32)

    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        """
        INSERT INTO users (token, diet, allergens, city, budget, address)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        (
            token,
            diet,
            json.dumps(allergens),
            city,
            budget,
            address
        )
    )

    connection.commit()
    connection.close()

    return {
        "token": token,
        "diet": diet,
        "allergens": allergens,
        "city": city,
        "budget": budget,
        "address": address
    }


def get_user_by_token(token):
    connection = get_connection()
    cursor = connection.cursor()

    cursor.execute(
        "SELECT * FROM users WHERE token = ?",
        (token,)
    )

    user = cursor.fetchone()
    connection.close()

    if user is None:
        return None

    user = dict(user)
    user["allergens"] = json.loads(user["allergens"])

    return user


def revoke_token(token):
    connection = get_connection()
    cursor = connection.cursor()

    new_token = secrets.token_urlsafe(32)

    cursor.execute(
        "UPDATE users SET token = ? WHERE token = ?",
        (new_token, token)
    )

    updated = cursor.rowcount > 0
    connection.commit()
    connection.close()

    return updated
