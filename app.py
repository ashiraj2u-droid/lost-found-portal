
from flask import Flask, render_template, request, redirect, flash, session
from database import create_tables, get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "lost_found_secret_key"

create_tables()


# Clear old error messages but preserve success messages
def clear_old_flashes():
    flashes = session.get("_flashes", [])

    remaining = [
        (category, message)
        for category, message in flashes
        if category in ("success", "info")
    ]

    if remaining:
        session["_flashes"] = remaining
    else:
        session.pop("_flashes", None)


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "GET":
        clear_old_flashes()

    if request.method == "POST":

        name = request.form["name"].strip()
        email = request.form["email"].strip().lower()
        password = request.form["password"]

        if not name or not email or not password:
            flash("Please fill all fields.", "error")
            return render_template("register.html")

        hashed_password = generate_password_hash(password)
        conn = get_db_connection()

        try:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, hashed_password)
            )

            conn.commit()
            flash("Registration successful! Please login.", "success")
            return redirect("/login")

        except Exception:
            flash("Email already registered.", "error")

        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "GET":
        clear_old_flashes()

    if request.method == "POST":

        email = request.form["email"].strip().lower()
        password = request.form["password"]

        conn = get_db_connection()

        try:
            user = conn.execute(
                "SELECT * FROM users WHERE email = ?",
                (email,)
            ).fetchone()

        finally:
            conn.close()

        if user and check_password_hash(user["password"], password):

            session["user_id"] = user["id"]
            session["user_name"] = user["name"]

            return redirect("/")

        flash("Invalid email or password!", "error")

    return render_template("login.html")


@app.route("/report-lost", methods=["GET", "POST"])
def report_lost():

    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO lost_items
                (user_id, item_name, category, description, location, date, contact)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                session["user_id"],
                request.form["item_name"],
                request.form["category"],
                request.form["description"],
                request.form["location"],
                request.form["date"],
                request.form["contact"]
            ))

            conn.commit()

        finally:
            conn.close()

        flash("Lost item report submitted successfully!", "success")
        return redirect("/")

    return render_template("report_lost.html")


@app.route("/report-found", methods=["GET", "POST"])
def report_found():

    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":

        conn = get_db_connection()

        try:
            conn.execute("""
                INSERT INTO found_items
                (user_id, item_name, category, description, location, date, contact)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                session["user_id"],
                request.form["item_name"],
                request.form["category"],
                request.form["description"],
                request.form["location"],
                request.form["date"],
                request.form["contact"]
            ))

            conn.commit()

        finally:
            conn.close()

        flash("Found item report submitted successfully!", "success")
        return redirect("/")

    return render_template("report_found.html")


@app.route("/items")
def view_items():

    search = request.args.get("search", "").strip()

    conn = get_db_connection()

    try:
        lost_items = conn.execute(
            "SELECT * FROM lost_items WHERE item_name LIKE ? ORDER BY id DESC",
            ('%' + search + '%',)
        ).fetchall()

        found_items = conn.execute(
            "SELECT * FROM found_items WHERE item_name LIKE ? ORDER BY id DESC",
            ('%' + search + '%',)
        ).fetchall()

    finally:
        conn.close()

    return render_template(
        "items.html",
        lost_items=lost_items,
        found_items=found_items,
        search=search
    )


@app.route("/delete-lost/<int:item_id>", methods=["POST"])
def delete_lost(item_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    try:
        conn.execute(
            "DELETE FROM lost_items WHERE id = ? AND user_id = ?",
            (item_id, session["user_id"])
        )

        conn.commit()

    finally:
        conn.close()

    flash("Lost item deleted successfully!", "success")
    return redirect("/items")


@app.route("/delete-found/<int:item_id>", methods=["POST"])
def delete_found(item_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    try:
        conn.execute(
            "DELETE FROM found_items WHERE id = ? AND user_id = ?",
            (item_id, session["user_id"])
        )

        conn.commit()

    finally:
        conn.close()

    flash("Found item deleted successfully!", "success")
    return redirect("/items")


# Dashboard with Statistics
@app.route("/dashboard")
def dashboard():

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    try:
        lost_items = conn.execute(
            "SELECT * FROM lost_items WHERE user_id = ? ORDER BY id DESC",
            (session["user_id"],)
        ).fetchall()

        found_items = conn.execute(
            "SELECT * FROM found_items WHERE user_id = ? ORDER BY id DESC",
            (session["user_id"],)
        ).fetchall()

        total_lost = len(lost_items)
        total_found = len(found_items)
        total_reports = total_lost + total_found

    finally:
        conn.close()

    return render_template(
        "dashboard.html",
        lost_items=lost_items,
        found_items=found_items,
        total_lost=total_lost,
        total_found=total_found,
        total_reports=total_reports
    )


@app.route("/edit-lost/<int:item_id>", methods=["GET", "POST"])
def edit_lost(item_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    try:
        item = conn.execute(
            "SELECT * FROM lost_items WHERE id = ? AND user_id = ?",
            (item_id, session["user_id"])
        ).fetchone()

        if item is None:
            flash("Item not found!", "error")
            return redirect("/dashboard")

        if request.method == "POST":

            conn.execute("""
                UPDATE lost_items
                SET item_name = ?, category = ?, description = ?,
                    location = ?, date = ?, contact = ?
                WHERE id = ? AND user_id = ?
            """, (
                request.form["item_name"],
                request.form["category"],
                request.form["description"],
                request.form["location"],
                request.form["date"],
                request.form["contact"],
                item_id,
                session["user_id"]
            ))

            conn.commit()

            flash("Lost item updated successfully!", "success")
            return redirect("/dashboard")

    finally:
        conn.close()

    return render_template("edit_item.html", item=item, item_type="Lost")


@app.route("/edit-found/<int:item_id>", methods=["GET", "POST"])
def edit_found(item_id):

    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

    try:
        item = conn.execute(
            "SELECT * FROM found_items WHERE id = ? AND user_id = ?",
            (item_id, session["user_id"])
        ).fetchone()

        if item is None:
            flash("Item not found!", "error")
            return redirect("/dashboard")

        if request.method == "POST":

            conn.execute("""
                UPDATE found_items
                SET item_name = ?, category = ?, description = ?,
                    location = ?, date = ?, contact = ?
                WHERE id = ? AND user_id = ?
            """, (
                request.form["item_name"],
                request.form["category"],
                request.form["description"],
                request.form["location"],
                request.form["date"],
                request.form["contact"],
                item_id,
                session["user_id"]
            ))

            conn.commit()

            flash("Found item updated successfully!", "success")
            return redirect("/dashboard")

    finally:
        conn.close()

    return render_template("edit_item.html", item=item, item_type="Found")


@app.route("/logout")
def logout():

    session.clear()
    return redirect("/")


if __name__ == "__main__":
    app.run(
        host="127.0.0.1",
        port=5001,
        debug=False,
        use_reloader=False,
        threaded=True
    )
