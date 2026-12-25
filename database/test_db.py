import unittest

from database.connection import get_connection


class TestDatabase(unittest.TestCase):

    def test_database_connection(self):
        connection = get_connection()
        self.assertIsNotNone(connection)
        connection.close()

    def test_restaurants_exist(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM restaurants")
        count = cursor.fetchone()[0]
        connection.close()
        self.assertGreater(count, 0)

    def test_dishes_exist(self):
        connection = get_connection()
        cursor = connection.cursor()
        cursor.execute("SELECT COUNT(*) FROM dishes")
        count = cursor.fetchone()[0]
        connection.close()
        self.assertGreater(count, 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
