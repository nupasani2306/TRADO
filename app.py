from pathlib import Path
import sqlite3
from datetime import datetime
import re
from werkzeug.utils import secure_filename
from flask import Flask, abort, render_template, send_from_directory, request, redirect, url_for, session

app = Flask(__name__)
app.secret_key = "trado-dev-secret-key"
PROJECT_ROOT = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_ROOT / "static"
PROFILE_PICS_DIR = PROJECT_ROOT / "static" / "profile_pictures"
PRODUCT_PICS_DIR = PROJECT_ROOT / "static" / "product_pictures"
DB_PATH = PROJECT_ROOT / "users.db"

# Create profile pictures directory if it doesn't exist
PROFILE_PICS_DIR.mkdir(parents=True, exist_ok=True)
PRODUCT_PICS_DIR.mkdir(parents=True, exist_ok=True)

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


def table_exists(table_name: str) -> bool:
    conn = get_db_connection()
    row = conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table' AND name = ?",
        (table_name,),
    ).fetchone()
    conn.close()
    return row is not None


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
    """Ensure wishlist table exists. Create it via create_db.py if missing."""
    if not table_exists("wishlist"):
        raise RuntimeError("Missing table: wishlist. Run create_db.py to initialize the database schema.")


def ensure_products_table() -> None:
    """Ensure products table exists. Create it via create_db.py if missing."""
    if not table_exists("products"):
        raise RuntimeError("Missing table: products. Run create_db.py to initialize the database schema.")
    ensure_products_auction_columns()


def ensure_products_auction_columns() -> None:
    """Add auction-related columns to legacy products tables when missing."""
    required_columns = {
        "sale_type": "TEXT NOT NULL DEFAULT 'fixed'",
        "starting_bid": "REAL",
        "current_bid": "REAL",
        "auction_end_time": "DATETIME",
    }

    conn = get_db_connection()
    try:
        rows = conn.execute("PRAGMA table_info(products)").fetchall()
        existing_columns = {row["name"] for row in rows}
        missing_columns = [col for col in required_columns if col not in existing_columns]

        for col in missing_columns:
            conn.execute(f"ALTER TABLE products ADD COLUMN {col} {required_columns[col]}")

        # Backfill defaults for rows created before sale type existed.
        conn.execute("UPDATE products SET sale_type = 'fixed' WHERE sale_type IS NULL OR trim(sale_type) = ''")
        conn.commit()
    finally:
        conn.close()


def seed_default_products_if_empty() -> None:
    """Insert starter catalog products for bundled static images if missing."""
    ensure_products_table()
    conn = get_db_connection()
    try:
        now = datetime.now()
        default_products = [
            (
                0,
                "admin",
                "Vintage Leather Jacket",
                "Clothing",
                "Good",
                1499.0,
                "Mumbai",
                "A stylish vintage leather jacket in good condition. Classic fit and warm lining.",
                "/assets/lj.jpg",
                now.replace(microsecond=0),
            ),
            (
                0,
                "admin",
                "Samsung Galaxy S10",
                "Electronics",
                "Fair",
                18500.0,
                "Bengaluru",
                "Unlocked Samsung Galaxy S10. Minor scratches on the back but fully functional.",
                "/assets/s10.jpg",
                now.replace(microsecond=0),
            ),
            (
                0,
                "admin",
                "Ikea Coffee Table",
                "Furniture",
                "Good",
                3100.0,
                "Chennai",
                "Simple and sturdy coffee table from Ikea. A few scuffs but structurally fine.",
                "/assets/ct.jpg",
                now.replace(microsecond=0),
            ),
        ]

        existing_images = {
            row["image_url"]
            for row in conn.execute("SELECT image_url FROM products WHERE image_url IS NOT NULL").fetchall()
        }
        missing_products = [item for item in default_products if item[8] not in existing_images]
        if not missing_products:
            return

        conn.executemany(
            """
            INSERT INTO products (
                owner_user_id, owner_username, product_title, category,
                item_condition, price, location, description, image_url, created_at
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            missing_products,
        )
        conn.commit()
    finally:
        conn.close()


def ensure_complaints_table() -> None:
    """Ensure complaints table exists. Create it via create_db.py if missing."""
    if not table_exists("complaints"):
        raise RuntimeError("Missing table: complaints. Run create_db.py to initialize the database schema.")


def ensure_seller_reviews_table() -> None:
    """Ensure seller_reviews table exists for public seller feedback."""
    conn = get_db_connection()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seller_reviews (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                reviewer_user_id INTEGER NOT NULL,
                seller_user_id INTEGER NOT NULL,
                rating INTEGER NOT NULL,
                review_text TEXT NOT NULL,
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
                UNIQUE(reviewer_user_id, seller_user_id),
                CHECK (rating BETWEEN 1 AND 5),
                CHECK (reviewer_user_id <> seller_user_id),
                FOREIGN KEY (reviewer_user_id) REFERENCES users (id) ON DELETE CASCADE,
                FOREIGN KEY (seller_user_id) REFERENCES users (id) ON DELETE CASCADE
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
    ensure_products_table()
    seed_default_products_if_empty()
    ensure_wishlist_table()

    selected_category = request.args.get("category", "").strip()
    selected_sort = request.args.get("sort", "newest").strip() or "newest"

    order_by = "created_at DESC"
    if selected_sort == "price-low":
        order_by = "price ASC"
    elif selected_sort == "price-high":
        order_by = "price DESC"
    elif selected_sort == "title":
        order_by = "product_title ASC"

    conn = get_db_connection()
    if selected_category:
        products = conn.execute(
            f"""
                 SELECT id, owner_user_id, owner_username, product_title, category, item_condition, price,
                     sale_type, starting_bid, current_bid, auction_end_time,
                     location, description, image_url, created_at
            FROM products
                 WHERE category = ? AND (sale_type IS NULL OR sale_type = 'fixed')
            ORDER BY {order_by}
            """,
            (selected_category,),
        ).fetchall()
    else:
        products = conn.execute(
            f"""
                 SELECT id, owner_user_id, owner_username, product_title, category, item_condition, price,
                     sale_type, starting_bid, current_bid, auction_end_time,
                     location, description, image_url, created_at
            FROM products
                 WHERE (sale_type IS NULL OR sale_type = 'fixed')
            ORDER BY {order_by}
            """
        ).fetchall()

    wishlist_product_ids = set()
    if current_user_id:
        wishlist_rows = conn.execute(
            "SELECT product_id FROM wishlist WHERE user_id = ?",
            (current_user_id,),
        ).fetchall()
        wishlist_product_ids = {str(row["product_id"]) for row in wishlist_rows}

    conn.close()

    return render_template(
        "browse-products.html",
        current_user_id=current_user_id,
        products=products,
        selected_category=selected_category,
        selected_sort=selected_sort,
        wishlist_product_ids=wishlist_product_ids,
        browse_message=request.args.get("message", "").strip(),
    )


@app.route("/live-bids")
def live_bids():
    current_user_id = session.get("user_id")
    ensure_products_table()
    ensure_wishlist_table()

    selected_category = request.args.get("category", "").strip()

    conn = get_db_connection()
    now_text = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if selected_category:
        products = conn.execute(
            """
            SELECT id, owner_user_id, owner_username, product_title, category, item_condition, price,
                   sale_type, starting_bid, current_bid, auction_end_time,
                   location, description, image_url, created_at
            FROM products
            WHERE sale_type = 'auction'
              AND category = ?
              AND auction_end_time IS NOT NULL
              AND auction_end_time > ?
            ORDER BY auction_end_time ASC
            """,
            (selected_category, now_text),
        ).fetchall()
    else:
        products = conn.execute(
            """
            SELECT id, owner_user_id, owner_username, product_title, category, item_condition, price,
                   sale_type, starting_bid, current_bid, auction_end_time,
                   location, description, image_url, created_at
            FROM products
            WHERE sale_type = 'auction'
              AND auction_end_time IS NOT NULL
              AND auction_end_time > ?
            ORDER BY auction_end_time ASC
            """,
            (now_text,),
        ).fetchall()

    wishlist_product_ids = set()
    if current_user_id:
        wishlist_rows = conn.execute(
            "SELECT product_id FROM wishlist WHERE user_id = ?",
            (current_user_id,),
        ).fetchall()
        wishlist_product_ids = {str(row["product_id"]) for row in wishlist_rows}

    conn.close()

    return render_template(
        "live-bids.html",
        current_user_id=current_user_id,
        products=products,
        selected_category=selected_category,
        wishlist_product_ids=wishlist_product_ids,
        browse_message=request.args.get("message", "").strip(),
    )


@app.route("/add-item", methods=["GET", "POST"])
def add_item():
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    if request.method == "GET":
        return render_template("add-item.html", current_user_id=current_user_id, form_error=None)

    ensure_products_table()

    title = request.form.get("productTitle", "").strip()
    category = request.form.get("category", "").strip()
    condition = request.form.get("condition", "").strip()
    sale_type = request.form.get("sale_type", "fixed").strip().lower()
    price_raw = request.form.get("price", "").strip()
    starting_bid_raw = request.form.get("starting_bid", "").strip()
    auction_end_time_raw = request.form.get("auction_end_time", "").strip()
    location = request.form.get("location", "").strip()
    description = request.form.get("description", "").strip()

    if sale_type not in {"fixed", "auction"}:
        sale_type = "fixed"

    if not all([title, category, condition, location, description]):
        return render_template(
            "add-item.html",
            current_user_id=current_user_id,
            form_error="Please fill in all required fields.",
        )

    price = 0.0
    starting_bid = None
    current_bid = None
    auction_end_time = None

    if sale_type == "fixed":
        try:
            price = float(price_raw)
            if price < 0:
                raise ValueError("negative")
        except Exception:
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Please enter a valid price.",
            )
    else:
        if not starting_bid_raw or not auction_end_time_raw:
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Please enter starting bid and auction end time.",
            )

        try:
            starting_bid = float(starting_bid_raw)
            if starting_bid < 0:
                raise ValueError("negative")
        except Exception:
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Please enter a valid starting bid.",
            )

        try:
            end_dt = datetime.fromisoformat(auction_end_time_raw)
            if end_dt <= datetime.now():
                raise ValueError("past")
            auction_end_time = end_dt.strftime("%Y-%m-%d %H:%M:%S")
        except Exception:
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Please select a valid future auction end time.",
            )

        current_bid = starting_bid
        price = starting_bid

    image_url = None
    uploaded_images = request.files.getlist("images")
    image_file = next((f for f in uploaded_images if f and (f.filename or "").strip()), None)
    if not image_file:
        return render_template(
            "add-item.html",
            current_user_id=current_user_id,
            form_error="Please upload a product image.",
        )

    if image_file:
        if not allowed_file(image_file.filename):
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Invalid image type. Allowed: jpg, jpeg, png, gif, webp.",
            )

        if len(image_file.read()) > MAX_FILE_SIZE:
            return render_template(
                "add-item.html",
                current_user_id=current_user_id,
                form_error="Image exceeds 5MB limit.",
            )
        image_file.seek(0)

        ext = image_file.filename.rsplit('.', 1)[1].lower()
        filename = secure_filename(f"product_{current_user_id}_{datetime.now().timestamp()}.{ext}")
        save_path = PRODUCT_PICS_DIR / filename
        image_file.save(save_path)
        image_url = f"/assets/product_pictures/{filename}"

    conn = get_db_connection()
    conn.execute(
        """
        INSERT INTO products (
            owner_user_id, owner_username, product_title, category,
            item_condition, price, sale_type, starting_bid, current_bid, auction_end_time,
            location, description, image_url, created_at
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            int(current_user_id),
            (session.get("username") or "").strip().lower(),
            title,
            category,
            condition,
            price,
            sale_type,
            starting_bid,
            current_bid,
            auction_end_time,
            location,
            description,
            image_url,
            datetime.now(),
        ),
    )
    conn.commit()
    conn.close()

    return redirect(url_for("browse_products", message="Product added successfully."))


@app.route("/bid", methods=["POST"])
def place_bid():
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_products_table()

    product_id = request.form.get("product_id", "").strip()
    bid_amount_raw = request.form.get("bid_amount", "").strip()
    if not product_id or not bid_amount_raw:
        return redirect(url_for("live_bids", message="Please enter a bid amount."))

    try:
        bid_amount = float(bid_amount_raw)
    except Exception:
        return redirect(url_for("live_bids", message="Invalid bid amount."))

    conn = get_db_connection()
    product = conn.execute(
        """
        SELECT id, owner_user_id, sale_type, starting_bid, current_bid, auction_end_time
        FROM products
        WHERE id = ?
        """,
        (product_id,),
    ).fetchone()

    if not product:
        conn.close()
        return redirect(url_for("live_bids", message="Product not found."))

    if int(product["owner_user_id"] or 0) == int(current_user_id):
        conn.close()
        return redirect(url_for("live_bids", message="You cannot bid on your own item."))

    if (product["sale_type"] or "fixed") != "auction":
        conn.close()
        return redirect(url_for("live_bids", message="Bidding is available only for auction items."))

    end_time_value = (product["auction_end_time"] or "").strip()
    if end_time_value:
        try:
            if datetime.fromisoformat(end_time_value) <= datetime.now():
                conn.close()
                return redirect(url_for("live_bids", message="This auction has ended."))
        except Exception:
            pass

    min_bid = product["current_bid"]
    if min_bid is None:
        min_bid = product["starting_bid"]
    if min_bid is None:
        min_bid = 0

    if bid_amount <= float(min_bid):
        conn.close()
        return redirect(url_for("live_bids", message="Your bid must be higher than the current bid."))

    conn.execute(
        "UPDATE products SET current_bid = ? WHERE id = ?",
        (bid_amount, product_id),
    )
    conn.commit()
    conn.close()

    return redirect(url_for("live_bids", message="Bid placed successfully."))


@app.route("/admin-dashboard")
def admin_dashboard():
    current_user_id = session.get("user_id")
    if not current_user_id or not is_admin_session():
        return redirect(url_for("login"))

    admin_message = request.args.get("message", "").strip()
    admin_error = request.args.get("error", "").strip()

    ensure_profile_columns()
    ensure_complaints_table()

    conn = get_db_connection()
    complaints = conn.execute(
        """
        SELECT c.id, c.complaint_code, c.complaint_type, c.title, c.complaint_text,
               c.priority, c.status, c.created_at,
               u.username, u.email
        FROM complaints c
        LEFT JOIN users u ON u.id = c.user_id
        ORDER BY c.created_at DESC
        """
    ).fetchall()

    users = conn.execute(
        """
        SELECT id, username, email, first_name, last_name, phone, city, created_at
        FROM users
        ORDER BY created_at DESC
        """
    ).fetchall()
    conn.close()

    status_counts = {"open": 0, "in_progress": 0, "resolved": 0}
    for complaint in complaints:
        normalized_status = str(complaint["status"] or "open").strip().lower()
        if normalized_status in status_counts:
            status_counts[normalized_status] += 1

    metrics = {
        "total": len(complaints),
        "open": status_counts["open"],
        "in_progress": status_counts["in_progress"],
        "resolved": status_counts["resolved"],
    }

    return render_template(
        "admin-dashboard.html",
        current_user_id=current_user_id,
        complaints=complaints,
        users=users,
        metrics=metrics,
        admin_message=admin_message,
        admin_error=admin_error,
    )


@app.route("/admin/users/<int:user_id>/delete", methods=["POST"])
def admin_delete_user(user_id: int):
    current_user_id = session.get("user_id")
    if not current_user_id or not is_admin_session():
        return redirect(url_for("login"))

    if int(current_user_id) == user_id:
        return redirect(url_for("admin_dashboard", error="You cannot delete your own admin account."))

    ensure_seller_reviews_table()

    conn = get_db_connection()
    try:
        user = conn.execute(
            "SELECT id, username, email FROM users WHERE id = ?",
            (user_id,),
        ).fetchone()

        if not user:
            return redirect(url_for("admin_dashboard", error="User not found."))

        username_value = (user["username"] or "").strip().lower()
        if username_value == "admin":
            return redirect(url_for("admin_dashboard", error="The admin user cannot be deleted."))

        # Manually remove dependent data to support databases without foreign key enforcement.
        conn.execute("DELETE FROM complaints WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM wishlist WHERE user_id = ?", (user_id,))
        conn.execute("DELETE FROM products WHERE owner_user_id = ?", (user_id,))
        conn.execute("DELETE FROM seller_reviews WHERE reviewer_user_id = ? OR seller_user_id = ?", (user_id, user_id))
        conn.execute("DELETE FROM users WHERE id = ?", (user_id,))
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        return redirect(url_for("admin_dashboard", error="Could not delete user due to a database error."))
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard", message="User deleted successfully."))


@app.route("/profile", methods=["GET", "POST"])
def profile():
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_profile_columns()
    ensure_wishlist_table()
    ensure_products_table()

    profile_message = ""
    profile_error = ""

    if request.method == "POST":
        form_data = {
            "first_name": request.form.get("first_name", "").strip(),
            "last_name": request.form.get("last_name", "").strip(),
            "email": request.form.get("email", "").strip(),
            "phone": request.form.get("phone", "").strip(),
            "address": request.form.get("address", "").strip(),
            "city": request.form.get("city", "").strip(),
            "zip_code": request.form.get("zip_code", "").strip(),
        }

        conn = get_db_connection()
        try:
            cursor = conn.execute(
                """
                UPDATE users
                SET first_name = ?, last_name = ?, email = ?, phone = ?,
                    address = ?, city = ?, zip_code = ?, updated_at = ?
                WHERE id = ?
                """,
                (
                    form_data["first_name"],
                    form_data["last_name"],
                    form_data["email"],
                    form_data["phone"],
                    form_data["address"],
                    form_data["city"],
                    form_data["zip_code"],
                    datetime.now(),
                    int(current_user_id),
                ),
            )
            conn.commit()

            if cursor.rowcount == 0:
                profile_error = "Profile record was not found for this account."
            else:
                profile_message = "Profile updated successfully."
        except sqlite3.IntegrityError:
            profile_error = "This email is already used by another account."
        except Exception:
            profile_error = "Could not update profile details. Please try again."
        finally:
            conn.close()

    conn = get_db_connection()
    user = conn.execute(
        """
        SELECT id, username, email, first_name, last_name, phone, address, city, zip_code, profile_picture
        FROM users
        WHERE id = ?
        """,
        (int(current_user_id),),
    ).fetchone()

    wishlist_items = conn.execute(
        """
        SELECT id, product_id, product_name, product_price, product_image, added_at
        FROM wishlist
        WHERE user_id = ?
        ORDER BY added_at DESC
        """,
        (int(current_user_id),),
    ).fetchall()

    listings = conn.execute(
        """
        SELECT id, product_title, category, item_condition, price, location, image_url, created_at
        FROM products
        WHERE owner_user_id = ?
        ORDER BY created_at DESC
        """,
        (int(current_user_id),),
    ).fetchall()
    conn.close()

    if user is None and not profile_error:
        profile_error = "No profile record exists for this login."

    return render_template(
        "profile.html",
        current_user_id=current_user_id,
        profile_user=user,
        wishlist_items=wishlist_items,
        listings=listings,
        profile_message=profile_message,
        profile_error=profile_error,
    )


@app.route("/wishlist/add", methods=["POST"])
def wishlist_add_form():
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_wishlist_table()
    ensure_products_table()

    product_id = request.form.get("product_id", "").strip()
    if not product_id:
        return redirect(url_for("browse_products", message="Invalid product."))

    conn = get_db_connection()
    product = conn.execute(
        "SELECT id, product_title, price, image_url FROM products WHERE id = ?",
        (product_id,),
    ).fetchone()
    if not product:
        conn.close()
        return redirect(url_for("browse_products", message="Product not found."))

    existing = conn.execute(
        "SELECT id FROM wishlist WHERE user_id = ? AND product_id = ?",
        (int(current_user_id), str(product_id)),
    ).fetchone()
    if not existing:
        conn.execute(
            """
            INSERT INTO wishlist (user_id, product_id, product_name, product_price, product_image)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(current_user_id),
                str(product["id"]),
                product["product_title"],
                product["price"],
                product["image_url"],
            ),
        )
        conn.commit()
    conn.close()
    return redirect(url_for("browse_products", message="Wishlist updated."))


@app.route("/profile/wishlist/<int:item_id>/remove", methods=["POST"])
def profile_remove_wishlist_item(item_id):
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_wishlist_table()
    conn = get_db_connection()
    conn.execute(
        "DELETE FROM wishlist WHERE id = ? AND user_id = ?",
        (item_id, int(current_user_id)),
    )
    conn.commit()
    conn.close()
    return redirect(url_for("profile"))


@app.route("/profile/listings/<int:product_id>/delete", methods=["POST"])
def profile_delete_listing(product_id):
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_products_table()
    ensure_wishlist_table()

    conn = get_db_connection()
    listing = conn.execute(
        "SELECT image_url FROM products WHERE id = ? AND owner_user_id = ?",
        (product_id, int(current_user_id)),
    ).fetchone()
    if listing:
        image_url = listing["image_url"] or ""
        if image_url.startswith("/assets/product_pictures/"):
            filename = image_url.split("/")[-1]
            image_path = PRODUCT_PICS_DIR / filename
            if image_path.exists() and image_path.is_file():
                try:
                    image_path.unlink()
                except Exception:
                    pass

        conn.execute(
            "DELETE FROM products WHERE id = ? AND owner_user_id = ?",
            (product_id, int(current_user_id)),
        )
        conn.execute(
            "DELETE FROM wishlist WHERE product_id = ?",
            (str(product_id),),
        )
        conn.commit()
    conn.close()

    return redirect(url_for("profile"))


@app.route("/seller/<int:seller_id>")
def seller_details(seller_id):
    current_user_id = session.get("user_id")
    ensure_profile_columns()
    ensure_products_table()
    ensure_seller_reviews_table()

    if seller_id <= 0:
        return redirect(url_for("browse_products", message="Seller details are unavailable for this listing."))

    conn = get_db_connection()
    seller = conn.execute(
        """
        SELECT id, username, first_name, last_name, email, phone, city, profile_picture, created_at
        FROM users
        WHERE id = ?
        """,
        (seller_id,),
    ).fetchone()

    if not seller:
        conn.close()
        return redirect(url_for("browse_products", message="Seller not found."))

    listing_count = conn.execute(
        "SELECT COUNT(*) AS count FROM products WHERE owner_user_id = ?",
        (seller_id,),
    ).fetchone()["count"]

    recent_products = conn.execute(
        """
        SELECT id, product_title, price, category, image_url
        FROM products
        WHERE owner_user_id = ?
        ORDER BY created_at DESC
        LIMIT 6
        """,
        (seller_id,),
    ).fetchall()

    reviews = conn.execute(
        """
        SELECT sr.id, sr.rating, sr.review_text, sr.created_at,
               u.id AS reviewer_id,
               u.username AS reviewer_username,
               u.first_name AS reviewer_first_name,
               u.last_name AS reviewer_last_name
        FROM seller_reviews sr
        LEFT JOIN users u ON u.id = sr.reviewer_user_id
        WHERE sr.seller_user_id = ?
        ORDER BY sr.created_at DESC
        """,
        (seller_id,),
    ).fetchall()

    rating_summary = conn.execute(
        """
        SELECT COUNT(*) AS total_reviews, AVG(rating) AS average_rating
        FROM seller_reviews
        WHERE seller_user_id = ?
        """,
        (seller_id,),
    ).fetchone()
    conn.close()

    return render_template(
        "seller-details.html",
        current_user_id=current_user_id,
        seller=seller,
        listing_count=listing_count,
        recent_products=recent_products,
        reviews=reviews,
        total_reviews=int((rating_summary["total_reviews"] if rating_summary else 0) or 0),
        average_rating=(rating_summary["average_rating"] if rating_summary else None),
        seller_message=request.args.get("message", "").strip(),
        seller_error=request.args.get("error", "").strip(),
    )


@app.route("/seller/<int:seller_id>/review", methods=["POST"])
def submit_seller_review(seller_id: int):
    current_user_id = session.get("user_id")
    if not current_user_id:
        return redirect(url_for("login"))

    ensure_profile_columns()
    ensure_seller_reviews_table()

    if seller_id <= 0:
        return redirect(url_for("browse_products", message="Seller not found."))

    if int(current_user_id) == int(seller_id):
        return redirect(url_for("seller_details", seller_id=seller_id, error="You cannot review your own profile."))

    rating_raw = request.form.get("rating", "").strip()
    review_text = request.form.get("review_text", "").strip()

    try:
        rating_value = int(rating_raw)
    except Exception:
        return redirect(url_for("seller_details", seller_id=seller_id, error="Please select a valid rating."))

    if rating_value < 1 or rating_value > 5:
        return redirect(url_for("seller_details", seller_id=seller_id, error="Rating must be between 1 and 5."))

    if not review_text:
        return redirect(url_for("seller_details", seller_id=seller_id, error="Please write a review before submitting."))

    if len(review_text) > 800:
        return redirect(url_for("seller_details", seller_id=seller_id, error="Review must be 800 characters or fewer."))

    conn = get_db_connection()
    try:
        seller_exists = conn.execute(
            "SELECT id FROM users WHERE id = ? LIMIT 1",
            (seller_id,),
        ).fetchone()
        if not seller_exists:
            return redirect(url_for("browse_products", message="Seller not found."))

        existing_review = conn.execute(
            """
            SELECT id FROM seller_reviews
            WHERE reviewer_user_id = ? AND seller_user_id = ?
            LIMIT 1
            """,
            (int(current_user_id), int(seller_id)),
        ).fetchone()

        conn.execute(
            """
            INSERT INTO seller_reviews (reviewer_user_id, seller_user_id, rating, review_text, created_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(reviewer_user_id, seller_user_id)
            DO UPDATE SET
                rating = excluded.rating,
                review_text = excluded.review_text,
                created_at = excluded.created_at
            """,
            (int(current_user_id), int(seller_id), rating_value, review_text, datetime.now()),
        )
        conn.commit()
    except sqlite3.Error:
        conn.rollback()
        return redirect(url_for("seller_details", seller_id=seller_id, error="Could not save your review. Please try again."))
    finally:
        conn.close()

    if existing_review:
        return redirect(url_for("seller_details", seller_id=seller_id, message="Your review was updated."))
    return redirect(url_for("seller_details", seller_id=seller_id, message="Thank you. Your review has been posted."))


@app.route("/screen1")
def screen1():
    return render_template("screen1.html")


# Legacy API endpoints removed.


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
    app.run(host="0.0.0.0", port=5000, debug=True, use_reloader=True)
