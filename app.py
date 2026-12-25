
from flask import Flask, render_template, request, redirect, flash, session
from database import create_tables, get_db_connection
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "lost_found_secret_key"

create_tables()


@app.route("/")
def home():
    return render_template("index.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form["name"]
        email = request.form["email"]
        password = request.form["password"]

        hashed_password = generate_password_hash(password)
        conn = get_db_connection()

        try:
            conn.execute(
                "INSERT INTO users (name, email, password) VALUES (?, ?, ?)",
                (name, email, hashed_password)
            )
            conn.commit()
            flash("Registration successful! Please login.")
            return redirect("/login")
        except Exception:
            flash("Email already registered.")
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form["email"]
        password = request.form["password"]

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?", (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            return redirect("/")

        flash("Invalid email or password!")

    return render_template("login.html")


@app.route("/report-lost", methods=["GET", "POST"])
def report_lost():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        conn = get_db_connection()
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
        conn.close()

        flash("Lost item report submitted successfully!")
        return redirect("/")

    return render_template("report_lost.html")


@app.route("/report-found", methods=["GET", "POST"])
def report_found():
    if "user_id" not in session:
        return redirect("/login")

    if request.method == "POST":
        conn = get_db_connection()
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
        conn.close()

        flash("Found item report submitted successfully!")
        return redirect("/")

    return render_template("report_found.html")


@app.route("/items")
def view_items():
    search = request.args.get("search", "").strip()
    conn = get_db_connection()

    lost_items = conn.execute(
        "SELECT * FROM lost_items WHERE item_name LIKE ? ORDER BY id DESC",
        ('%' + search + '%',)
    ).fetchall()

    found_items = conn.execute(
        "SELECT * FROM found_items WHERE item_name LIKE ? ORDER BY id DESC",
        ('%' + search + '%',)
    ).fetchall()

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
    conn.execute(
        "DELETE FROM lost_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"])
    )
    conn.commit()
    conn.close()

    flash("Lost item deleted successfully!")
    return redirect("/items")


@app.route("/delete-found/<int:item_id>", methods=["POST"])
def delete_found(item_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    conn.execute(
        "DELETE FROM found_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"])
    )
    conn.commit()
    conn.close()

    flash("Found item deleted successfully!")
    return redirect("/items")


# Dashboard with Statistics
@app.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()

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
    item = conn.execute(
        "SELECT * FROM lost_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"])
    ).fetchone()

    if item is None:
        conn.close()
        flash("Item not found!")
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
        conn.close()

        flash("Lost item updated successfully!")
        return redirect("/dashboard")

    conn.close()
    return render_template("edit_item.html", item=item, item_type="Lost")


@app.route("/edit-found/<int:item_id>", methods=["GET", "POST"])
def edit_found(item_id):
    if "user_id" not in session:
        return redirect("/login")

    conn = get_db_connection()
    item = conn.execute(
        "SELECT * FROM found_items WHERE id = ? AND user_id = ?",
        (item_id, session["user_id"])
    ).fetchone()

    if item is None:
        conn.close()
        flash("Item not found!")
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
        conn.close()

        flash("Found item updated successfully!")
        return redirect("/dashboard")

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
