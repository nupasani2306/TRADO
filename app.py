from pathlib import Path

from flask import Flask, abort, render_template, send_from_directory

app = Flask(__name__)
PROJECT_ROOT = Path(__file__).resolve().parent
STATIC_DIR = PROJECT_ROOT / "static"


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


@app.route("/profile")
def profile():
    return render_template("profile.html")


@app.route("/admin-dashboard")
def admin_dashboard():
    return render_template("admin-dashboard.html")


@app.route("/wishlist")
def wishlist():
    return render_template("wishlist.html")


@app.route("/screen1")
def screen1():
    return render_template("screen1.html")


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
