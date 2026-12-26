import mysql.connector
from mysql.connector import Error


def get_db_connection():
    """Open and return a connection to the local farmbridge database."""
    try:
        connection = mysql.connector.connect(
            host="localhost",
            port=3306,
            user="root",
            password="",
            database="farmbridge",
        )
        return connection
    except Error as error:
        print(f"Database connection failed: {error}")
        return None