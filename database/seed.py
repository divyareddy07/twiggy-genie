
import json
import sqlite3
from pathlib import Path

from database.connection import get_connection
from database.models import create_tables

# Locate the dataset folder
PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data" / "twiggy_genie_v1"


def load_json(filename):
    file_path = DATA_DIR / filename

    with open(file_path, "r", encoding="utf-8") as file:
        return json.load(file)


def seed_database():
    # Create tables first
    create_tables()

    # Read JSON files
    restaurants = load_json("restaurants.json")
    dishes = load_json("dishes.json")

    connection = get_connection()
    cursor = connection.cursor()

    # Insert restaurants
    for restaurant in restaurants:
        cursor.execute("""
            INSERT OR REPLACE INTO restaurants
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            restaurant["id"],
            restaurant["name"],
            restaurant["city"],
            restaurant["cuisine"],
            restaurant["description"],
            restaurant["lat"],
            restaurant["lng"],
            restaurant["rating"],
            restaurant["open_hours"],
            int(restaurant["is_open"]),
            restaurant["price_band"]
        ))

    # Insert dishes
    for dish in dishes:
        cursor.execute("""
            INSERT OR REPLACE INTO dishes
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            dish["id"],
            dish["restaurant_id"],
            dish["name"],
            dish["veg_type"],
            int(dish["jain_friendly"]),
            dish["spice_level"],
            json.dumps(dish["allergens"]),
            dish["price"],
            dish["prep_minutes"],
            dish["rating"]
        ))

    connection.commit()
    connection.close()

    print("Database created successfully!")
    print("Restaurants loaded:", len(restaurants))
    print("Dishes loaded:", len(dishes))


if __name__ == "__main__":
    seed_database()
