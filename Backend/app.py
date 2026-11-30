
import hmac
import re
from flask_cors import CORS
import os
import hashlib
from datetime import datetime, timezone
from functools import wraps

from flask import (
    Flask, request, jsonify, send_from_directory
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename

# ---------------- CONFIGURATION ----------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)

CORS(
    app,
    supports_credentials=True,
    origins=["http://127.0.0.1:5500", "http://localhost:5500"]
)

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_HTTPONLY"] = True

app.config["SECRET_KEY"] = os.environ.get(
    "SECRET_KEY", "change-this-development-secret"
)
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(BASE_DIR, "securexshare.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)

# --------sepatere API token---------

AGENT_API_TOKEN = os.environ.get("AGENT_API_TOKEN")
AGENT_USER_ID = os.environ.get("AGENT_USER_ID")

# ---------------- DATABASE MODELS ----------------

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


class FileRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_hash = db.Column(db.String(64), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Activity(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=True)
    action = db.Column(db.String(100), nullable=False)
    details = db.Column(db.String(500))
    timestamp = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


def log_activity(action, details=""):
    event = Activity(
        user_id=current_user.id if current_user.is_authenticated else None,
        action=action,
        details=details
    )
    db.session.add(event)
    db.session.commit()


@login_manager.user_loader
def load_user(user_id):
    return db.session.get(User, int(user_id))


# ---------------- HOME ----------------

@app.route("/")
def home():
    return jsonify({
        "message": "Welcome to SecureXShare Backend",
        "status": "Running"
    })


# ---------------- USER REGISTRATION ----------------

@app.route("/api/register", methods=["POST"])
def register():
    data = request.get_json(silent=True) or {}

    username = data.get("username", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not username or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    if len(password) < 8:
        return jsonify({"error": "Password must be at least 8 characters"}), 400

    if User.query.filter(
        (User.username == username) | (User.email == email)
    ).first():
        return jsonify({"error": "Username or email already exists"}), 409

    user = User(
        username=username,
        email=email,
        password=generate_password_hash(password)
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({"message": "Registration successful"}), 201


# ---------------- USER LOGIN ----------------

@app.route("/api/login", methods=["POST"])
def login():
    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, password):
        return jsonify({"error": "Invalid email or password"}), 401

    login_user(user)

    log_activity("LOGIN", f"{user.username} logged in")

    return jsonify({
        "message": "Login successful",
        "username": user.username
    })


# ---------------- USER LOGOUT ----------------

@app.route("/api/logout", methods=["POST"])
@login_required
def logout():
    log_activity("LOGOUT", f"{current_user.username} logged out")
    logout_user()

    return jsonify({"message": "Logout successful"})


# ---------------- FILE UPLOAD ----------------

@app.route("/api/files/upload", methods=["POST"])
@login_required
def upload_file():

    if "file" not in request.files:
        return jsonify({"error": "No file selected"}), 400

    file = request.files["file"]

    if not file.filename:
        return jsonify({"error": "Invalid filename"}), 400

    original_name = secure_filename(file.filename)

    if not original_name:
        return jsonify({"error": "Invalid filename"}), 400

    stored_name = f"{current_user.id}_{os.urandom(16).hex()}_{original_name}"
    file_path = os.path.join(UPLOAD_FOLDER, stored_name)

    file_data = file.read()

    if not file_data:
        return jsonify({"error": "Empty files are not allowed"}), 400

    # Calculate SHA-256 hash
    file_hash = hashlib.sha256(file_data).hexdigest()

    with open(file_path, "wb") as output:
        output.write(file_data)

    record = FileRecord(
        original_name=original_name,
        stored_name=stored_name,
        file_hash=file_hash,
        size=len(file_data),
        user_id=current_user.id
    )

    db.session.add(record)
    db.session.commit()

    log_activity(
        "FILE UPLOAD",
        f"Uploaded {original_name}; SHA256: {file_hash}"
    )

    return jsonify({
        "message": "File uploaded successfully",
        "filename": original_name,
        "sha256": file_hash
    }), 201


# ---------------- LIST USER FILES ----------------

@app.route("/api/files", methods=["GET"])
@login_required
def list_files():

    files = FileRecord.query.filter_by(
        user_id=current_user.id
    ).order_by(FileRecord.uploaded_at.desc()).all()

    return jsonify([
        {
            "id": f.id,
            "filename": f.original_name,
            "size": f.size,
            "sha256": f.file_hash,
            "uploaded_at": f.uploaded_at.isoformat()
        }
        for f in files
    ])


# ---------------- FILE DOWNLOAD ----------------

@app.route("/api/files/<int:file_id>/download", methods=["GET"])
@login_required
def download_file(file_id):

    record = FileRecord.query.filter_by(
        id=file_id,
        user_id=current_user.id
    ).first_or_404()

    log_activity("FILE DOWNLOAD", record.original_name)

    return send_from_directory(
        UPLOAD_FOLDER,
        record.stored_name,
        as_attachment=True,
        download_name=record.original_name
    )


# ---------------- FILE INTEGRITY VERIFICATION ----------------

@app.route("/api/files/<int:file_id>/verify", methods=["POST"])
@login_required
def verify_file(file_id):

    record = FileRecord.query.filter_by(
        id=file_id,
        user_id=current_user.id
    ).first_or_404()

    file_path = os.path.join(UPLOAD_FOLDER, record.stored_name)

    if not os.path.isfile(file_path):
        return jsonify({
            "status": "MISSING",
            "message": "File not found in storage"
        }), 404

    hasher = hashlib.sha256()

    with open(file_path, "rb") as stored_file:
        for chunk in iter(lambda: stored_file.read(1024 * 1024), b""):
            hasher.update(chunk)

    current_hash = hasher.hexdigest()
    is_valid = current_hash == record.file_hash

    log_activity(
        "INTEGRITY CHECK",
        f"{record.original_name}: {'PASS' if is_valid else 'FAIL'}"
    )

    return jsonify({
        "filename": record.original_name,
        "original_hash": record.file_hash,
        "current_hash": current_hash,
        "integrity": "PASS" if is_valid else "FAILED"
    })


# ---------------- DASHBOARD STATISTICS ----------------

@app.route("/api/dashboard/stats", methods=["GET"])
@login_required
def dashboard_stats():

    total_files = FileRecord.query.filter_by(
        user_id=current_user.id
    ).count()

    total_events = Activity.query.filter_by(
        user_id=current_user.id
    ).count()

    return jsonify({
        "total_files": total_files,
        "total_events": total_events,
        "username": current_user.username
    })


# ---------------- ACTIVITY LOGS ----------------

@app.route("/api/events", methods=["GET"])
@login_required
def get_events():

    events = Activity.query.filter_by(
        user_id=current_user.id
    ).order_by(Activity.timestamp.desc()).limit(100).all()

    return jsonify([
        {
            "action": event.action,
            "details": event.details,
            "timestamp": event.timestamp.isoformat()
        }
        for event in events
    ])

#------- Agent Viewer-------

class AgentEvent(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    agent_id = db.Column(db.String(100), nullable=False)
    event_type = db.Column(db.String(20), nullable=False)
    filename = db.Column(db.String(255), nullable=False)
    file_hash = db.Column(db.String(64), nullable=True)

    timestamp = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )


# ---------------- MONITORING AGENT API ----------------

@app.route("/api/agent/events", methods=["POST"])
def receive_agent_event():

    if not AGENT_API_TOKEN:
        return jsonify({
            "error": "Agent authentication is not configured"
        }), 503

    auth_header = request.headers.get("Authorization", "")
    expected_header = f"Bearer {AGENT_API_TOKEN}"

    if not hmac.compare_digest(auth_header, expected_header):
        return jsonify({"error": "Unauthorized"}), 401

    data = request.get_json(silent=True) or {}

    event_type = data.get("event_type", "").upper()
    filename = data.get("filename", "")
    file_hash = data.get("file_hash")
    agent_id = data.get("agent_id", "")

    allowed_events = {"CREATED", "MODIFIED", "DELETED"}

    if event_type not in allowed_events:
        return jsonify({"error": "Invalid event type"}), 400

    if (
        not isinstance(filename, str)
        or not filename
        or len(filename) > 255
        or filename != os.path.basename(filename)
    ):
        return jsonify({"error": "Invalid filename"}), 400

    if (
        not isinstance(agent_id, str)
        or not agent_id
        or len(agent_id) > 100
    ):
        return jsonify({"error": "Invalid agent ID"}), 400

    if file_hash is not None:
        if (
            not isinstance(file_hash, str)
            or not re.fullmatch(r"[a-fA-F0-9]{64}", file_hash)
        ):
            return jsonify({"error": "Invalid SHA-256 hash"}), 400

    user_id = int(AGENT_USER_ID) if AGENT_USER_ID else None

    if user_id is not None and db.session.get(User, user_id) is None:
        return jsonify({"error": "Configured agent user does not exist"}), 500

    event = AgentEvent(
        user_id=user_id,
        agent_id=agent_id,
        event_type=event_type,
        filename=filename,
        file_hash=file_hash
    )

    db.session.add(event)

    db.session.add(Activity(
        user_id=user_id,
        action=f"FILE {event_type}",
        details=f"{filename}; SHA256: {file_hash or 'Unavailable'}"
    ))

    db.session.commit()

    return jsonify({
        "message": "Monitoring event received",
        "event_id": event.id
    }), 201


# ---------------- INITIALIZE DATABASE ----------------

with app.app_context():
    db.create_all()



# ---------------- MONITORING EVENT HISTORY ----------------

@app.route("/api/agent/events", methods=["GET"])
@login_required
def get_agent_events():

    events = AgentEvent.query.filter_by(
        user_id=current_user.id
    ).order_by(
        AgentEvent.timestamp.desc()
    ).limit(100).all()

    return jsonify([
        {
            "id": event.id,
            "agent_id": event.agent_id,
            "event_type": event.event_type,
            "filename": event.filename,
            "sha256": event.file_hash,
            "timestamp": event.timestamp.isoformat()
        }
        for event in events
    ])



# ---------------- RUN SERVER ----------------

if __name__ == "__main__":
    app.run(debug=True)
