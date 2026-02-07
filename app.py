from flask import Flask, render_template, request, redirect, url_for, session, flash, g, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from pathlib import Path
import sqlite3, random, string, math, datetime as dt

app = Flask(__name__)
app.config.from_object("config")
app.secret_key = app.config["SECRET_KEY"]

def get_db():
    db = getattr(g, "_database", None)
    if db is None:
        db = g._database = sqlite3.connect(app.config["DATABASE"])
        db.row_factory = sqlite3.Row
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, "_database", None)
    if db is not None:
        db.close()

def query_db(query, args=(), one=False):
    cur = get_db().execute(query, args)
    rv = cur.fetchall()
    cur.close()
    return (rv[0] if rv else None) if one else rv

def execute_db(query, args=()):
    db = get_db()
    cur = db.execute(query, args)
    db.commit()
    return cur.lastrowid

def generate_ff_number():
    return "FF" + "".join(random.choices(string.digits, k=8))

def login_required(view):
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    wrapped.__name__ = view.__name__
    return wrapped

def user_by_id(user_id):
    return query_db("SELECT * FROM users WHERE id = ?", (user_id,), one=True)

@app.context_processor
def inject_user():
    u = user_by_id(session["user_id"]) if "user_id" in session else None
    return {"current_user": u}

@app.route("/")
def index():
    cities = [row["city"] for row in query_db("SELECT DISTINCT depart_city as city FROM flights UNION SELECT DISTINCT arrive_city FROM flights ORDER BY 1")]
    return render_template("index.html", cities=cities)

# 1. Login + enrollment + recovery
@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        ff = request.form.get("ff_number", "").strip()
        password = request.form.get("password", "")
        u = query_db("SELECT * FROM users WHERE frequent_no = ?", (ff,), one=True)
        if u and check_password_hash(u["password_hash"], password):
            session["user_id"] = u["id"]
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid frequent flyer number or password.", "danger")
    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        name = request.form["name"].strip()
        address = request.form["address"].strip()
        phone = request.form["phone"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]
        ff = generate_ff_number()
        # Ensure uniqueness
        while query_db("SELECT 1 FROM users WHERE frequent_no = ?", (ff,), one=True):
            ff = generate_ff_number()
        if query_db("SELECT 1 FROM users WHERE email = ?", (email,), one=True):
            flash("Email already registered.", "warning")
        else:
            uid = execute_db("INSERT INTO users (frequent_no, name, address, phone, email, password_hash, miles) VALUES (?,?,?,?,?,?,?)",
                        (ff, name, address, phone, email, generate_password_hash(password), 30000))
            flash(f"Enrollment successful! Your frequent flyer number is {ff}. Please keep it safe.", "success")
            return redirect(url_for("login"))
    return render_template("signup.html")

@app.route("/forgot", methods=["GET", "POST"])
def forgot():
    # Simple recovery demo: lookup by email to display FF number and allow password reset
    if request.method == "POST":
        email = request.form.get("email", "").lower().strip()
        u = query_db("SELECT * FROM users WHERE email = ?", (email,), one=True)
        if not u:
            flash("No account found with that email.", "warning")
        else:
            # Show FF number and allow password reset inline
            new_pw = request.form.get("new_password", "").strip()
            if new_pw:
                execute_db("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(new_pw), u["id"]))
                flash("Password reset successful. Please log in.", "success")
                return redirect(url_for("login"))
            flash(f"Your Frequent Flyer Number is: {u['frequent_no']}. Enter a new password below to reset.", "info")
            return render_template("forgot.html", email=email, show_reset=True, ff=u["frequent_no"])
    return render_template("forgot.html", show_reset=False)

# 3. Book flights
@app.route("/book", methods=["GET", "POST"])
@login_required
def book():
    cities = [row["city"] for row in query_db("SELECT DISTINCT depart_city as city FROM flights UNION SELECT DISTINCT arrive_city FROM flights ORDER BY 1")]
    departing = []
    returning = []
    total_cost = None
    selected_out = None
    selected_back = None

    if request.method == "POST":
        step = request.form.get("step", "search")
        if step == "search":
            depart_city = request.form["depart_city"]
            arrive_city = request.form["arrive_city"]
            depart_date = request.form["depart_date"]
            return_date = request.form["return_date"]
            pax = int(request.form["passengers"])

            # Search flights on those dates
            departing = query_db("""
                SELECT * FROM flights
                WHERE depart_city=? AND arrive_city=? AND DATE(depart_datetime)=DATE(?)
                ORDER BY depart_datetime
            """, (depart_city, arrive_city, depart_date))

            returning = query_db("""
                SELECT * FROM flights
                WHERE depart_city=? AND arrive_city=? AND DATE(depart_datetime)=DATE(?)
                ORDER BY depart_datetime
            """, (arrive_city, depart_city, return_date))

            return render_template("book.html", cities=cities, departing=departing, returning=returning, pax=pax,
                                   depart_city=depart_city, arrive_city=arrive_city,
                                   depart_date=depart_date, return_date=return_date)

        elif step == "price":
            pax = int(request.form["pax"])
            out_id = int(request.form["out_id"])
            back_id = int(request.form["back_id"])
            out = query_db("SELECT * FROM flights WHERE id=?", (out_id,), one=True)
            back = query_db("SELECT * FROM flights WHERE id=?", (back_id,), one=True)
            miles = out["miles"] + back["miles"]
            # Simple pricing: $0.12 per mile per passenger
            total_cost = round(0.12 * miles * pax, 2)
            return render_template("confirm_booking.html", out=out, back=back, pax=pax, total_cost=total_cost, miles=miles)

        elif step == "pay":
            method = request.form["method"]
            pax = int(request.form["pax"])
            out_id = int(request.form["out_id"])
            back_id = int(request.form["back_id"])
            out = query_db("SELECT * FROM flights WHERE id=?", (out_id,), one=True)
            back = query_db("SELECT * FROM flights WHERE id=?", (back_id,), one=True)
            miles = out["miles"] + back["miles"]
            cost = round(0.12 * miles * pax, 2)
            user = user_by_id(session["user_id"])

            if method == "miles":
                if user["miles"] < 25000:
                    flash("You need at least 25,000 miles to pay by mileage.", "warning")
                    return render_template("confirm_booking.html", out=out, back=back, pax=pax, total_cost=cost, miles=miles)
                # Deduct flat 25,000
                execute_db("UPDATE users SET miles = miles - 25000 WHERE id=?", (user["id"],))
                cost = 0.0

            # Save reservation
            rid = execute_db("""
                INSERT INTO reservations (user_id, flight_out_id, flight_return_id, passengers, total_cost, paid_by, created_at)
                VALUES (?,?,?,?,?,?,?)
            """, (user["id"], out_id, back_id, pax, cost, method, dt.datetime.utcnow().isoformat()))

            flash("Reservation created! You can now reserve seats.", "success")
            return redirect(url_for("reserve_seats", reservation_id=rid))

    return render_template("book.html", cities=cities)

# 4. Reserve seats
@app.route("/reserve_seats/<int:reservation_id>", methods=["GET","POST"])
@login_required
def reserve_seats(reservation_id):
    res = query_db("SELECT * FROM reservations WHERE id=? AND user_id=?", (reservation_id, session["user_id"]), one=True)
    if not res:
        flash("Reservation not found.", "danger")
        return redirect(url_for("dashboard"))
    out = query_db("SELECT * FROM flights WHERE id=?", (res["flight_out_id"],), one=True)
    back = query_db("SELECT * FROM flights WHERE id=?", (res["flight_return_id"],), one=True)

    if request.method == "POST":
        selected = request.form.getlist("seats")
        # Ensure availability
        if len(selected) != res["passengers"]:
            flash(f"Please select exactly {res['passengers']} seat(s).", "warning")
        else:
            placeholders = ",".join("?" for _ in selected)
            rows = query_db(f"SELECT seat_label FROM seats WHERE flight_id=? AND seat_label IN ({placeholders}) AND is_reserved=0",
                            (out["id"], *selected))
            if len(rows) != len(selected):
                flash("Some seats just got taken. Please choose different seats.", "danger")
            else:
                for s in selected:
                    execute_db("UPDATE seats SET is_reserved=1, reservation_id=? WHERE flight_id=? AND seat_label=?",
                               (reservation_id, out["id"], s))
                flash("Seats reserved!", "success")
                return redirect(url_for("dashboard"))

    # Show seat map for outbound only (demo). Could repeat for return flight similarly.
    seat_rows = query_db("SELECT * FROM seats WHERE flight_id=? ORDER BY seat_label", (out["id"],))
    # Organize as rows A-F across 1..
    grid = {}
    for seat in seat_rows:
        label = seat["seat_label"]
        rownum = int(''.join(ch for ch in label if ch.isdigit()))
        col = ''.join(ch for ch in label if ch.isalpha())
        grid.setdefault(rownum, {})[col] = seat
    return render_template("reserve_seats.html", reservation=res, flight=out, grid=grid, cols=["A","B","C","D","E","F"])

# 5. Flight status (no login)
@app.route("/status", methods=["GET", "POST"])
def flight_status():
    results = []
    if request.method == "POST":
        flight_no = request.form.get("flight_no", "").strip().upper()
        date = request.form.get("date", "")
        depart_city = request.form.get("depart_city", "").strip()
        arrive_city = request.form.get("arrive_city", "").strip()
        q = "SELECT * FROM flights WHERE 1=1"
        args = []
        if flight_no:
            q += " AND flight_no = ?"
            args.append(flight_no)
        if date:
            q += " AND DATE(depart_datetime)=DATE(?)"
            args.append(date)
        if depart_city:
            q += " AND depart_city = ?"
            args.append(depart_city)
        if arrive_city:
            q += " AND arrive_city = ?"
            args.append(arrive_city)
        q += " ORDER BY depart_datetime"
        results = query_db(q, tuple(args))
    cities = [row["city"] for row in query_db("SELECT DISTINCT depart_city as city FROM flights UNION SELECT DISTINCT arrive_city FROM flights ORDER BY 1")]
    return render_template("status.html", results=results, cities=cities)

# 6. Flight schedules (no login)
@app.route("/schedules", methods=["GET", "POST"])
def schedules():
    results = []
    cities = [row["city"] for row in query_db("SELECT DISTINCT depart_city as city FROM flights UNION SELECT DISTINCT arrive_city FROM flights ORDER BY 1")]
    if request.method == "POST":
        depart_city = request.form["depart_city"]
        arrive_city = request.form["arrive_city"]
        date = request.form["date"]
        time = request.form["time"]
        # Show flights on/after time that day
        results = query_db("""
            SELECT *, 
            (SELECT COUNT(*) FROM seats s WHERE s.flight_id=f.id AND s.is_reserved=0) as seats_available
            FROM flights f
            WHERE depart_city=? AND arrive_city=? 
              AND DATE(depart_datetime)=DATE(?)
              AND TIME(depart_datetime) >= TIME(?)
            ORDER BY depart_datetime
        """, (depart_city, arrive_city, date, time))
    return render_template("schedules.html", results=results, cities=cities)

# 7. My account
@app.route("/dashboard", methods=["GET","POST"])
@login_required
def dashboard():
    user = user_by_id(session["user_id"])
    if request.method == "POST":
        fieldmap = {"address":"address", "phone":"phone", "email":"email", "password":"password"}
        for f in fieldmap:
            if f in request.form and request.form[f].strip():
                if f == "password":
                    execute_db("UPDATE users SET password_hash=? WHERE id=?", (generate_password_hash(request.form[f]), user["id"]))
                else:
                    execute_db(f"UPDATE users SET {fieldmap[f]}=? WHERE id=?", (request.form[f].strip(), user["id"]))
        flash("Account updated.", "success")
        return redirect(url_for("dashboard"))
    res = query_db("""
        SELECT r.*, fo.flight_no as out_no, fo.depart_city as out_from, fo.arrive_city as out_to, fo.depart_datetime as out_dep, fo.arrive_datetime as out_arr,
               fr.flight_no as back_no, fr.depart_city as back_from, fr.arrive_city as back_to, fr.depart_datetime as back_dep, fr.arrive_datetime as back_arr
        FROM reservations r
        JOIN flights fo ON fo.id = r.flight_out_id
        JOIN flights fr ON fr.id = r.flight_return_id
        WHERE r.user_id = ?
        ORDER BY r.created_at DESC
    """, (user["id"],))
    return render_template("dashboard.html", user=user, reservations=res)

# 8. Logout
@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

# Utility to initialize DB (dev only)
@app.cli.command("init-db")
def init_db():
    db = get_db()
    with app.open_resource("seed/schema.sql") as f:
        db.executescript(f.read().decode("utf-8"))
    with app.open_resource("seed/seed.sql") as f:
        db.executescript(f.read().decode("utf-8"))
    db.commit()
    print("Database initialized.")

if __name__ == "__main__":
    # Ensure DB exists
    Path(app.config["DATABASE"]).parent.mkdir(parents=True, exist_ok=True)
    if not Path(app.config["DATABASE"]).exists():
        with app.app_context():
            db = get_db()
            with app.open_resource("seed/schema.sql") as f:
                db.executescript(f.read().decode("utf-8"))
            with app.open_resource("seed/seed.sql") as f:
                db.executescript(f.read().decode("utf-8"))
            db.commit()
    app.run(debug=True)
