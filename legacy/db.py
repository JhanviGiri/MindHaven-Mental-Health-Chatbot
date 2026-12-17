import mysql.connector
from mysql.connector import errorcode
import hashlib


config = {
    'user': 'root',
    'password': '<REDACTED - moved to env>',
    'host': 'localhost',  # Fixed: host should NOT include the port
    'port': 3306,          # Added port separately
    'database': 'mental_health_chatbot',
    'raise_on_warnings': True
}



def get_connection():
    try:
        conn = mysql.connector.connect(**config)
        return conn
    except mysql.connector.Error as err:
        print(f"Connection error: {err}")
        return None



def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()



def add_user(username, password):
    conn = get_connection()
    if conn is None:
        print("Database connection failed.")
        return False
    cursor = conn.cursor()
    try:
        cursor.execute("INSERT INTO users (username, password) VALUES (%s, %s)",
                       (username, hash_password(password)))
        conn.commit()
        return True
    except mysql.connector.IntegrityError as e:
        print(f"Integrity error: {e}")
        return False
    except mysql.connector.Error as e:
        print(f"Database error: {e}")
        return False
    finally:
        cursor.close()
        conn.close()



def verify_user(username, password):
    conn = get_connection()
    if conn is None:
        print("Database connection failed.")
        return False
    cursor = conn.cursor()
    try:
        cursor.execute("SELECT password FROM users WHERE username = %s", (username,))
        result = cursor.fetchone()
        if result:
            return hash_password(password) == result[0]
        return False
    except mysql.connector.Error as e:
        print(f"Database error during verification: {e}")
        return False
    finally:
        cursor.close()
        conn.close()
