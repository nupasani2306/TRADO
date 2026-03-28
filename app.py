from pathlib import Path
import sqlite3
from datetime import datetime
import re
from werkzeug.utils import secure_filename
from flask import Flask, abort, render_template, send_from_directory, request, jsonify, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "trado-dev-secret-key"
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


def check_login(identifier: str, password: str):
    """Return matching user row when credentials are valid, else None."""
    columns = get_users_table_columns()
    password_col = "password" if "password" in columns else "password_hash" if "password_hash" in columns else None
    if not password_col or "email" not in columns:
        raise sqlite3.Error("users table is missing required login columns")

    if "username" in columns:
        query = f"""
        SELECT id, username, email
        FROM users
        WHERE (email = ? OR username = ?) AND {password_col} = ?
        LIMIT 1
        """
        params = (identifier, identifier, password)
    else:
        query = f"""
        SELECT id, email
        FROM users
        WHERE email = ? AND {password_col} = ?
        LIMIT 1
        """
        params = (identifier, password)

    conn = get_db_connection()
    user = conn.execute(query, params).fetchone()
    conn.close()
    return user


def get_users_table_columns() -> set[str]:
    conn = get_db_connection()
    rows = conn.execute("PRAGMA table_info(users)").fetchall()
    conn.close()
    return {row["name"] for row in rows}


def ensure_profile_columns() -> set[str]:
    """Ensure legacy SQLite users table has columns needed by profile pages."""
    required_columns = {
        "first_name": "TEXT",
        "last_name": "TEXT",
        "email": "TEXT",
        "phone": "TEXT",
        "bio": "TEXT",
        "address": "TEXT",
        "city": "TEXT",
        "zip_code": "TEXT",
        "profile_picture": "TEXT",
        "updated_at": "DATETIME",
    }

    existing_columns = get_users_table_columns()
    missing_columns = [col for col in required_columns if col not in existing_columns]

    if missing_columns:
        conn = get_db_connection()
        try:
            for col in missing_columns:
                conn.execute(f"ALTER TABLE users ADD COLUMN {col} {required_columns[col]}")
            conn.commit()
        finally:
            conn.close()

    return get_users_table_columns()


def ensure_wishlist_table() -> None:
    """Ensure wishlist table exists for environments using an older DB file."""
    conn = get_db_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS wishlist (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                product_id TEXT NOT NULL,
                product_name TEXT NOT NULL,
                product_price REAL,
                product_image TEXT,
                added_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def ensure_complaints_table() -> None:
    """Ensure complaints table exists for admin complaint management."""
    conn = get_db_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS complaints (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                complaint_code TEXT UNIQUE,
                user_id INTEGER NOT NULL,
                complaint_type TEXT NOT NULL DEFAULT 'other',
                title TEXT,
                complaint_text TEXT NOT NULL,
                priority TEXT NOT NULL DEFAULT 'medium',
                status TEXT NOT NULL DEFAULT 'open',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                resolved_at DATETIME,
                FOREIGN KEY (user_id) REFERENCES users (id) ON DELETE CASCADE
            )
            """
        )
        conn.commit()
    finally:
        conn.close()


def is_admin_session() -> bool:
    return (session.get("username") or "").strip().lower() == "admin"


def get_user_by_email(email: str):
    columns = get_users_table_columns()
    if "email" not in columns:
        raise sqlite3.Error("users table is missing email column")

    select_cols = "id, email"
    if "username" in columns:
        select_cols = "id, username, email"

    conn = get_db_connection()
    user = conn.execute(
        f"SELECT {select_cols} FROM users WHERE email = ? LIMIT 1",
        (email,),
    ).fetchone()
    conn.close()
    return user


def username_exists(username: str) -> bool:
    columns = get_users_table_columns()
    if "username" not in columns:
        return False

    conn = get_db_connection()
    row = conn.execute(
        "SELECT 1 FROM users WHERE username = ? LIMIT 1",
        (username,),
    ).fetchone()
    conn.close()
    return row is not None


def build_unique_username(first_name: str, last_name: str, email: str) -> str:
    name_part = re.sub(r"[^a-z0-9]", "", f"{first_name}{last_name}".lower())
    email_part = re.sub(r"[^a-z0-9]", "", email.split("@")[0].lower())
    base = name_part or email_part or "user"

    if not username_exists(base):
        return base

    suffix = 1
    while username_exists(f"{base}{suffix}"):
        suffix += 1
    return f"{base}{suffix}"


def create_user(form_data: dict):
    available_columns = get_users_table_columns()
    password_col = "password" if "password" in available_columns else "password_hash" if "password_hash" in available_columns else None
    if not password_col:
        raise sqlite3.Error("users table is missing password/password_hash column")

    username = None
    if "username" in available_columns:
        username = build_unique_username(
            form_data["first_name"],
            form_data["last_name"],
            form_data["email"],
        )

    candidate_values = {
        "email": form_data["email"],
        password_col: form_data["password"],
        "first_name": form_data["first_name"],
        "last_name": form_data["last_name"],
        "phone": form_data["phone"],
        "address": form_data["address"],
        "city": form_data["city"],
        "zip_code": form_data["zip_code"],
        "updated_at": datetime.now(),
    }
    if username is not None:
        candidate_values["username"] = username

    insert_columns = [col for col in candidate_values if col in available_columns]
    insert_values = [candidate_values[col] for col in insert_columns]

    if "email" not in insert_columns or password_col not in insert_columns:
        raise sqlite3.Error("users table is missing required columns for signup")

    placeholders = ", ".join(["?"] * len(insert_columns))
    columns_sql = ", ".join(insert_columns)

    conn = get_db_connection()
    cursor = conn.execute(
        f"INSERT INTO users ({columns_sql}) VALUES ({placeholders})",
        insert_values,
    )
    conn.commit()
    user_id = cursor.lastrowid
    conn.close()
    return user_id, (username or form_data["email"])

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS


def normalize_profile_picture_url(picture_value: str | None) -> str | None:
    if not picture_value:
        return None

    value = str(picture_value).strip()
    if not value:
        return None

    if value.startswith(("http://", "https://", "data:")):
        return value

    if value.startswith("/"):
        return value

    if value.startswith("assets/"):
        return f"/{value}"

    if value.startswith("profile_pictures/"):
        return f"/assets/{value}"

    # Legacy fallback where only filename may be stored.
    return f"/assets/profile_pictures/{value}"


@app.route("/")
def home():
    current_user_id = session.get("user_id")
    return render_template("home.html", current_user_id=current_user_id)


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "GET":
        current_user_id = session.get("user_id")
        return render_template("login.html", error_message=None, current_user_id=current_user_id)

    identifier = request.form.get("email", "").strip()
    password = request.form.get("password", "")

    if not identifier or not password:
        current_user_id = session.get("user_id")
        return render_template(
            "login.html",
            error_message="Please enter both username/email and password.",
            current_user_id=current_user_id
        )

    # Allow fixed admin credentials to always access admin dashboard.
    normalized_identifier = identifier.strip().lower()
    normalized_password = password.strip()
    if normalized_identifier == "admin" and normalized_password.lower() == "admin@123":
        admin_user_id = -1
        try:
            columns = get_users_table_columns()
            if "username" in columns:
                conn = get_db_connection()
                admin_row = conn.execute(
                    "SELECT id FROM users WHERE lower(username) = 'admin' LIMIT 1"
                ).fetchone()
                conn.close()
                if admin_row:
                    admin_user_id = admin_row["id"]
        except sqlite3.Error:
            admin_user_id = -1

        session["user_id"] = admin_user_id
        session["username"] = "admin"
        return redirect(url_for("admin_dashboard"))

    try:
        user = check_login(identifier, password)
    except sqlite3.Error:
        current_user_id = session.get("user_id")
        return render_template(
            "login.html",
            error_message="Database error while logging in. Please try again.",
            current_user_id=current_user_id
        )

    if not user:
        current_user_id = session.get("user_id")
        return render_template(
            "login.html",
            error_message="Invalid username/email or password.",
            current_user_id=current_user_id
        )

    session["user_id"] = user["id"]
    session["username"] = user["username"] if "username" in user.keys() else user["email"]

    identity = (session.get("username") or "").lower()
    if identity == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("dashboard"))


@app.route("/dashboard")
def dashboard():
    if not session.get("user_id"):
        return redirect(url_for("login"))
    current_user_id = session.get("user_id")
    return render_template("home.html", current_user_id=current_user_id)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("login"))


@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "GET":
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message=None, current_user_id=current_user_id)

    first_name = request.form.get("firstName", "").strip()
    last_name = request.form.get("lastName", "").strip()
    email = request.form.get("email", "").strip().lower()
    phone = request.form.get("phone", "").strip()
    address = request.form.get("address", "").strip()
    city = request.form.get("city", "").strip()
    zip_code = request.form.get("zip", "").strip()
    password = request.form.get("password", "")
    confirm_password = request.form.get("confirmPassword", "")
    terms = request.form.get("terms")

    required_values = [first_name, last_name, email, phone, address, city, zip_code, password, confirm_password]
    if not all(required_values):
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Please fill in all required fields.", current_user_id=current_user_id)

    if password != confirm_password:
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Passwords do not match.", current_user_id=current_user_id)

    if len(password) < 8:
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Password must be at least 8 characters long.", current_user_id=current_user_id)

    if terms != "on":
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Please accept terms and conditions to continue.", current_user_id=current_user_id)

    if get_user_by_email(email):
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="An account with this email already exists.", current_user_id=current_user_id)

    try:
        user_id, username = create_user(
            {
                "first_name": first_name,
                "last_name": last_name,
                "email": email,
                "phone": phone,
                "address": address,
                "city": city,
                "zip_code": zip_code,
                "password": password,
            }
        )
    except sqlite3.IntegrityError:
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Could not create account due to duplicate data.", current_user_id=current_user_id)
    except sqlite3.Error:
        current_user_id = session.get("user_id")
        return render_template("signup.html", error_message="Database error while creating account. Please try again.", current_user_id=current_user_id)

    session["user_id"] = user_id
    session["username"] = username
    return redirect(url_for("dashboard"))


@app.route("/browse-products")
def browse_products():
    current_user_id = session.get("user_id")
    return render_template("browse-products.html", current_user_id=current_user_id)


@app.route("/add-item")
def add_item():
    current_user_id = session.get("user_id")
    return render_template("add-item.html", current_user_id=current_user_id)


@app.route("/admin-dashboard")
def admin_dashboard():
    current_user_id = session.get("user_id")
    if not current_user_id or not is_admin_session():
        return redirect(url_for("login"))
    return render_template("admin-dashboard.html", current_user_id=current_user_id)


@app.route("/profile")
def profile():
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))
    return render_template("profile.html", current_user_id=current_user_id)


@app.route("/screen1")
def screen1():
    return render_template("screen1.html")


# ========================================
# API ENDPOINTS - USER PROFILE
# ========================================
@app.route("/api/profile/<int:user_id>", methods=["GET"])
def get_profile(user_id):
    try:
        available_columns = ensure_profile_columns()
        select_columns = [col for col in [
            "id", "username", "email", "first_name", "last_name", "phone",
            "bio", "address", "city", "zip_code", "profile_picture", "created_at"
        ] if col in available_columns]

        if "id" not in select_columns:
            return jsonify({"error": "users table is missing id column"}), 500

        query = f"SELECT {', '.join(select_columns)} FROM users WHERE id = ?"
        conn = get_db_connection()
        user = conn.execute(query, (user_id,)).fetchone()
        conn.close()

        if user is None:
            return jsonify({"error": "User not found"}), 404

        username_value = user["username"] if "username" in user.keys() else ""
        email_value = user["email"] if "email" in user.keys() else ""
        first_name_value = user["first_name"] if "first_name" in user.keys() else ""
        last_name_value = user["last_name"] if "last_name" in user.keys() else ""

        # Provide sensible fallback values when optional columns are absent.
        if not first_name_value and username_value:
            first_name_value = username_value
        if not username_value and email_value:
            username_value = email_value.split("@")[0]

        raw_profile_picture = user["profile_picture"] if "profile_picture" in user.keys() else None
        profile_picture_url = normalize_profile_picture_url(raw_profile_picture)

        return jsonify({
            "id": user["id"],
            "username": username_value,
            "email": email_value,
            "first_name": first_name_value,
            "last_name": last_name_value,
            "phone": user["phone"] if "phone" in user.keys() else "",
            "bio": user["bio"] if "bio" in user.keys() else "",
            "address": user["address"] if "address" in user.keys() else "",
            "city": user["city"] if "city" in user.keys() else "",
            "zip_code": user["zip_code"] if "zip_code" in user.keys() else "",
            "profile_picture": profile_picture_url,
            "created_at": user["created_at"] if "created_at" in user.keys() else datetime.now().isoformat()
        }), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>", methods=["PUT"])
def update_profile(user_id):
    try:
        data = request.get_json() or {}
        available_columns = ensure_profile_columns()

        field_value_pairs = []
        updatable_fields = ["first_name", "last_name", "email", "phone", "bio", "address", "city", "zip_code"]
        for field in updatable_fields:
            if field in available_columns:
                field_value_pairs.append((field, data.get(field)))

        if "updated_at" in available_columns:
            field_value_pairs.append(("updated_at", datetime.now()))

        if not field_value_pairs:
            return jsonify({"message": "Profile data cannot be updated with current database schema"}), 200

        set_clause = ", ".join([f"{field} = ?" for field, _ in field_value_pairs])
        values = [value for _, value in field_value_pairs]
        values.append(user_id)

        conn = get_db_connection()
        conn.execute(f"UPDATE users SET {set_clause} WHERE id = ?", values)
        conn.commit()
        conn.close()

        return jsonify({"message": "Profile updated successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>/picture", methods=["POST"])
def upload_profile_picture(user_id):
    try:
        ensure_profile_columns()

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
        cursor = conn.execute(
            "UPDATE users SET profile_picture = ?, updated_at = ? WHERE id = ?",
            (picture_url, datetime.now(), user_id)
        )
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            try:
                if file_path.exists():
                    file_path.unlink()
            except Exception:
                pass
            return jsonify({"error": "User not found"}), 404

        return jsonify({"message": "Profile picture uploaded successfully", "picture_url": picture_url}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/profile/<int:user_id>/picture", methods=["DELETE"])
def delete_profile_picture(user_id):
    try:
        ensure_profile_columns()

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
        ensure_wishlist_table()

        current_user_id = session.get("user_id")
        if not current_user_id:
            return jsonify({"error": "Login required"}), 401
        if int(current_user_id) != int(user_id):
            return jsonify({"error": "Unauthorized"}), 403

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
        ensure_wishlist_table()

        current_user_id = session.get("user_id")
        if not current_user_id:
            return jsonify({"error": "Login required"}), 401

        data = request.get_json() or {}
        product_id = data.get("product_id")
        product_name = data.get("product_name")

        if product_id in (None, "") or not product_name:
            return jsonify({"error": "product_id and product_name are required"}), 400

        conn = get_db_connection()

        existing = conn.execute(
            "SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?",
            (current_user_id, str(product_id))
        ).fetchone()

        if existing:
            conn.close()
            return jsonify({"message": "Item already in wishlist"}), 200

        conn.execute(
            """INSERT INTO wishlist (user_id, product_id, product_name, product_price, product_image)
               VALUES (?, ?, ?, ?, ?)""",
            (
                current_user_id,
                str(product_id),
                product_name,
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
        ensure_wishlist_table()

        current_user_id = session.get("user_id")
        if not current_user_id:
            return jsonify({"error": "Login required"}), 401

        conn = get_db_connection()
        cursor = conn.execute("DELETE FROM wishlist WHERE id = ? AND user_id = ?", (item_id, current_user_id))
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Wishlist item not found"}), 404

        return jsonify({"message": "Item removed from wishlist"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/wishlist/check/<int:user_id>/<product_id>", methods=["GET"])
def check_wishlist(user_id, product_id):
    try:
        ensure_wishlist_table()

        conn = get_db_connection()
        item = conn.execute(
            "SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?",
            (user_id, product_id)
        ).fetchone()
        conn.close()

        return jsonify({"in_wishlist": item is not None}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ========================================
# API ENDPOINTS - ADMIN DASHBOARD
# ========================================
@app.route("/api/admin/users", methods=["GET"])
def admin_get_users():
    try:
        if not session.get("user_id"):
            return jsonify({"error": "Login required"}), 401
        if not is_admin_session():
            return jsonify({"error": "Admin access required"}), 403

        available_columns = get_users_table_columns()
        select_columns = [col for col in [
            "id", "username", "email", "first_name", "last_name", "phone", "city", "created_at"
        ] if col in available_columns]

        if "id" not in select_columns:
            return jsonify({"error": "users table is missing id column"}), 500

        query = f"SELECT {', '.join(select_columns)} FROM users ORDER BY id DESC"
        conn = get_db_connection()
        rows = conn.execute(query).fetchall()
        conn.close()

        users = []
        for row in rows:
            username = row["username"] if "username" in row.keys() else ""
            email = row["email"] if "email" in row.keys() else ""
            users.append({
                "id": row["id"],
                "username": username,
                "email": email,
                "first_name": row["first_name"] if "first_name" in row.keys() else "",
                "last_name": row["last_name"] if "last_name" in row.keys() else "",
                "phone": row["phone"] if "phone" in row.keys() else "",
                "city": row["city"] if "city" in row.keys() else "",
                "created_at": row["created_at"] if "created_at" in row.keys() else "",
            })

        return jsonify(users), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/users/<int:user_id>", methods=["DELETE"])
def admin_delete_user(user_id):
    try:
        if not session.get("user_id"):
            return jsonify({"error": "Login required"}), 401
        if not is_admin_session():
            return jsonify({"error": "Admin access required"}), 403

        current_user_id = int(session.get("user_id") or 0)
        if user_id == current_user_id and current_user_id != 0:
            return jsonify({"error": "You cannot delete your own account"}), 400

        conn = get_db_connection()
        cursor = conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "User not found"}), 404

        return jsonify({"message": "User deleted successfully"}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/complaints", methods=["GET"])
def admin_get_complaints():
    try:
        if not session.get("user_id"):
            return jsonify({"error": "Login required"}), 401
        if not is_admin_session():
            return jsonify({"error": "Admin access required"}), 403

        ensure_complaints_table()

        conn = get_db_connection()
        rows = conn.execute(
            """
            SELECT
                c.id,
                c.complaint_code,
                c.user_id,
                c.complaint_type,
                c.title,
                c.complaint_text,
                c.priority,
                c.status,
                c.created_at,
                u.username,
                u.email,
                u.first_name,
                u.last_name
            FROM complaints c
            LEFT JOIN users u ON u.id = c.user_id
            ORDER BY c.created_at DESC, c.id DESC
            """
        ).fetchall()
        conn.close()

        complaints = []
        for row in rows:
            first_name = (row["first_name"] or "").strip() if "first_name" in row.keys() else ""
            last_name = (row["last_name"] or "").strip() if "last_name" in row.keys() else ""
            full_name = f"{first_name} {last_name}".strip()
            display_user = full_name or (row["username"] or "") or (row["email"] or "User")

            complaints.append({
                "id": row["id"],
                "complaint_code": row["complaint_code"] or f"CMP-{1000 + int(row['id'])}",
                "user_id": row["user_id"],
                "user": display_user,
                "complaint_type": row["complaint_type"] or "other",
                "title": row["title"] or "",
                "complaint_text": row["complaint_text"] or "",
                "priority": row["priority"] or "medium",
                "status": row["status"] or "open",
                "created_at": row["created_at"] or "",
            })

        return jsonify(complaints), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/complaints/<int:complaint_id>/resolve", methods=["POST"])
def admin_resolve_complaint(complaint_id):
    try:
        if not session.get("user_id"):
            return jsonify({"error": "Login required"}), 401
        if not is_admin_session():
            return jsonify({"error": "Admin access required"}), 403

        ensure_complaints_table()

        conn = get_db_connection()
        cursor = conn.execute(
            "UPDATE complaints SET status = 'resolved', resolved_at = ? WHERE id = ?",
            (datetime.now(), complaint_id),
        )
        conn.commit()
        conn.close()

        if cursor.rowcount == 0:
            return jsonify({"error": "Complaint not found"}), 404

        return jsonify({"message": "Complaint resolved"}), 200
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
