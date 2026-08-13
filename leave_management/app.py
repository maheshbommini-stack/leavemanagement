from flask import Flask, render_template, request, redirect, url_for, session, flash
import mysql.connector
from mysql.connector import Error
from functools import wraps

app = Flask(__name__)

# Secret key for Flask sessions
app.secret_key = "leave_management_secret_key"


# =========================================================
# DATABASE CONNECTION
# =========================================================

def get_db_connection():
    try:
        connection = mysql.connector.connect(
            host="localhost",
            user="root",
            password="YOUR_MYSQL_PASSWORD",
            database="leave_management"
        )

        return connection

    except Error as e:
        print("Database connection error:", e)
        return None


# =========================================================
# LOGIN REQUIRED DECORATOR
# =========================================================

def login_required(function):

    @wraps(function)
    def wrapper(*args, **kwargs):

        if "user_id" not in session:
            return redirect(url_for("login"))

        return function(*args, **kwargs)

    return wrapper


# =========================================================
# HOME
# =========================================================

@app.route("/")
def home():

    if "user_id" in session:

        if session.get("role") == "admin":
            return redirect(url_for("admin_dashboard"))

        return redirect(url_for("dashboard"))

    return redirect(url_for("login"))


# =========================================================
# REGISTER
# =========================================================

@app.route("/register", methods=["GET", "POST"])
def register():

    if request.method == "POST":

        name = request.form.get("name")
        email = request.form.get("email")
        department = request.form.get("department")
        password = request.form.get("password")
        confirm_password = request.form.get("confirm_password")

        # Check password
        if password != confirm_password:

            flash("Passwords do not match.", "danger")

            return redirect(url_for("register"))

        connection = get_db_connection()

        if connection is None:

            flash("Database connection failed.", "danger")

            return redirect(url_for("register"))

        cursor = connection.cursor(dictionary=True)

        # Check if email already exists
        cursor.execute(
            "SELECT id FROM users WHERE email = %s",
            (email,)
        )

        existing_user = cursor.fetchone()

        if existing_user:

            flash("Email already registered.", "warning")

            cursor.close()
            connection.close()

            return redirect(url_for("register"))

        # Insert user
        cursor.execute(
            """
            INSERT INTO users
            (name, email, department, password, role)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                name,
                email,
                department,
                password,
                "employee"
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

        flash("Registration successful. Please login.", "success")

        return redirect(url_for("login"))

    return render_template("register.html")


# =========================================================
# LOGIN
# =========================================================

@app.route("/login", methods=["GET", "POST"])
def login():

    if request.method == "POST":

        email = request.form.get("email")
        password = request.form.get("password")
        role = request.form.get("role")

        connection = get_db_connection()

        if connection is None:

            flash("Database connection failed.", "danger")

            return redirect(url_for("login"))

        cursor = connection.cursor(dictionary=True)

        cursor.execute(
            """
            SELECT *
            FROM users
            WHERE email = %s
            AND password = %s
            AND role = %s
            """,
            (
                email,
                password,
                role
            )
        )

        user = cursor.fetchone()

        cursor.close()
        connection.close()

        if user:

            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["role"] = user["role"]

            if user["role"] == "admin":

                return redirect(url_for("admin_dashboard"))

            return redirect(url_for("dashboard"))

        flash("Invalid email, password or role.", "danger")

        return redirect(url_for("login"))

    return render_template("login.html")


# =========================================================
# EMPLOYEE DASHBOARD
# =========================================================

@app.route("/dashboard")
@login_required
def dashboard():

    if session.get("role") != "employee":

        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()

    if connection is None:

        flash("Database connection failed.", "danger")

        return redirect(url_for("login"))

    cursor = connection.cursor(dictionary=True)

    user_id = session["user_id"]

    # Get user
    cursor.execute(
        "SELECT * FROM users WHERE id = %s",
        (user_id,)
    )

    user = cursor.fetchone()

    # Total leave
    total_leave = 20

    # Get approved leave requests
    cursor.execute(
        """
        SELECT
            COALESCE(
                SUM(DATEDIFF(to_date, from_date) + 1),
                0
            ) AS leave_taken
        FROM leave_requests
        WHERE user_id = %s
        AND status = 'Approved'
        """,
        (user_id,)
    )

    result = cursor.fetchone()

    leave_taken = result["leave_taken"] or 0

    remaining_leave = total_leave - leave_taken

    # Recent leaves
    cursor.execute(
        """
        SELECT *
        FROM leave_requests
        WHERE user_id = %s
        ORDER BY id DESC
        LIMIT 5
        """,
        (user_id,)
    )

    recent_leaves = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "dashboard.html",
        user=user,
        total_leave=total_leave,
        leave_taken=leave_taken,
        remaining_leave=remaining_leave,
        recent_leaves=recent_leaves
    )


# =========================================================
# APPLY LEAVE
# =========================================================

@app.route("/apply-leave", methods=["GET", "POST"])
@login_required
def apply_leave():

    if session.get("role") != "employee":

        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":

        leave_type = request.form.get("leave_type")
        from_date = request.form.get("from_date")
        to_date = request.form.get("to_date")
        reason = request.form.get("reason")

        connection = get_db_connection()

        if connection is None:

            flash("Database connection failed.", "danger")

            return redirect(url_for("apply_leave"))

        cursor = connection.cursor()

        cursor.execute(
            """
            INSERT INTO leave_requests
            (
                user_id,
                leave_type,
                from_date,
                to_date,
                reason,
                status
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            """,
            (
                session["user_id"],
                leave_type,
                from_date,
                to_date,
                reason,
                "Pending"
            )
        )

        connection.commit()

        cursor.close()
        connection.close()

        flash("Leave application submitted successfully.", "success")

        return redirect(url_for("leave_history"))

    return render_template("apply_leave.html")


# =========================================================
# LEAVE HISTORY
# =========================================================

@app.route("/leave-history")
@login_required
def leave_history():

    if session.get("role") != "employee":

        return redirect(url_for("admin_dashboard"))

    connection = get_db_connection()

    if connection is None:

        flash("Database connection failed.", "danger")

        return redirect(url_for("dashboard"))

    cursor = connection.cursor(dictionary=True)

    cursor.execute(
        """
        SELECT *
        FROM leave_requests
        WHERE user_id = %s
        ORDER BY id DESC
        """,
        (session["user_id"],)
    )

    leaves = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "leave_history.html",
        leaves=leaves
    )


# =========================================================
# CANCEL LEAVE
# =========================================================

@app.route("/cancel-leave/<int:leave_id>")
@login_required
def cancel_leave(leave_id):

    connection = get_db_connection()

    if connection is None:

        flash("Database connection failed.", "danger")

        return redirect(url_for("leave_history"))

    cursor = connection.cursor()

    cursor.execute(
        """
        DELETE FROM leave_requests
        WHERE id = %s
        AND user_id = %s
        AND status = 'Pending'
        """,
        (
            leave_id,
            session["user_id"]
        )
    )

    connection.commit()

    cursor.close()
    connection.close()

    flash("Leave request cancelled.", "success")

    return redirect(url_for("leave_history"))


# =========================================================
# ADMIN DASHBOARD
# =========================================================

@app.route("/admin/dashboard")
@login_required
def admin_dashboard():

    if session.get("role") != "admin":

        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    if connection is None:

        flash("Database connection failed.", "danger")

        return redirect(url_for("login"))

    cursor = connection.cursor(dictionary=True)

    # Total requests
    cursor.execute(
        "SELECT COUNT(*) AS total FROM leave_requests"
    )

    total_requests = cursor.fetchone()["total"]

    # Pending requests
    cursor.execute(
        """
        SELECT COUNT(*) AS total
        FROM leave_requests
        WHERE status = 'Pending'
        """
    )

    pending_requests = cursor.fetchone()["total"]

    # Approved requests
    cursor.execute(
        """
        SELECT COUNT(*) AS total
        FROM leave_requests
        WHERE status = 'Approved'
        """
    )

    approved_requests = cursor.fetchone()["total"]

    # All leave requests with employee details
    cursor.execute(
        """
        SELECT
            leave_requests.*,
            users.name,
            users.department
        FROM leave_requests
        JOIN users
        ON leave_requests.user_id = users.id
        ORDER BY leave_requests.id DESC
        """
    )

    leaves = cursor.fetchall()

    cursor.close()
    connection.close()

    return render_template(
        "admin_dashboard.html",
        total_requests=total_requests,
        pending_requests=pending_requests,
        approved_requests=approved_requests,
        leaves=leaves
    )


# =========================================================
# APPROVE LEAVE
# =========================================================

@app.route("/admin/approve/<int:leave_id>")
@login_required
def approve_leave(leave_id):

    if session.get("role") != "admin":

        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute(
        """
        UPDATE leave_requests
        SET status = 'Approved'
        WHERE id = %s
        """,
        (leave_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    flash("Leave approved successfully.", "success")

    return redirect(url_for("admin_dashboard"))


# =========================================================
# REJECT LEAVE
# =========================================================

@app.route("/admin/reject/<int:leave_id>")
@login_required
def reject_leave(leave_id):

    if session.get("role") != "admin":

        return redirect(url_for("dashboard"))

    connection = get_db_connection()

    cursor = connection.cursor()

    cursor.execute(
        """
        UPDATE leave_requests
        SET status = 'Rejected'
        WHERE id = %s
        """,
        (leave_id,)
    )

    connection.commit()

    cursor.close()
    connection.close()

    flash("Leave rejected.", "success")

    return redirect(url_for("admin_dashboard"))


# =========================================================
# LOGOUT
# =========================================================

@app.route("/logout")
def logout():

    session.clear()

    return redirect(url_for("login"))


# =========================================================
# RUN APPLICATION
# =========================================================

if __name__ == "__main__":

    app.run(
        debug=True
    )