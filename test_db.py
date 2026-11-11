from database import get_db_connection

try:
    connection = get_db_connection()

    print("MySQL Connected Successfully!")

    connection.close()

except Exception as e:
    print("Database Error:", e)