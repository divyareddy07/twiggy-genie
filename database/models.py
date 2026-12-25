
from database.connection import get_connection


def create_tables():
    connection = get_connection()
    cursor = connection.cursor()

    # 1. Restaurants table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS restaurants (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            cuisine TEXT,
            description TEXT,
            lat REAL,
            lng REAL,
            rating REAL,
            open_hours TEXT,
            is_open INTEGER DEFAULT 1,
            price_band INTEGER
        )
    """)

    # 2. Dishes table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS dishes (
            id TEXT PRIMARY KEY,
            restaurant_id TEXT NOT NULL,
            name TEXT NOT NULL,
            veg_type TEXT,
            jain_friendly INTEGER DEFAULT 0,
            spice_level INTEGER,
            allergens TEXT,
            price REAL,
            prep_minutes INTEGER,
            rating REAL,
            FOREIGN KEY (restaurant_id) REFERENCES restaurants(id)
        )
    """)

    # 3. Users table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            token TEXT UNIQUE NOT NULL,
            diet TEXT NOT NULL,
            allergens TEXT,
            city TEXT NOT NULL,
            address TEXT NOT NULL DEFAULT '',
            budget REAL DEFAULT 500,
            role TEXT NOT NULL DEFAULT 'customer'
        )
    """)

    # 4. Cart items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS cart_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL DEFAULT 1,
            UNIQUE(user_id, dish_id),
            FOREIGN KEY (user_id) REFERENCES users(id),
            FOREIGN KEY (dish_id) REFERENCES dishes(id)
        )
    """)

    # 5. Orders table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            total REAL NOT NULL,
            status TEXT DEFAULT 'PLACED',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # 6. Order items table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            dish_id TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(id),
            FOREIGN KEY (dish_id) REFERENCES dishes(id)
        )
    """)

    # 7. Order confirmations table
    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_confirmations (
            confirmation_id TEXT PRIMARY KEY,
            user_id INTEGER NOT NULL,
            total REAL NOT NULL,
            expires_at REAL NOT NULL,
            used INTEGER DEFAULT 0,
            high_value_approved INTEGER DEFAULT 0,
            FOREIGN KEY (user_id) REFERENCES users(id)
        )
    """)

    # Safely migrate existing order confirmations table
    confirmation_columns = [
        row[1]
        for row in cursor.execute(
            "PRAGMA table_info(order_confirmations)"
        ).fetchall()
    ]

    if "high_value_approved" not in confirmation_columns:
        cursor.execute("""
            ALTER TABLE order_confirmations
            ADD COLUMN high_value_approved INTEGER DEFAULT 0
        """)

    # Safely migrate existing users table
    user_columns = [
        row[1]
        for row in cursor.execute(
            "PRAGMA table_info(users)"
        ).fetchall()
    ]

    if "address" not in user_columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN address TEXT NOT NULL DEFAULT ''
        """)

    if "role" not in user_columns:
        cursor.execute("""
            ALTER TABLE users
            ADD COLUMN role TEXT NOT NULL DEFAULT 'customer'
        """)

    connection.commit()
    connection.close()

    print("All database tables created successfully!")


if __name__ == "__main__":
    create_tables()
