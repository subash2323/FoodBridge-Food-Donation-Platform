import os
import sqlite3
from datetime import datetime, date
from functools import wraps
from pathlib import Path

from flask import (
    Flask, render_template, request, redirect, url_for,
    flash, session, abort, g
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

BASE_DIR = Path(__file__).resolve().parent
INSTANCE_DIR = BASE_DIR / "instance"
UPLOAD_DIR = BASE_DIR / "uploads"
INSTANCE_DIR.mkdir(exist_ok=True)
UPLOAD_DIR.mkdir(exist_ok=True)

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "change-this-development-secret-key")
app.config["DATABASE"] = str(INSTANCE_DIR / "foodbridge.db")
app.config["UPLOAD_FOLDER"] = str(UPLOAD_DIR)
app.config["MAX_CONTENT_LENGTH"] = 4 * 1024 * 1024
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp"}


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(app.config["DATABASE"])
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript("""
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL,
        role TEXT NOT NULL CHECK(role IN ('donor', 'ngo', 'admin')),
        organization TEXT,
        phone TEXT,
        address TEXT,
        verified INTEGER NOT NULL DEFAULT 0,
        created_at TEXT NOT NULL
    );

    CREATE TABLE IF NOT EXISTS donations (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        donor_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        category TEXT NOT NULL,
        description TEXT NOT NULL,
        quantity TEXT NOT NULL,
        servings INTEGER NOT NULL,
        prepared_at TEXT NOT NULL,
        pickup_deadline TEXT NOT NULL,
        storage TEXT NOT NULL,
        allergens TEXT,
        address TEXT NOT NULL,
        city TEXT NOT NULL,
        image TEXT,
        status TEXT NOT NULL DEFAULT 'Available'
            CHECK(status IN ('Available', 'Reserved', 'Collected', 'Expired', 'Removed')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(donor_id) REFERENCES users(id)
    );

    CREATE TABLE IF NOT EXISTS donation_requests (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        donation_id INTEGER NOT NULL,
        ngo_id INTEGER NOT NULL,
        message TEXT,
        status TEXT NOT NULL DEFAULT 'Pending'
            CHECK(status IN ('Pending', 'Approved', 'Rejected', 'Collected')),
        created_at TEXT NOT NULL,
        FOREIGN KEY(donation_id) REFERENCES donations(id),
        FOREIGN KEY(ngo_id) REFERENCES users(id),
        UNIQUE(donation_id, ngo_id)
    );
    """)
    # Demo admin account. Change the password before any real deployment.
    admin = db.execute("SELECT id FROM users WHERE email = ?", ("admin@foodbridge.local",)).fetchone()
    if admin is None:
        db.execute(
            """INSERT INTO users (name,email,password_hash,role,organization,verified,created_at)
               VALUES (?,?,?,?,?,?,?)""",
            ("FoodBridge Admin", "admin@foodbridge.local",
             generate_password_hash("Admin@12345"), "admin", "FoodBridge", 1,
             datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
    db.commit()


@app.before_request
def prepare_app():
    init_db()
    g.user = None
    if session.get("user_id"):
        g.user = get_db().execute(
            "SELECT * FROM users WHERE id = ?", (session["user_id"],)
        ).fetchone()


@app.context_processor
def inject_globals():
    return {"current_user": getattr(g, "user", None), "current_year": date.today().year}


def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not g.user:
            flash("Please log in to continue.", "warning")
            return redirect(url_for("login", next=request.path))
        return view(*args, **kwargs)
    return wrapped


def role_required(*roles):
    def decorator(view):
        @wraps(view)
        @login_required
        def wrapped(*args, **kwargs):
            if g.user["role"] not in roles:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def save_upload(file):
    if not file or not file.filename:
        return None
    if not allowed_file(file.filename):
        raise ValueError("Please upload a PNG, JPG, JPEG or WEBP image.")
    safe_name = secure_filename(file.filename)
    unique_name = f"{datetime.now().strftime('%Y%m%d%H%M%S%f')}_{safe_name}"
    file.save(UPLOAD_DIR / unique_name)
    return unique_name


@app.route("/")
def index():
    db = get_db()
    donations = db.execute("""
        SELECT d.*, u.name AS donor_name
        FROM donations d JOIN users u ON u.id = d.donor_id
        WHERE d.status = 'Available' AND d.pickup_deadline >= ?
        ORDER BY d.created_at DESC LIMIT 6
    """, (datetime.now().strftime("%Y-%m-%dT%H:%M"),)).fetchall()
    stats = {
        "donations": db.execute("SELECT COUNT(*) FROM donations WHERE status != 'Removed'").fetchone()[0],
        "servings": db.execute("SELECT COALESCE(SUM(servings),0) FROM donations WHERE status != 'Removed'").fetchone()[0],
        "partners": db.execute("SELECT COUNT(*) FROM users WHERE role='ngo' AND verified=1").fetchone()[0],
    }
    return render_template("index.html", donations=donations, stats=stats)


@app.route("/register", methods=["GET", "POST"])
def register():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        role = request.form.get("role", "donor")
        organization = request.form.get("organization", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        if not name or not email or len(password) < 8:
            flash("Enter your name and email, and use a password with at least 8 characters.", "danger")
        elif role not in ("donor", "ngo"):
            flash("Please choose a valid account type.", "danger")
        elif role == "ngo" and not organization:
            flash("Please enter your organization name.", "danger")
        else:
            db = get_db()
            try:
                verified = 0 if role == "ngo" else 1
                db.execute(
                    """INSERT INTO users (name,email,password_hash,role,organization,phone,address,verified,created_at)
                       VALUES (?,?,?,?,?,?,?,?,?)""",
                    (name, email, generate_password_hash(password), role, organization or None,
                     phone, address, verified, datetime.now().strftime("%Y-%m-%d %H:%M"))
                )
                db.commit()
                flash("Account created. NGO accounts can request donations after admin verification.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("An account with that email already exists.", "danger")
    return render_template("auth.html", mode="register")


@app.route("/login", methods=["GET", "POST"])
def login():
    if g.user:
        return redirect(url_for("dashboard"))
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        user = get_db().execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("dashboard"))
        flash("Email or password is incorrect.", "danger")
    return render_template("auth.html", mode="login")


@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))


@app.route("/dashboard")
@login_required
def dashboard():
    if g.user["role"] == "admin":
        return redirect(url_for("admin_dashboard"))
    if g.user["role"] == "donor":
        db = get_db()
        donations = db.execute(
            "SELECT * FROM donations WHERE donor_id=? ORDER BY created_at DESC",
            (g.user["id"],)
        ).fetchall()
        requests = db.execute("""
            SELECT r.*, d.title, d.city, d.donor_id, u.name AS ngo_name,
                   u.organization AS ngo_organization
            FROM donation_requests r
            JOIN donations d ON d.id=r.donation_id
            JOIN users u ON u.id=r.ngo_id
            WHERE d.donor_id=?
            ORDER BY r.created_at DESC
        """, (g.user["id"],)).fetchall()
        return render_template("donor_dashboard.html", donations=donations, requests=requests)
    requests = get_db().execute("""
        SELECT r.*, d.title, d.city, d.pickup_deadline, d.image
        FROM donation_requests r JOIN donations d ON d.id=r.donation_id
        WHERE r.ngo_id=? ORDER BY r.created_at DESC
    """, (g.user["id"],)).fetchall()
    return render_template("receiver_dashboard.html", requests=requests)


@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    from flask import send_from_directory
    return send_from_directory(app.config["UPLOAD_FOLDER"], filename)


@app.route("/donations")
def browse_donations():
    search = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    city = request.args.get("city", "").strip()
    query = """
        SELECT d.*, u.name AS donor_name
        FROM donations d JOIN users u ON u.id=d.donor_id
        WHERE d.status='Available' AND d.pickup_deadline >= ?
    """
    params = [datetime.now().strftime("%Y-%m-%dT%H:%M")]
    if search:
        query += " AND (d.title LIKE ? OR d.description LIKE ? OR d.city LIKE ?)"
        params.extend([f"%{search}%"] * 3)
    if category:
        query += " AND d.category=?"
        params.append(category)
    if city:
        query += " AND d.city LIKE ?"
        params.append(f"%{city}%")
    query += " ORDER BY d.created_at DESC"
    donations = get_db().execute(query, params).fetchall()
    return render_template("donations.html", donations=donations, search=search, category=category, city=city)


@app.route("/donations/new", methods=["GET", "POST"])
@role_required("donor")
def new_donation():
    if request.method == "POST":
        fields = {key: request.form.get(key, "").strip() for key in
                  ("title", "category", "description", "quantity", "prepared_at",
                   "pickup_deadline", "storage", "allergens", "address", "city")}
        try:
            servings = int(request.form.get("servings", "0"))
        except ValueError:
            servings = 0
        required = ("title", "category", "description", "quantity", "prepared_at",
                    "pickup_deadline", "storage", "address", "city")
        if any(not fields[k] for k in required) or servings < 1:
            flash("Please complete all required fields and enter at least one serving.", "danger")
        elif fields["pickup_deadline"] <= datetime.now().strftime("%Y-%m-%dT%H:%M"):
            flash("The collection deadline must be in the future.", "danger")
        else:
            try:
                image = save_upload(request.files.get("image"))
                db = get_db()
                db.execute("""
                    INSERT INTO donations
                    (donor_id,title,category,description,quantity,servings,prepared_at,pickup_deadline,
                     storage,allergens,address,city,image,created_at)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (g.user["id"], fields["title"], fields["category"], fields["description"],
                      fields["quantity"], servings, fields["prepared_at"], fields["pickup_deadline"],
                      fields["storage"], fields["allergens"], fields["address"], fields["city"],
                      image, datetime.now().strftime("%Y-%m-%d %H:%M")))
                db.commit()
                flash("Your food donation has been listed successfully.", "success")
                return redirect(url_for("dashboard"))
            except ValueError as error:
                flash(str(error), "danger")
    return render_template("donation_form.html")


@app.route("/donations/<int:donation_id>")
def donation_detail(donation_id):
    donation = get_db().execute("""
        SELECT d.*, u.name AS donor_name, u.phone AS donor_phone
        FROM donations d JOIN users u ON u.id=d.donor_id WHERE d.id=?
    """, (donation_id,)).fetchone()
    if not donation or donation["status"] in ("Removed", "Expired"):
        abort(404)
    already_requested = False
    if g.user and g.user["role"] == "ngo":
        already_requested = get_db().execute(
            "SELECT id FROM donation_requests WHERE donation_id=? AND ngo_id=?",
            (donation_id, g.user["id"])
        ).fetchone() is not None
    return render_template("donation_detail.html", donation=donation, already_requested=already_requested)


@app.route("/donations/<int:donation_id>/request", methods=["POST"])
@role_required("ngo")
def request_donation(donation_id):
    if not g.user["verified"]:
        flash("Your NGO account is waiting for admin verification.", "warning")
        return redirect(url_for("dashboard"))
    db = get_db()
    donation = db.execute("SELECT * FROM donations WHERE id=?", (donation_id,)).fetchone()
    if not donation or donation["status"] != "Available":
        flash("This donation is no longer available.", "warning")
        return redirect(url_for("browse_donations"))
    try:
        db.execute(
            "INSERT INTO donation_requests (donation_id,ngo_id,message,created_at) VALUES (?,?,?,?)",
            (donation_id, g.user["id"], request.form.get("message", "").strip(),
             datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        db.commit()
        flash("Your request has been sent to the donor for review.", "success")
    except sqlite3.IntegrityError:
        flash("You have already requested this donation.", "info")
    return redirect(url_for("dashboard"))


@app.route("/donations/<int:donation_id>/delete", methods=["POST"])
@role_required("donor", "admin")
def delete_donation(donation_id):
    db = get_db()
    donation = db.execute("SELECT * FROM donations WHERE id=?", (donation_id,)).fetchone()
    if not donation:
        abort(404)
    if g.user["role"] != "admin" and donation["donor_id"] != g.user["id"]:
        abort(403)
    db.execute("UPDATE donations SET status='Removed' WHERE id=?", (donation_id,))
    db.commit()
    flash("Donation listing removed.", "success")
    return redirect(url_for("dashboard"))


@app.route("/requests/<int:request_id>/decision", methods=["POST"])
@role_required("donor", "admin")
def decide_request(request_id):
    db = get_db()
    row = db.execute("""
        SELECT r.*, d.donor_id, d.id AS donation_id
        FROM donation_requests r JOIN donations d ON d.id=r.donation_id
        WHERE r.id=?
    """, (request_id,)).fetchone()
    if not row:
        abort(404)
    if g.user["role"] != "admin" and row["donor_id"] != g.user["id"]:
        abort(403)
    decision = request.form.get("decision")
    if decision not in ("Approved", "Rejected"):
        abort(400)
    if row["status"] != "Pending":
        flash("This request has already been reviewed.", "info")
    else:
        db.execute("UPDATE donation_requests SET status=? WHERE id=?", (decision, request_id))
        if decision == "Approved":
            db.execute("UPDATE donations SET status='Reserved' WHERE id=?", (row["donation_id"],))
            # Other pending requests are declined once a donation is reserved.
            db.execute("""UPDATE donation_requests SET status='Rejected'
                          WHERE donation_id=? AND id<>? AND status='Pending'""",
                       (row["donation_id"], request_id))
        db.commit()
        flash(f"Request {decision.lower()}.", "success")
    return redirect(url_for("dashboard"))


@app.route("/requests/<int:request_id>/collected", methods=["POST"])
@role_required("donor", "ngo", "admin")
def mark_collected(request_id):
    db = get_db()
    row = db.execute("""
        SELECT r.*, d.donor_id, d.id AS donation_id
        FROM donation_requests r JOIN donations d ON d.id=r.donation_id
        WHERE r.id=?
    """, (request_id,)).fetchone()
    if not row:
        abort(404)
    if g.user["role"] == "donor" and row["donor_id"] != g.user["id"]:
        abort(403)
    if g.user["role"] == "ngo" and row["ngo_id"] != g.user["id"]:
        abort(403)
    if row["status"] != "Approved":
        flash("Only approved requests can be marked as collected.", "warning")
    else:
        db.execute("UPDATE donation_requests SET status='Collected' WHERE id=?", (request_id,))
        db.execute("UPDATE donations SET status='Collected' WHERE id=?", (row["donation_id"],))
        db.commit()
        flash("Collection marked as completed. Thank you for helping reduce food waste!", "success")
    return redirect(url_for("dashboard"))


@app.route("/admin")
@role_required("admin")
def admin_dashboard():
    db = get_db()
    stats = {
        "users": db.execute("SELECT COUNT(*) FROM users WHERE role!='admin'").fetchone()[0],
        "pending_ngos": db.execute("SELECT COUNT(*) FROM users WHERE role='ngo' AND verified=0").fetchone()[0],
        "donations": db.execute("SELECT COUNT(*) FROM donations WHERE status!='Removed'").fetchone()[0],
        "servings": db.execute("SELECT COALESCE(SUM(servings),0) FROM donations WHERE status!='Removed'").fetchone()[0],
        "requests": db.execute("SELECT COUNT(*) FROM donation_requests").fetchone()[0],
    }
    ngos = db.execute("SELECT * FROM users WHERE role='ngo' ORDER BY verified,created_at DESC").fetchall()
    donations = db.execute("""
        SELECT d.*,u.name AS donor_name FROM donations d JOIN users u ON u.id=d.donor_id
        ORDER BY d.created_at DESC LIMIT 10
    """).fetchall()
    requests = db.execute("""
        SELECT r.*,d.title,u.name AS ngo_name FROM donation_requests r
        JOIN donations d ON d.id=r.donation_id JOIN users u ON u.id=r.ngo_id
        ORDER BY r.created_at DESC LIMIT 10
    """).fetchall()
    return render_template("admin_dashboard.html", stats=stats, ngos=ngos, donations=donations, requests=requests)


@app.route("/admin/ngos/<int:user_id>/verify", methods=["POST"])
@role_required("admin")
def verify_ngo(user_id):
    db = get_db()
    db.execute("UPDATE users SET verified=1 WHERE id=? AND role='ngo'", (user_id,))
    db.commit()
    flash("NGO account verified.", "success")
    return redirect(url_for("admin_dashboard"))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="You don't have permission to view this page."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="We couldn't find that page or donation."), 404


@app.errorhandler(413)
def too_large(_error):
    flash("Image is too large. Please choose an image smaller than 4 MB.", "danger")
    return redirect(request.referrer or url_for("index"))


if __name__ == "__main__":
    app.run(debug=True)
