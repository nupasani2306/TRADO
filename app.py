from pathlib import Path
import sqlite3
from datetime import datetime
import os
from werkzeug.utils import secure_filename
from flask import Flask, abort, render_template, send_from_directory, request, jsonify

app = Flask(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_ROOT / "static"
PROFILE_PICS_DIR = PROJECT_ROOT / "static" / "profile_pictures"
DB_PATH = PROJECT_ROOT / "users.db"

# Create profile pictures directory if it doesn't exist
PROFILE_PICS_DIR.mkdir(parents=True, exist_ok=True)

# Configuration for file uploads
ALLOWED_EXTENSIONS = {'jpg', 'jpeg', 'png', 'gif', 'webp'}
MAX_FILE_SIZE = 5 * 1024 * 1024  # 5MB

# Database helper function
def get_db_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


@app.route("/")
def home():
    return render_template("home.html")


@app.route("/login")
def login():
    return render_template("login.html")


@app.route("/signup")
def signup():
    return render_template("signup.html")


@app.route("/browse-products")
def browse_products():
    return render_template("browse-products.html")


@app.route("/add-item")
def add_item():
    return render_template("add-item.html")


@app.route("/admin-dashboard")
def admin_dashboard():
    return render_template("admin-dashboard.html")


@app.route("/profile")
def profile():
    return render_template("profile.html")


@app.route("/screen1")
def screen1():
    return render_template("screen1.html")


# ========================================
# API ENDPOINTS - USER PROFILE
# ========================================
@app.route("/api/profile/<int:user_id>", methods=["GET"])
def get_profile(user_id):
    try:
        conn = get_db_connection()
        user = conn.execute(
            "SELECT id, username, email, first_name, last_name, phone, bio, address, city, zip_code, profile_picture, created_at FROM users WHERE id = ?",
            (user_id,)
        ).fetchone()
        conn.close()

        if user is None:
            return jsonify({"error": "User not found"}), 404

        return jsonify({
            "id": user["id"],
            "username": user["username"],
            "email": user["email"],
            "first_name": user["first_name"],
            "last_name": user["last_name"],
            "phone": user["phone"],
            "bio": user["bio"],
            "address": user["address"],
            "city": user["city"],
            "zip_code": user["zip_code"],
            "profile_picture": user["profile_picture"],
            "created_at": user["created_at"]
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>", methods=["PUT"])
def update_profile(user_id):
    try:
        data = request.get_json()
        conn = get_db_connection()

        conn.execute(
            """UPDATE users 
               SET first_name = ?, last_name = ?, phone = ?, bio = ?, 
                   address = ?, city = ?, zip_code = ?, updated_at = ?
               WHERE id = ?""",
            (
                data.get("first_name"),
                data.get("last_name"),
                data.get("phone"),
                data.get("bio"),
                data.get("address"),
                data.get("city"),
                data.get("zip_code"),
                datetime.now(),
                user_id
            )
        )
        conn.commit()
        conn.close()

        return jsonify({"message": "Profile updated successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>/picture", methods=["POST"])
def upload_profile_picture(user_id):
    try:
        if 'file' not in request.files:
            return jsonify({"error": "No file provided"}), 400

        file = request.files['file']
        if file.filename == '':
            return jsonify({"error": "No file selected"}), 400

        if not allowed_file(file.filename):
            return jsonify({"error": "Invalid file type. Allowed: jpg, jpeg, png, gif, webp"}), 400

        if len(file.read()) > MAX_FILE_SIZE:
            return jsonify({"error": "File size exceeds 5MB limit"}), 400
        
        file.seek(0)  # Reset file pointer

        # Secure the filename
        filename = secure_filename(f"user_{user_id}_{datetime.now().timestamp()}.{file.filename.rsplit('.', 1)[1].lower()}")
        file_path = PROFILE_PICS_DIR / filename
        file.save(file_path)

        # Update database with picture path
        picture_url = f"/assets/profile_pictures/{filename}"
        conn = get_db_connection()
        conn.execute(
            "UPDATE users SET profile_picture = ?, updated_at = ? WHERE id = ?",
            (picture_url, datetime.now(), user_id)
        )
        conn.commit()
        conn.close()

        return jsonify({"message": "Profile picture uploaded successfully", "picture_url": picture_url}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>/picture", methods=["DELETE"])
def delete_profile_picture(user_id):
    try:
        conn = get_db_connection()
        user = conn.execute("SELECT profile_picture FROM users WHERE id = ?", (user_id,)).fetchone()
        
        if user and user["profile_picture"]:
            # Extract filename from URL
            filename = user["profile_picture"].split('/')[-1]
            file_path = PROFILE_PICS_DIR / filename
            
            # Delete file if exists
            if file_path.exists():
                file_path.unlink()

            # Update database
            conn.execute(
                "UPDATE users SET profile_picture = NULL, updated_at = ? WHERE id = ?",
                (datetime.now(), user_id)
            )

        conn.commit()
        conn.close()

        return jsonify({"message": "Profile picture deleted successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500
# API ENDPOINTS - WISHLIST
# ========================================
@app.route("/api/wishlist/<int:user_id>", methods=["GET"])
def get_wishlist(user_id):
    try:
        conn = get_db_connection()
        items = conn.execute(
            """SELECT id, product_id, product_name, product_price, product_image, added_at 
               FROM wishlist 
               WHERE user_id = ? 
               ORDER BY added_at DESC""",
            (user_id,)
        ).fetchall()
        conn.close()

        wishlist = [
            {
                "id": item["id"],
                "product_id": item["product_id"],
                "product_name": item["product_name"],
                "product_price": item["product_price"],
                "product_image": item["product_image"],
                "added_at": item["added_at"]
            }
            for item in items
        ]

        return jsonify(wishlist), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/wishlist", methods=["POST"])
def add_to_wishlist():
    try:
        data = request.get_json()
        conn = get_db_connection()

        conn.execute(
            """INSERT INTO wishlist (user_id, product_id, product_name, product_price, product_image)
               VALUES (?, ?, ?, ?, ?)""",
            (
                data.get("user_id"),
                data.get("product_id"),
                data.get("product_name"),
                data.get("product_price"),
                data.get("product_image")
            )
        )
        conn.commit()
        conn.close()

        return jsonify({"message": "Item added to wishlist"}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/wishlist/<int:item_id>", methods=["DELETE"])
def remove_from_wishlist(item_id):
    try:
        conn = get_db_connection()
        conn.execute("DELETE FROM wishlist WHERE id = ?", (item_id,))
        conn.commit()
        conn.close()

        return jsonify({"message": "Item removed from wishlist"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/wishlist/check/<int:user_id>/<product_id>", methods=["GET"])
def check_wishlist(user_id, product_id):
    try:
        conn = get_db_connection()
        item = conn.execute(
            "SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user_id, product_id)
        ).fetchone()
        conn.close()

        return jsonify({"in_wishlist": item is not None}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/assets/<path:filename>")
def static_assets(filename: str):
    static_path = STATIC_DIR / filename
    if static_path.exists() and static_path.is_file():
        return send_from_directory(STATIC_DIR, filename)

    # Backward compatibility for non-image assets still in project root.
    root_path = PROJECT_ROOT / filename
    if root_path.exists() and root_path.is_file():
        return send_from_directory(PROJECT_ROOT, filename)

    abort(404)


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False)
