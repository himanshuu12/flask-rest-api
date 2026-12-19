
import os
import logging

import mysql.connector
from mysql.connector import Error, IntegrityError
from dotenv import load_dotenv
from flask import Flask, jsonify, request


# Load environment variables
load_dotenv()

app = Flask(__name__)


# Logging configuration
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s"
)

logger = logging.getLogger(__name__)


# Validate required environment variables
REQUIRED_ENV_VARS = [
    "DB_HOST",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD"
]

missing_vars = [
    var for var in REQUIRED_ENV_VARS
    if not os.getenv(var)
]

if missing_vars:
    raise RuntimeError(
        f"Missing required environment variables: {', '.join(missing_vars)}"
    )


# Database connection
def get_db_connection():
    return mysql.connector.connect(
        host=os.getenv("DB_HOST"),
        port=int(os.getenv("DB_PORT", 3306)),
        database=os.getenv("DB_NAME"),
        user=os.getenv("DB_USER"),
        password=os.getenv("DB_PASSWORD"),
        connection_timeout=5
    )


# Home endpoint
@app.route("/", methods=["GET"])
def home():
    return jsonify({
        "message": "Welcome to our DevOps REST API",
        "status": "Application is running"
    }), 200


# Health check endpoint
@app.route("/health", methods=["GET"])
def health_check():
    connection = None

    try:
        connection = get_db_connection()

        return jsonify({
            "status": "healthy",
            "database": "connected"
        }), 200

    except Error:
        logger.exception("Database connection failed during health check")

        return jsonify({
            "status": "unhealthy",
            "database": "disconnected"
        }), 503

    finally:
        if connection and connection.is_connected():
            connection.close()


# Create a new user
@app.route("/users", methods=["POST"])
def create_user():
    data = request.get_json(silent=True)

    if not isinstance(data, dict):
        return jsonify({
            "error": "Request body must contain valid JSON"
        }), 400

    name = data.get("name")
    email = data.get("email")

    if not isinstance(name, str) or not name.strip():
        return jsonify({"error": "Name is required"}), 400

    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "Email is required"}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor()

        query = """
            INSERT INTO users (name, email)
            VALUES (%s, %s)
        """

        cursor.execute(query, (name.strip(), email.strip()))
        connection.commit()

        return jsonify({
            "message": "User created successfully",
            "user": {
                "id": cursor.lastrowid,
                "name": name.strip(),
                "email": email.strip()
            }
        }), 201

    except IntegrityError:
        return jsonify({"error": "Email already exists"}), 409

    except Error:
        logger.exception("Database operation failed while creating user")
        return jsonify({"error": "Database operation failed"}), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Get all users
@app.route("/users", methods=["GET"])
def get_users():
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, email FROM users ORDER BY id"
        )

        users = cursor.fetchall()
        return jsonify(users), 200

    except Error:
        logger.exception("Database operation failed while retrieving users")
        return jsonify({"error": "Database operation failed"}), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Get a user by ID
@app.route("/users/<int:user_id>", methods=["GET"])
def get_user(user_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        if user is None:
            return jsonify({"error": "User not found"}), 404

        return jsonify(user), 200

    except Error:
        logger.exception("Database operation failed while retrieving user")
        return jsonify({"error": "Database operation failed"}), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Update a user
@app.route("/users/<int:user_id>", methods=["PATCH"])
def update_user(user_id):
    data = request.get_json(silent=True)

    if not isinstance(data, dict) or not data:
        return jsonify({
            "error": "Provide valid JSON data to update"
        }), 400

    updates = {}

    if "name" in data:
        if not isinstance(data["name"], str) or not data["name"].strip():
            return jsonify({"error": "Name cannot be empty"}), 400
        updates["name"] = data["name"].strip()

    if "email" in data:
        if not isinstance(data["email"], str) or not data["email"].strip():
            return jsonify({"error": "Email cannot be empty"}), 400
        updates["email"] = data["email"].strip()

    if not updates:
        return jsonify({"error": "No valid fields provided"}), 400

    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id FROM users WHERE id = %s",
            (user_id,)
        )

        if cursor.fetchone() is None:
            return jsonify({"error": "User not found"}), 404

        set_clause = ", ".join(
            f"{column} = %s" for column in updates
        )

        values = list(updates.values()) + [user_id]

        cursor.execute(
            f"UPDATE users SET {set_clause} WHERE id = %s",
            values
        )

        connection.commit()

        cursor.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (user_id,)
        )

        updated_user = cursor.fetchone()

        return jsonify({
            "message": "User updated successfully",
            "user": updated_user
        }), 200

    except IntegrityError:
        return jsonify({"error": "Email already exists"}), 409

    except Error:
        logger.exception("Database operation failed while updating user")
        return jsonify({"error": "Database operation failed"}), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Delete a user
@app.route("/users/<int:user_id>", methods=["DELETE"])
def delete_user(user_id):
    connection = None
    cursor = None

    try:
        connection = get_db_connection()
        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            "SELECT id, name, email FROM users WHERE id = %s",
            (user_id,)
        )

        user = cursor.fetchone()

        if user is None:
            return jsonify({"error": "User not found"}), 404

        cursor.execute(
            "DELETE FROM users WHERE id = %s",
            (user_id,)
        )

        connection.commit()

        return jsonify({
            "message": "User deleted successfully",
            "user": user
        }), 200

    except Error:
        logger.exception("Database operation failed while deleting user")
        return jsonify({"error": "Database operation failed"}), 500

    finally:
        if cursor:
            cursor.close()

        if connection and connection.is_connected():
            connection.close()


# Application entry point
if __name__ == "__main__":
    logger.info("Flask application starting")

    from waitress import serve

    serve(app, host="0.0.0.0", port=5000)
