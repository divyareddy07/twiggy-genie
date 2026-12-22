
from database.connection import get_connection

connection = get_connection()
cursor = connection.cursor()

cursor.execute("SELECT COUNT(*) FROM restaurants")
restaurant_count = cursor.fetchone()[0]

cursor.execute("SELECT COUNT(*) FROM dishes")
dish_count = cursor.fetchone()[0]

print("Total restaurants:", restaurant_count)
print("Total dishes:", dish_count)

connection.close()
