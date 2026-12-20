import os
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, flash, session, send_from_directory, abort
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import mysql.connector
from mysql.connector import Error

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"pdf", "ppt", "pptx", "doc", "docx"}
MAX_FILE_SIZE = 10 * 1024 * 1024  # 10 MB

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-key-before-deployment")
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = MAX_FILE_SIZE

DB_CONFIG = {
    "host": os.environ.get("DB_HOST", "localhost"),
    "user": os.environ.get("DB_USER", "root"),
    "password": os.environ.get("DB_PASSWORD", ""),
    "database": os.environ.get("DB_NAME", "student_resource_library"),
}

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

def get_db():
    return mysql.connector.connect(**DB_CONFIG)

def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS

def login_required(view):
    @wraps(view)
    def wrapped(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in first.", "warning")
            return redirect(url_for("login"))
        return view(*args, **kwargs)
    return wrapped

def admin_required(view):
    @wraps(view)
    @login_required
    def wrapped(*args, **kwargs):
        if not session.get("is_admin"):
            abort(403)
        return view(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    query = request.args.get("q", "").strip()
    subject = request.args.get("subject", "").strip()
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    sql = """
        SELECT r.id, r.title, r.subject, r.semester, r.description, r.original_filename,
               r.created_at, u.name AS uploader
        FROM resources r JOIN users u ON r.user_id = u.id
        WHERE r.status = 'approved'
    """
    params = []
    if query:
        sql += " AND (r.title LIKE %s OR r.subject LIKE %s OR r.description LIKE %s)"
        params += [f"%{query}%"] * 3
    if subject:
        sql += " AND r.subject = %s"
        params.append(subject)
    sql += " ORDER BY r.created_at DESC"
    cursor.execute(sql, tuple(params))
    resources = cursor.fetchall()
    cursor.execute("SELECT DISTINCT subject FROM resources WHERE status='approved' AND subject <> '' ORDER BY subject")
    subjects = [row["subject"] for row in cursor.fetchall()]
    cursor.close()
    conn.close()
    return render_template("index.html", resources=resources, subjects=subjects, q=query, selected_subject=subject)

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        semester = request.form.get("semester", "").strip()
        branch = request.form.get("branch", "").strip()
        if not all([name, email, password, semester, branch]):
            flash("Please fill in all fields.", "danger")
            return render_template("register.html")
        if len(password) < 8:
            flash("Password must be at least 8 characters.", "danger")
            return render_template("register.html")
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (name,email,password_hash,semester,branch) VALUES (%s,%s,%s,%s,%s)",
                (name, email, generate_password_hash(password), semester, branch)
            )
            conn.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except Error as e:
            conn.rollback()
            if getattr(e, "errno", None) == 1062:
                flash("This email is already registered.", "danger")
            else:
                app.logger.exception("Registration failed")
                flash("Could not create account. Check database settings.", "danger")
        finally:
            cursor.close()
            conn.close()
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        conn = get_db()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT * FROM users WHERE email=%s", (email,))
        user = cursor.fetchone()
        cursor.close()
        conn.close()
        if user and check_password_hash(user["password_hash"], password):
            session.clear()
            session["user_id"] = user["id"]
            session["name"] = user["name"]
            session["is_admin"] = bool(user["is_admin"])
            flash("Welcome back!", "success")
            return redirect(url_for("dashboard"))
        flash("Invalid email or password.", "danger")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    flash("You have been logged out.", "info")
    return redirect(url_for("index"))

@app.route("/dashboard")
@login_required
def dashboard():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT COUNT(*) AS total FROM resources WHERE user_id=%s", (session["user_id"],))
    total_uploads = cursor.fetchone()["total"]
    cursor.execute("""
        SELECT r.id, r.title, r.subject, r.status, r.created_at
        FROM resources r WHERE r.user_id=%s ORDER BY r.created_at DESC
    """, (session["user_id"],))
    my_resources = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("dashboard.html", total_uploads=total_uploads, resources=my_resources)

@app.route("/upload", methods=["GET", "POST"])
@login_required
def upload():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        subject = request.form.get("subject", "").strip()
        semester = request.form.get("semester", "").strip()
        description = request.form.get("description", "").strip()
        file = request.files.get("resource_file")
        if not all([title, subject, semester, file]) or not file.filename:
            flash("Please complete all required fields and choose a file.", "danger")
            return render_template("upload.html")
        if not allowed_file(file.filename):
            flash("Allowed formats: PDF, PPT, PPTX, DOC and DOCX.", "danger")
            return render_template("upload.html")
        safe_name = secure_filename(file.filename)
        stored_name = f"{session['user_id']}_{os.urandom(8).hex()}_{safe_name}"
        file.save(os.path.join(UPLOAD_FOLDER, stored_name))
        conn = get_db()
        cursor = conn.cursor()
        try:
            cursor.execute("""
                INSERT INTO resources (user_id,title,subject,semester,description,original_filename,stored_filename,status)
                VALUES (%s,%s,%s,%s,%s,%s,%s,'pending')
            """, (session["user_id"], title, subject, semester, description, safe_name, stored_name))
            conn.commit()
            flash("Resource uploaded and sent for admin approval.", "success")
            return redirect(url_for("dashboard"))
        except Error:
            conn.rollback()
            try:
                os.remove(os.path.join(UPLOAD_FOLDER, stored_name))
            except OSError:
                pass
            app.logger.exception("Upload record could not be saved")
            flash("Upload failed. Please try again.", "danger")
        finally:
            cursor.close()
            conn.close()
    return render_template("upload.html")

@app.route("/download/<int:resource_id>")
@login_required
def download(resource_id):
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT stored_filename, original_filename, status FROM resources WHERE id=%s", (resource_id,))
    resource = cursor.fetchone()
    cursor.close()
    conn.close()
    if not resource or (resource["status"] != "approved" and not session.get("is_admin")):
        abort(404)
    return send_from_directory(UPLOAD_FOLDER, resource["stored_filename"],
                               as_attachment=True, download_name=resource["original_filename"])

@app.route("/admin")
@admin_required
def admin():
    conn = get_db()
    cursor = conn.cursor(dictionary=True)
    cursor.execute("""
        SELECT r.id,r.title,r.subject,r.semester,r.description,r.original_filename,r.created_at,u.name AS uploader
        FROM resources r JOIN users u ON r.user_id=u.id
        WHERE r.status='pending' ORDER BY r.created_at ASC
    """)
    pending = cursor.fetchall()
    cursor.close()
    conn.close()
    return render_template("admin.html", resources=pending)

@app.route("/admin/resource/<int:resource_id>/<action>", methods=["POST"])
@admin_required
def moderate_resource(resource_id, action):
    if action not in {"approve", "reject"}:
        abort(400)
    new_status = "approved" if action == "approve" else "rejected"
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute("UPDATE resources SET status=%s WHERE id=%s AND status='pending'", (new_status, resource_id))
    conn.commit()
    cursor.close()
    conn.close()
    flash(f"Resource {new_status}.", "success")
    return redirect(url_for("admin"))

@app.errorhandler(413)
def too_large(_error):
    flash("File is too large. Maximum upload size is 10 MB.", "danger")
    return redirect(url_for("upload"))

if __name__ == "__main__":
    app.run(debug=True)
