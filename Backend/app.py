
import hmac
import re
from flask_cors import CORS
import os
import secrets
import string
import hashlib
from flask_cors import CORS
from datetime import datetime, timezone, timedelta
from functools import wraps
from flask_wtf.csrf import CSRFProtect, generate_csrf, session
from flask import (
    Flask, request, jsonify, send_from_directory,
    send_file as flask_send_file, session
)
from flask_sqlalchemy import SQLAlchemy
from flask_login import (
    LoginManager, UserMixin, login_user,
    logout_user, login_required, current_user
)
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address


# ---------------- CONFIGURATION ----------------

BASE_DIR = os.path.abspath(os.path.dirname(__file__))
UPLOAD_FOLDER = os.path.join(BASE_DIR, "uploads")

os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app = Flask(__name__)

APP_ENV = os.environ.get(
    "APP_ENV", "development"
).strip().lower()

IS_PRODUCTION = APP_ENV == "production"

if APP_ENV not in ("development", "production"):
    raise RuntimeError("Invalid APP_ENV configuration.")

csrf = CSRFProtect(app)

DEBUG_MODE = os.environ.get(
    "FLASK_DEBUG", "false"
).strip().lower() in ("1", "true", "yes")

app.config["DEBUG"] = DEBUG_MODE

# ------------------------------------------
# RATE LIMITING CONFIGURATION
# ------------------------------------------

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=[],
    storage_uri="memory://"
)

# ------------------------------------------
# SECUREXSHARE BACKEND HEALTH CHECK
# ------------------------------------------

@app.route("/api/health", methods=["GET"])
def health_check():
    return jsonify({
        "status": "ok",
        "message": "SecureXShare backend is running"
    }), 200

@app.route("/api/csrf-token", methods=["GET"])
def get_csrf_token():
    return jsonify({
        "csrf_token": generate_csrf()
    })

CORS(
    app,
    supports_credentials=True,
    origins=[
        "http://127.0.0.1:5500",
        "http://localhost:5500"
    ],
    allow_headers=[
        "Content-Type",
        "X-CSRFToken"
    ],
    methods=[
        "GET",
        "POST",
        "PUT",
        "PATCH",
        "DELETE",
        "OPTIONS"
    ]
)

# ------------------------------------------
# SESSION AND COOKIE SECURITY
# ------------------------------------------

app.config["SESSION_COOKIE_NAME"] = "securexshare_session"

app.config["SESSION_COOKIE_HTTPONLY"] = True

app.config["SESSION_COOKIE_SECURE"] = IS_PRODUCTION

app.config["SESSION_COOKIE_SAMESITE"] = "Lax"

app.config["SESSION_COOKIE_PATH"] = "/"

app.config["PERMANENT_SESSION_LIFETIME"] = 1800

app.config["REMEMBER_COOKIE_HTTPONLY"] = True

app.config["REMEMBER_COOKIE_SECURE"] = IS_PRODUCTION

app.config["REMEMBER_COOKIE_SAMESITE"] = "Lax"

SECRET_KEY = os.environ.get("SECRET_KEY")

if not SECRET_KEY:
    raise RuntimeError(
        "SECRET_KEY environment variable is not configured."
    )

app.config["SECRET_KEY"] = SECRET_KEY
app.config["SQLALCHEMY_DATABASE_URI"] = (
    "sqlite:///" + os.path.join(BASE_DIR, "securexshare.db")
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

# Maximum upload size: 500 MB
app.config["MAX_CONTENT_LENGTH"] = 100 * 1024 * 1024

# Allowed file extensions
ALLOWED_EXTENSIONS = {
    ".pdf",
    ".docx",
    ".xlsx",
    ".pptx",
    ".txt",
    ".csv",
    ".jpg",
    ".jpeg",
    ".png",
    ".gif",
    ".webp",
    ".zip"
}

db = SQLAlchemy(app)

login_manager = LoginManager()
login_manager.init_app(app)

# --------sepatere API token---------

AGENT_API_TOKEN = os.environ.get("AGENT_API_TOKEN")
AGENT_USER_ID = os.environ.get("AGENT_USER_ID")
AGENT_ONLINE_THRESHOLD_SECONDS = int(
    os.environ.get("AGENT_ONLINE_THRESHOLD_SECONDS", "120")
)

# ---------------- SUPER ADMIN CONFIGURATION ----------------

SUPER_ADMIN_EMAIL = os.environ.get(
    "SUPER_ADMIN_EMAIL", ""
).strip().lower()

# ---------------- DATABASE MODEL OF USER_ID ----------------

class User(UserMixin, db.Model):
    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.String(20),
        unique=True,
        nullable=False
    )
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password = db.Column(db.String(255), nullable=False)


# ==========================================
# SECUREXSHARE - ALERT SYSTEM MODEL
# ==========================================

class Alert(db.Model):
    __tablename__ = "alerts"

    id = db.Column(db.Integer, primary_key=True)

    title = db.Column(db.String(200), nullable=False)

    message = db.Column(db.Text, nullable=False)

    severity = db.Column(
        db.String(20),
        nullable=False,
        default="LOW"
    )

    category = db.Column(
        db.String(50),
        nullable=False
    )

    status = db.Column(
        db.String(30),
        nullable=False,
        default="NEW"
    )

    # User who should receive this alert
    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    # Related monitoring agent
    agent_id = db.Column(
        db.String(100),
        nullable=True
    )

    # Related activity event
    event_id = db.Column(
        db.Integer,
        nullable=True
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    resolved_at = db.Column(
        db.DateTime,
        nullable=True
    )

    event_type = db.Column(
        db.String(100),
        nullable=False
    )

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "message": self.message,
            "severity": self.severity,
            "category": self.category,
            "status": self.status,
            "user_id": self.user_id,
            "agent_id": self.agent_id,
            "event_id": self.event_id,
            "created_at": self.created_at.isoformat()
                if self.created_at else None,
            "resolved_at": self.resolved_at.isoformat()
                if self.resolved_at else None,
            "event_type": self.event_type
        }


# ==========================================
# SECUREXSHARE - ALERT GENERATION ENGINE
# ==========================================

ALERT_EVENT_CONFIG = {

    # SECURITY ALERTS
    "UNAUTHORIZED_ACCESS": {
        "category": "SECURITY",
        "severity": "CRITICAL"
    },
    "SUSPICIOUS_LOGIN": {
        "category": "SECURITY",
        "severity": "CRITICAL"
    },
    "MULTIPLE_FAILED_LOGINS": {
        "category": "SECURITY",
        "severity": "CRITICAL"
    },

    # FILE MONITORING ALERTS
    "FILE_MODIFIED": {
        "category": "FILE",
        "severity": "HIGH"
    },
    "FILE_DELETED": {
        "category": "FILE",
        "severity": "HIGH"
    },
    "HASH_MISMATCH": {
        "category": "FILE",
        "severity": "CRITICAL"
    },

    # TRANSFER ALERTS
    "FILE_UPLOADED": {
        "category": "TRANSFER",
        "severity": "LOW"
    },
    "FILE_RECEIVED": {
        "category": "TRANSFER",
        "severity": "LOW"
    },
    "TRANSFER_COMPLETED": {
        "category": "TRANSFER",
        "severity": "LOW"
    },
    "TRANSFER_CANCELLED": {
        "category": "TRANSFER",
        "severity": "MEDIUM"
    },

    # AGENT ALERTS
    "AGENT_DISCONNECTED": {
        "category": "AGENT",
        "severity": "HIGH"
    },
    "HEARTBEAT_MISSED": {
        "category": "AGENT",
        "severity": "HIGH"
    },
    "AGENT_RECONNECTED": {
        "category": "AGENT",
        "severity": "MEDIUM"
    },

    # ACCOUNT ALERTS
    "USER_REGISTERED": {
        "category": "ACCOUNT",
        "severity": "LOW"
    },
    "MEMBERSHIP_REQUEST": {
        "category": "ACCOUNT",
        "severity": "MEDIUM"
    },
    "PASSWORD_CHANGED": {
        "category": "ACCOUNT",
        "severity": "MEDIUM"
    },

    # SYSTEM ALERTS
    "API_FAILURE": {
        "category": "SYSTEM",
        "severity": "HIGH"
    },
    "DATABASE_FAILURE": {
        "category": "SYSTEM",
        "severity": "CRITICAL"
    },
    "MONITORING_FAILURE": {
        "category": "SYSTEM",
        "severity": "HIGH"
    }
}


def create_alert(
    event_type,
    title,
    message,
    user_id=None,
    agent_id=None,
    event_id=None
):
    """
    Central alert-generation function.

    Admin:
        All alerts will be available to the admin.

    Affected user:
        user_id identifies the user who should
        receive the relevant notification.
    """

    event_type = event_type.upper().strip()

    config = ALERT_EVENT_CONFIG.get(event_type)

    if not config:
        raise ValueError(
            f"Unsupported alert event type: {event_type}"
        )

    if not title or not message:
        raise ValueError(
            "Alert title and message are required."
        )

    alert = Alert(
        event_type=event_type,
        title=title,
        message=message,
        category=config["category"],
        severity=config["severity"],
        status="NEW",
        user_id=user_id,
        agent_id=agent_id,
        event_id=event_id
    )

    try:
        db.session.add(alert)
        db.session.commit()

        print(
            f"[SECUREXSHARE ALERT] "
            f"{event_type} | {config['severity']} | "
            f"Alert ID: {alert.id}"
        )

        return alert

    except Exception:
        db.session.rollback()
        raise


#----------------- ORGANIZATION MODEL TABLE ----------------

class Organization(db.Model):
    __tablename__ = "organization"

    id = db.Column(db.Integer, primary_key=True)

    # Public, unique organization identifier
    organization_id = db.Column(
        db.String(20),
        unique=True,
        nullable=False,
        index=True
    )

    name = db.Column(db.String(150), nullable=False)

    organization_type = db.Column(
        db.String(50),
        nullable=False
    )

    contact_person = db.Column(
        db.String(100),
        nullable=False
    )

    contact_email = db.Column(
        db.String(120),
        nullable=False
    )

    # Optional parent organization
    parent_org_id = db.Column(
        db.Integer,
        db.ForeignKey("organization.id"),
        nullable=True
    )

    # PENDING, APPROVED or REJECTED
    status = db.Column(
        db.String(20),
        nullable=False,
        default="PENDING"
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    reviewed_at = db.Column(
        db.DateTime,
        nullable=True
    )

    reviewed_by = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

#----------------- ORGANIZATION MEMBERSHIP MODEL TABLE ----------------

class OrganizationMembership(db.Model):
    __tablename__ = "organization_membership"

    id = db.Column(db.Integer, primary_key=True)

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    organization_id = db.Column(
        db.Integer,
        db.ForeignKey("organization.id"),
        nullable=False
    )

    role = db.Column(
        db.String(30),
        nullable=False,
        default="MEMBER"
    )

    status = db.Column(
        db.String(20),
        nullable=False,
        default="PENDING"
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc)
    )

    approved_at = db.Column(
        db.DateTime,
        nullable=True
    )

    __table_args__ = (
        db.UniqueConstraint(
            "user_id",
            "organization_id",
            name="unique_user_organization"
        ),
    )

    user = db.relationship("User", backref="organization_memberships")
    organization = db.relationship(
        "Organization",
        backref="memberships"
    )

#----------------- Generate unique organization ID ----------------
def generate_organization_id():
    alphabet = string.ascii_uppercase + string.digits

    return "SXS-ORG-" + "".join(
        secrets.choice(alphabet) for _ in range(8)
    )

def generate_user_id():
    alphabet = string.ascii_uppercase + string.digits

    return "SXS-USR-" + "".join(
        secrets.choice(alphabet) for _ in range(8)
    )

class FileRecord(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    original_name = db.Column(db.String(255), nullable=False)
    stored_name = db.Column(db.String(255), nullable=False)
    file_hash = db.Column(db.String(64), nullable=False)
    size = db.Column(db.Integer, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("user.id"), nullable=False)
    uploaded_at = db.Column(db.DateTime, default=lambda: datetime.now(timezone.utc))


class Transfer(db.Model):
    id = db.Column(db.Integer, primary_key=True)

    file_id = db.Column(
        db.Integer,
        db.ForeignKey("file_record.id"),
        nullable=False
    )

    sender_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    receiver_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=False
    )

    status = db.Column(
        db.String(20),
        default="PENDING",
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    downloaded_at = db.Column(
        db.DateTime,
        nullable=True
    )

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

class AgentStatus(db.Model):
    __tablename__ = "agent_status"

    id = db.Column(db.Integer, primary_key=True)

    agent_id = db.Column(
        db.String(100),
        unique=True,
        nullable=False
    )

    user_id = db.Column(
        db.Integer,
        db.ForeignKey("user.id"),
        nullable=True
    )

    last_seen = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    created_at = db.Column(
        db.DateTime,
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

# ---------------- SUPER ADMIN ACCESS CONTROL ----------------

def super_admin_required(func):

    @wraps(func)
    def decorated_function(*args, **kwargs):

        if not SUPER_ADMIN_EMAIL:
            return jsonify({
                "error": "Super Admin is not configured"
            }), 503

        if not current_user.is_authenticated:
            return jsonify({
                "error": "Authentication required"
            }), 401

        if current_user.email.lower() != SUPER_ADMIN_EMAIL:
            return jsonify({
                "error": "Super Admin access required"
            }), 403

        return func(*args, **kwargs)

    return decorated_function


# ---------------- HOME ----------------

@app.route("/")
def home():
    return jsonify({
        "message": "Welcome to SecureXShare Backend",
        "status": "Running"
    })


# ---------------- USER REGISTRATION ----------------

@app.route("/api/register", methods=["POST"])
@limiter.limit("5 per hour")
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

    user_id = generate_user_id()

    while User.query.filter_by(user_id=user_id).first():
        user_id = generate_user_id()

    user = User(
        user_id=user_id,
        username=username,
        email=email,
        password=generate_password_hash(password)
    )

    db.session.add(user)
    db.session.commit()

    return jsonify({
    "message": "Registration successful",
    "user_id": user.user_id,
    "username": user.username}), 201

# ---------------- USER LOGIN ----------------

@app.route("/api/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():

    data = request.get_json(silent=True) or {}

    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    user = User.query.filter_by(email=email).first()

    if not user or not check_password_hash(user.password, password):

        # Record failed login attempt
        failed_user_id = user.id if user else None

        event = Activity(
            user_id=failed_user_id,
            action="FAILED LOGIN",
            details=f"Failed login attempt for email: {email[:120]}"
        )

        db.session.add(event)
        db.session.commit()

        # ------------------------------------------
        # MULTIPLE FAILED LOGIN DETECTION
        # ------------------------------------------

        ten_minutes_ago = datetime.now(timezone.utc) - timedelta(minutes=10)

        failed_attempts = Activity.query.filter(
            Activity.action == "FAILED LOGIN",
            Activity.details == f"Failed login attempt for email: {email[:120]}",
            Activity.timestamp >= ten_minutes_ago
        ).count()

        if failed_attempts >= 5:

            # Prevent duplicate alerts for this email
            existing_alert = Alert.query.filter(
                Alert.event_type == "MULTIPLE_FAILED_LOGINS",
                Alert.message == f"Five or more failed login attempts detected for {email[:120]}",
                Alert.created_at >= ten_minutes_ago
            ).first()

            if not existing_alert:

                create_alert(
                    event_type="MULTIPLE_FAILED_LOGINS",
                    title="Multiple Failed Login Attempts",
                    message=f"Five or more failed login attempts detected for {email[:120]}",
                    user_id=failed_user_id
                )

        return jsonify({
            "error": "Invalid email or password"
        }), 401

    # ------------------------------------------
    # SUCCESSFUL LOGIN
    # ------------------------------------------

    session.clear()

    login_user(user, remember=False, fresh=True)

    session.permanent = True

    log_activity(
        "LOGIN",
        f"{user.username} logged in"
    )

    return jsonify({
        "message": "Login successful",
        "username": user.username
    }), 200

# ---------------- ORGANIZATION REGISTRATION ----------------

@app.route("/api/organizations/register", methods=["POST"])
@limiter.limit("5 per hour")
def register_organization():

    data = request.get_json(silent=True) or {}

    name = data.get("name", "").strip()
    organization_type = data.get("organization_type", "").strip().lower()
    contact_person = data.get("contact_person", "").strip()
    contact_email = data.get("contact_email", "").strip().lower()

    parent_organization_id = data.get(
        "parent_organization_id"
    )

    # Validate required fields
    if not all([name, organization_type, contact_person, contact_email]):
        return jsonify({
            "error": "All required fields must be provided"
        }), 400

    if len(name) > 150 or len(contact_person) > 100:
        return jsonify({
            "error": "Organization name or contact person is too long"
        }), 400

    if len(contact_email) > 120 or "@" not in contact_email:
        return jsonify({
            "error": "Invalid contact email"
        }), 400

    allowed_types = [
        "university",
        "college",
        "company",
        "hospital",
        "government",
        "other"
    ]

    if organization_type not in allowed_types:
        return jsonify({
            "error": "Invalid organization type"
        }), 400

    # Check optional parent organization
    parent_id = None

    if parent_organization_id:
        parent = Organization.query.filter_by(
            organization_id=parent_organization_id.strip(),
            status="APPROVED"
        ).first()

        if not parent:
            return jsonify({
                "error": "Parent organization not found or not approved"
            }), 404

        parent_id = parent.id

    # Generate a unique organization ID
    organization_id = generate_organization_id()

    while Organization.query.filter_by(
        organization_id=organization_id
    ).first():
        organization_id = generate_organization_id()

    organization = Organization(
        organization_id=organization_id,
        name=name,
        organization_type=organization_type,
        contact_person=contact_person,
        contact_email=contact_email,
        parent_org_id=parent_id,
        status="PENDING"
    )

    try:
        db.session.add(organization)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Organization registration failed")

        return jsonify({
            "error": "Organization registration failed"
        }), 500

    return jsonify({
        "message": "Organization registration submitted successfully. Awaiting Super Admin approval.",
        "organization_id": organization.organization_id,
        "organization_name": organization.name,
        "status": organization.status
    }), 201



# ---------------- VIEW PENDING ORGANIZATIONS ----------------

@app.route("/api/admin/organizations/pending", methods=["GET"])
@limiter.limit("5 per minute")
@login_required
@super_admin_required
def pending_organizations():

    organizations = Organization.query.filter_by(
        status="PENDING"
    ).order_by(Organization.created_at.asc()).all()

    return jsonify([
        {
            "id": org.id,
            "organization_id": org.organization_id,
            "name": org.name,
            "organization_type": org.organization_type,
            "contact_person": org.contact_person,
            "contact_email": org.contact_email,
            "parent_org_id": org.parent_org_id,
            "status": org.status,
            "created_at": org.created_at.isoformat()
        }
        for org in organizations
    ]), 200


# ---------------- APPROVE OR REJECT ORGANIZATION ----------------

@app.route(
    "/api/admin/organizations/<int:organization_pk>/review",
    methods=["POST"]
)
@login_required
@super_admin_required
def review_organization(organization_pk):

    data = request.get_json(silent=True) or {}

    action = data.get("action", "")

    if not isinstance(action, str):
        return jsonify({
            "error": "Action must be approve or reject"
        }), 400

    action = action.strip().lower()

    if action not in ["approve", "reject"]:
        return jsonify({
            "error": "Action must be approve or reject"
        }), 400

    organization = Organization.query.filter_by(
        id=organization_pk
    ).first()

    if not organization:
        return jsonify({
            "error": "Organization not found"
        }), 404

    if organization.status != "PENDING":
        return jsonify({
            "error": "Organization has already been reviewed"
        }), 409

    if action == "approve":
        organization.status = "APPROVED"
    else:
        organization.status = "REJECTED"

    organization.reviewed_at = datetime.now(timezone.utc)
    organization.reviewed_by = current_user.id

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Organization review failed")

        return jsonify({
            "error": "Could not update organization status"
        }), 500

    log_activity(
        "ORGANIZATION REVIEW",
        f"{organization.organization_id} was {organization.status}"
    )

    return jsonify({
        "message": f"Organization {organization.status.lower()} successfully",
        "organization_id": organization.organization_id,
        "status": organization.status
    }), 200


# ---------------- ASSIGN ORGANIZATION ADMIN ----------------

@app.route(
    "/api/admin/organizations/<organization_id>/admins",
    methods=["POST"]
)
@login_required
@super_admin_required
def assign_organization_admin(organization_id):

    data = request.get_json(silent=True) or {}
    email = data.get("email", "")

    if not isinstance(email, str) or not email.strip():
        return jsonify({"error": "User email is required"}), 400

    email = email.strip().lower()

    organization = Organization.query.filter_by(
        organization_id=organization_id.upper()
    ).first()

    if not organization:
        return jsonify({"error": "Organization not found"}), 404

    if organization.status != "APPROVED":
        return jsonify({
            "error": "Only approved organizations can have administrators"
        }), 409

    user = User.query.filter_by(email=email).first()

    if not user:
        return jsonify({"error": "User not found"}), 404

    membership = OrganizationMembership.query.filter_by(
        user_id=user.id,
        organization_id=organization.id
    ).first()

    if membership:
        if membership.status == "REJECTED":
            return jsonify({
                "error": "This user's previous membership was rejected"
            }), 409

        membership.role = "ORG_ADMIN"
        membership.status = "ACTIVE"
        membership.approved_at = datetime.now(timezone.utc)

    else:
        membership = OrganizationMembership(
            user_id=user.id,
            organization_id=organization.id,
            role="ORG_ADMIN",
            status="ACTIVE",
            approved_at=datetime.now(timezone.utc)
        )
        db.session.add(membership)

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Organization admin assignment failed")
        return jsonify({
            "error": "Could not assign organization administrator"
        }), 500

    return jsonify({
        "message": "Organization administrator assigned successfully",
        "organization_id": organization.organization_id,
        "username": user.username,
        "role": membership.role,
        "status": membership.status
    }), 200


# ---------------- JOIN ORGANIZATION ----------------

@app.route("/api/organizations/join", methods=["POST"])
@login_required
def join_organization():

    data = request.get_json(silent=True) or {}

    organization_id = data.get("organization_id", "")

    if not isinstance(organization_id, str) or not organization_id.strip():
        return jsonify({
            "error": "Organization ID is required"
        }), 400

    organization = Organization.query.filter_by(
        organization_id=organization_id.strip().upper()
    ).first()

    if not organization:
        return jsonify({
            "error": "Organization not found"
        }), 404

    if organization.status != "APPROVED":
        return jsonify({
            "error": "Organization is not approved"
        }), 409

    existing_membership = OrganizationMembership.query.filter_by(
        user_id=current_user.id,
        organization_id=organization.id
    ).first()

    if existing_membership:
        return jsonify({
            "error": "Membership request already exists",
            "status": existing_membership.status
        }), 409

    membership = OrganizationMembership(
        user_id=current_user.id,
        organization_id=organization.id,
        role="MEMBER",
        status="PENDING"
    )

    try:
        db.session.add(membership)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Membership request failed")

        return jsonify({
            "error": "Could not submit membership request"
        }), 500

    return jsonify({
        "message": "Membership request submitted successfully",
        "organization_id": organization.organization_id,
        "username": current_user.username,
        "role": membership.role,
        "status": membership.status
    }), 201


# ---------------- ORGANIZATION ADMIN CHECK ----------------

def is_organization_admin(user_id, organization_pk):

    membership = OrganizationMembership.query.filter_by(
        user_id=user_id,
        organization_id=organization_pk,
        role="ORG_ADMIN",
        status="ACTIVE"
    ).first()

    return membership is not None


# ---------------- VIEW PENDING MEMBERSHIP REQUESTS ----------------

@app.route(
    "/api/organizations/<organization_id>/membership-requests",
    methods=["GET"]
)
@login_required
def pending_membership_requests(organization_id):

    organization = Organization.query.filter_by(
        organization_id=organization_id.upper()
    ).first()

    if not organization:
        return jsonify({"error": "Organization not found"}), 404

    if not is_organization_admin(current_user.id, organization.id):
        return jsonify({
            "error": "Organization administrator access required"
        }), 403

    requests = OrganizationMembership.query.filter_by(
        organization_id=organization.id,
        status="PENDING"
    ).order_by(
        OrganizationMembership.created_at.asc()
    ).all()

    return jsonify([
        {
            "membership_id": membership.id,
            "user_id": membership.user.user_id,
            "username": membership.user.username,
            "email": membership.user.email,
            "role": membership.role,
            "status": membership.status,
            "created_at": membership.created_at.isoformat()
        }
        for membership in requests
    ]), 200


# ---------------- APPROVE OR REJECT MEMBERSHIP ----------------

@app.route(
    "/api/organizations/<organization_id>/membership-requests/<int:membership_id>/review",
    methods=["POST"]
)
@login_required
def review_membership_request(organization_id, membership_id):

    data = request.get_json(silent=True) or {}
    action = data.get("action", "")

    if not isinstance(action, str):
        return jsonify({"error": "Invalid action"}), 400

    action = action.strip().lower()

    if action not in ["approve", "reject"]:
        return jsonify({
            "error": "Action must be approve or reject"
        }), 400

    organization = Organization.query.filter_by(
        organization_id=organization_id.upper()
    ).first()

    if not organization:
        return jsonify({"error": "Organization not found"}), 404

    if not is_organization_admin(current_user.id, organization.id):
        return jsonify({
            "error": "Organization administrator access required"
        }), 403

    membership = OrganizationMembership.query.filter_by(
        id=membership_id,
        organization_id=organization.id
    ).first()

    if not membership:
        return jsonify({
            "error": "Membership request not found"
        }), 404

    if membership.user_id == current_user.id:
        return jsonify({
            "error": "You cannot review your own membership request"
        }), 403

    if membership.status != "PENDING":
        return jsonify({
            "error": "Membership request has already been reviewed",
            "status": membership.status
        }), 409

    if action == "approve":
        membership.status = "ACTIVE"
        membership.approved_at = datetime.now(timezone.utc)
    else:
        membership.status = "REJECTED"

    db.session.add(Activity(
        user_id=current_user.id,
        action="MEMBERSHIP REVIEW",
        details=(
            f"{membership.user.username} membership in "
            f"{organization.name} was {membership.status}"
        )
    ))

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Membership review failed")
        return jsonify({
            "error": "Could not update membership request"
        }), 500

    return jsonify({
        "message": f"Membership {membership.status.lower()} successfully",
        "organization_id": organization.organization_id,
        "username": membership.user.username,
        "role": membership.role,
        "status": membership.status
    }), 200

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

    # Validate file extension
    file_extension = os.path.splitext(original_name)[1].lower()

    if file_extension not in ALLOWED_EXTENSIONS:
        return jsonify({
            "error": "File type not allowed"
        }), 400

    stored_name = (
        f"{current_user.id}_{os.urandom(16).hex()}_{original_name}"
    )

    file_path = os.path.join(UPLOAD_FOLDER, stored_name)

    file_hash = hashlib.sha256()
    total_size = 0

    try:
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)

        with open(file_path, "xb") as output:

            while True:
                chunk = file.stream.read(1024 * 1024)

                if not chunk:
                    break

                total_size += len(chunk)

                if total_size > 100 * 1024 * 1024:
                    raise ValueError("File exceeds the 100 MB limit")

                file_hash.update(chunk)
                output.write(chunk)

        if total_size == 0:
            raise ValueError("Empty files are not allowed")

        record = FileRecord(
            original_name=original_name,
            stored_name=stored_name,
            file_hash=file_hash.hexdigest(),
            size=total_size,
            user_id=current_user.id
        )

        db.session.add(record)
        db.session.commit()

    except ValueError as error:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        return jsonify({"error": str(error)}), 400

    except Exception:
        db.session.rollback()

        if os.path.exists(file_path):
            os.remove(file_path)

        app.logger.exception("File upload failed")

        return jsonify({
            "error": "File upload failed"
        }), 500

    log_activity(
        "FILE UPLOAD",
        f"Uploaded {original_name}; SHA256: {record.file_hash}"
    )

    return jsonify({
        "message": "File uploaded successfully",
        "file_id": record.id,
        "filename": original_name,
        "sha256": record.file_hash,
        "size": total_size
    }), 201


# ---------------- SEND FILE TO USER ----------------

@app.route("/api/transfers/send", methods=["POST"])
@login_required
def send_file():

    data = request.get_json(silent=True) or {}

    file_id = data.get("file_id")
    recipient_user_id = data.get("recipient_user_id", "")

    # Validate file ID
    if not isinstance(file_id, int) or isinstance(file_id, bool) or file_id <= 0:
        return jsonify({
            "error": "A valid file ID is required"
        }), 400

    # Validate recipient User ID
    if not isinstance(recipient_user_id, str) or not recipient_user_id.strip():
        return jsonify({
            "error": "Recipient User ID is required"
        }), 400

    recipient_user_id = recipient_user_id.strip().upper()

    # Find the uploaded file
    file_record = FileRecord.query.filter_by(
        id=file_id,
        user_id=current_user.id
    ).first()

    if not file_record:
        return jsonify({
            "error": "File not found or you are not authorized to send it"
        }), 404

    # Find recipient using public User ID
    recipient = User.query.filter_by(
        user_id=recipient_user_id
    ).first()

    if not recipient:
        return jsonify({
            "error": "Recipient user not found"
        }), 404

    # Prevent sending files to yourself
    if recipient.id == current_user.id:
        return jsonify({
            "error": "You cannot send a file to yourself"
        }), 400

    # Create transfer record
    transfer = Transfer(
        file_id=file_record.id,
        sender_id=current_user.id,
        receiver_id=recipient.id,
        status="PENDING"
    )

    try:
        db.session.add(transfer)
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("File transfer creation failed")

        return jsonify({
            "error": "Could not create file transfer"
        }), 500

    log_activity(
        "FILE TRANSFER",
        f"Sent {file_record.original_name} to {recipient.username}"
    )

    return jsonify({
        "message": "File transferred successfully",
        "transfer_id": transfer.id,
        "filename": file_record.original_name,
        "sender": current_user.username,
        "recipient": recipient.username,
        "recipient_user_id": recipient.user_id,
        "status": transfer.status
    }), 201


# ---------------- VIEW INCOMING TRANSFERS ----------------

@app.route("/api/transfers/received", methods=["GET"])
@login_required
def received_transfers():

    transfers = (
        db.session.query(Transfer, FileRecord, User)
        .join(
            FileRecord,
            Transfer.file_id == FileRecord.id
        )
        .join(
            User,
            Transfer.sender_id == User.id
        )
        .filter(
            Transfer.receiver_id == current_user.id
        )
        .order_by(
            Transfer.created_at.desc()
        )
        .all()
    )

    received_files = []

    for transfer, file_record, sender in transfers:

        received_files.append({
            "transfer_id": transfer.id,
            "filename": file_record.original_name,
            "file_size": file_record.size,
            "sender": sender.username,
            "sender_user_id": sender.user_id,
            "status": transfer.status,
            "sent_at": transfer.created_at.isoformat(),
            "downloaded_at": (
                transfer.downloaded_at.isoformat()
                if transfer.downloaded_at
                else None
            )
        })

    return jsonify({
        "total": len(received_files),
        "transfers": received_files
    }), 200


# ---------------- VIEW SENT TRANSFERS ----------------

@app.route("/api/transfers/sent", methods=["GET"])
@login_required
def sent_transfers():

    transfers = (
        db.session.query(Transfer, FileRecord, User)
        .join(
            FileRecord,
            Transfer.file_id == FileRecord.id
        )
        .join(
            User,
            Transfer.receiver_id == User.id
        )
        .filter(
            Transfer.sender_id == current_user.id
        )
        .order_by(
            Transfer.created_at.desc()
        )
        .all()
    )

    sent_files = []

    for transfer, file_record, recipient in transfers:

        sent_files.append({
            "transfer_id": transfer.id,
            "filename": file_record.original_name,
            "file_size": file_record.size,
            "recipient": recipient.username,
            "recipient_user_id": recipient.user_id,
            "status": transfer.status,
            "sent_at": transfer.created_at.isoformat(),
            "downloaded_at": (
                transfer.downloaded_at.isoformat()
                if transfer.downloaded_at
                else None
            )
        })

    return jsonify({
        "total": len(sent_files),
        "transfers": sent_files
    }), 200

# ---------------- FILE TRANSFER HISTORY ----------------

@app.route("/api/transfers/history", methods=["GET"])
@login_required
def transfer_history():

    transfers = (
        db.session.query(Transfer, FileRecord)
        .join(
            FileRecord,
            Transfer.file_id == FileRecord.id
        )
        .filter(
            db.or_(
                Transfer.sender_id == current_user.id,
                Transfer.receiver_id == current_user.id
            )
        )
        .order_by(
            Transfer.created_at.desc()
        )
        .all()
    )

    history = []

    for transfer, file_record in transfers:

        # Determine transfer direction
        if transfer.sender_id == current_user.id:

            direction = "SENT"
            other_user_id = transfer.receiver_id

        else:

            direction = "RECEIVED"
            other_user_id = transfer.sender_id

        # Find the other participant
        other_user = db.session.get(
            User,
            other_user_id
        )

        history.append({
            "transfer_id": transfer.id,
            "filename": file_record.original_name,
            "file_size": file_record.size,
            "direction": direction,
            "other_user": (
                other_user.username if other_user else None
            ),
            "other_user_id": (
                other_user.user_id if other_user else None
            ),
            "status": transfer.status,
            "sent_at": transfer.created_at.isoformat(),
            "downloaded_at": (
                transfer.downloaded_at.isoformat()
                if transfer.downloaded_at
                else None
            )
        })

    return jsonify({
        "total": len(history),
        "history": history
    }), 200


# ---------------- CANCEL FILE TRANSFER ----------------

@app.route("/api/transfers/<int:transfer_id>/cancel", methods=["POST"])
@login_required
def cancel_transfer(transfer_id):

    # Find transfer belonging to the logged-in sender
    transfer = Transfer.query.filter_by(
        id=transfer_id,
        sender_id=current_user.id
    ).first()

    if not transfer:
        return jsonify({
            "error": "Transfer not found or access denied"
        }), 404

    # Only pending transfers can be cancelled
    if transfer.status != "PENDING":
        return jsonify({
            "error": "Only pending transfers can be cancelled",
            "current_status": transfer.status
        }), 400

    # Cancel the transfer
    transfer.status = "CANCELLED"

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Transfer cancellation failed")

        return jsonify({
            "error": "Could not cancel transfer"
        }), 500

    log_activity(
        "FILE TRANSFER CANCELLED",
        f"Cancelled transfer ID {transfer.id}"
    )

    return jsonify({
        "message": "File transfer cancelled successfully",
        "transfer_id": transfer.id,
        "status": transfer.status
    }), 200


# ---------------- DOWNLOAD RECEIVED FILE ----------------

@app.route("/api/transfers/<int:transfer_id>/download", methods=["GET"])
@login_required
def download_received_file(transfer_id):

    # Find the transfer belonging to the logged-in receiver
    transfer = Transfer.query.filter_by(
        id=transfer_id,
        receiver_id=current_user.id
    ).first()

    if not transfer:

        log_activity(
            "UNAUTHORIZED ACCESS",
            f"User {current_user.username} attempted to access transfer ID {transfer_id}"
        )

        return jsonify({
            "error": "Transfer not found or access denied"
        }), 404

    # Prevent downloading cancelled transfers
    if transfer.status == "CANCELLED":

        log_activity(
            "UNAUTHORIZED ACCESS",
            f"User {current_user.username} attempted to download cancelled transfer ID {transfer_id}"
        )

        return jsonify({
            "error": "This transfer has been cancelled"
        }), 403

    # Find the associated file record
    file_record = db.session.get(
        FileRecord,
        transfer.file_id
    )

    if not file_record:
        return jsonify({
            "error": "File record not found"
        }), 404

    # Build the stored file path
    file_path = os.path.join(
        UPLOAD_FOLDER,
        file_record.stored_name
    )

    # Check whether the physical file exists
    if not os.path.isfile(file_path):
        return jsonify({
            "error": "Stored file not found"
        }), 404

    # Verify SHA-256 integrity
    sha256_hash = hashlib.sha256()

    try:
        with open(file_path, "rb") as stored_file:
            for chunk in iter(
                lambda: stored_file.read(1024 * 1024),
                b""
            ):
                sha256_hash.update(chunk)

    except OSError:
        app.logger.exception("Could not read stored file")

        return jsonify({
            "error": "Could not access stored file"
        }), 500

    if sha256_hash.hexdigest() != file_record.file_hash:

        log_activity(
            "FILE INTEGRITY FAILURE",
            f"Integrity verification failed for transfer ID {transfer_id}, file {file_record.original_name}"
        )

        return jsonify({
            "error": "File integrity verification failed"
        }), 409

    # Update transfer status
    transfer.status = "DOWNLOADED"
    transfer.downloaded_at = datetime.now(timezone.utc)

    try:
        db.session.commit()

    except Exception:
        db.session.rollback()
        app.logger.exception("Could not update transfer status")

        return jsonify({
            "error": "Could not update transfer status"
        }), 500

    log_activity(
        "FILE DOWNLOAD",
        f"Downloaded {file_record.original_name}"
    )

    # Send file as attachment
    return flask_send_file(
        file_path,
        as_attachment=True,
        download_name=file_record.original_name
    )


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


# ---------------- ADMIN MONITORING EVENTS ----------------

@app.route("/api/admin/monitoring/events", methods=["GET"])
@login_required
@super_admin_required
def admin_monitoring_events():

    events = (
        db.session.query(Activity, User)
        .outerjoin(
            User,
            Activity.user_id == User.id
        )
        .order_by(
            Activity.timestamp.desc()
        )
        .limit(100)
        .all()
    )

    event_list = []

    for event, user in events:

        event_list.append({
            "event_id": event.id,
            "user_id": user.user_id if user else None,
            "username": user.username if user else "SYSTEM",
            "action": event.action,
            "details": event.details,
            "timestamp": (
                event.timestamp.isoformat()
                if event.timestamp else None
            )
        })

    return jsonify({
        "total": len(event_list),
        "events": event_list
    }), 200


# ---------------- ADMIN AGENT EVENT VIEWER API ----------------

@app.route("/api/admin/agent/events", methods=["GET"])
@login_required
@super_admin_required
def admin_agent_events():

    # Read filter parameters
    agent_id = request.args.get("agent_id", "").strip()
    event_type = request.args.get("event_type", "").strip().upper()
    filename = request.args.get("filename", "").strip()

    # Read pagination parameters
    try:
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
    except (ValueError, TypeError):
        return jsonify({
            "error": "Page and per_page must be valid integers"
        }), 400

    # Validate pagination
    if page < 1:
        return jsonify({"error": "Page must be at least 1"}), 400

    if per_page < 1 or per_page > 100:
        return jsonify({
            "error": "per_page must be between 1 and 100"
        }), 400

    # Validate event type
    allowed_events = {"CREATED", "MODIFIED", "DELETED"}

    if event_type and event_type not in allowed_events:
        return jsonify({
            "error": "Invalid event type. Allowed values: CREATED, MODIFIED, DELETED"
        }), 400

    # Build base query
    query = (
        db.session.query(AgentEvent, User)
        .outerjoin(User, AgentEvent.user_id == User.id)
    )

    # Apply filters
    if agent_id:
        query = query.filter(AgentEvent.agent_id == agent_id)

    if event_type:
        query = query.filter(AgentEvent.event_type == event_type)

    if filename:
        query = query.filter(
            AgentEvent.filename.ilike(f"%{filename}%")
        )

    # Count all matching events before pagination
    total_events = query.count()

    # Calculate total pages
    total_pages = (
        (total_events + per_page - 1) // per_page
    )

    # Fetch current page
    events = (
        query
        .order_by(
            AgentEvent.timestamp.desc(),
            AgentEvent.id.desc()
        )
        .offset((page - 1) * per_page)
        .limit(per_page)
        .all()
    )

    event_list = []

    for event, user in events:
        event_list.append({
            "event_id": event.id,
            "agent_id": event.agent_id,
            "event_type": event.event_type,
            "filename": event.filename,
            "file_hash": event.file_hash,
            "user_id": user.user_id if user else None,
            "username": user.username if user else "SYSTEM",
            "timestamp": (
                event.timestamp.isoformat()
                if event.timestamp else None
            )
        })

    return jsonify({
        "total": total_events,
        "total_pages": total_pages,
        "current_page": page,
        "per_page": per_page,
        "has_next": page < total_pages,
        "has_previous": page > 1,
        "filters": {
            "agent_id": agent_id or None,
            "event_type": event_type or None,
            "filename": filename or None
        },
        "events": event_list
    }), 200


# ---------------- ADMIN AGENT STATISTICS API ----------------

@app.route("/api/admin/agent/statistics", methods=["GET"])
@login_required
@super_admin_required
def admin_agent_statistics():

    # Event statistics
    total_events = AgentEvent.query.count()

    created_events = AgentEvent.query.filter_by(
        event_type="CREATED"
    ).count()

    modified_events = AgentEvent.query.filter_by(
        event_type="MODIFIED"
    ).count()

    deleted_events = AgentEvent.query.filter_by(
        event_type="DELETED"
    ).count()

    # Agent availability statistics
    agents = AgentStatus.query.all()

    current_time = datetime.now(timezone.utc)

    total_agents = len(agents)
    active_agents = 0
    offline_agents = 0

    for agent in agents:

        last_seen = agent.last_seen

        # Handle SQLite naive datetime values
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(
                tzinfo=timezone.utc
            )

        elapsed_seconds = (
            current_time - last_seen
        ).total_seconds()

        if elapsed_seconds <= AGENT_ONLINE_THRESHOLD_SECONDS:
            active_agents += 1
        else:
            offline_agents += 1

    # Latest file event
    latest_event = (
        AgentEvent.query
        .order_by(
            AgentEvent.timestamp.desc(),
            AgentEvent.id.desc()
        )
        .first()
    )

    latest_event_data = None

    if latest_event:
        latest_event_data = {
            "event_id": latest_event.id,
            "agent_id": latest_event.agent_id,
            "event_type": latest_event.event_type,
            "filename": latest_event.filename,
            "timestamp": (
                latest_event.timestamp.isoformat()
                if latest_event.timestamp else None
            )
        }

    return jsonify({

        # Agent statistics
        "total_agents": total_agents,
        "active_agents": active_agents,
        "offline_agents": offline_agents,

        "online_threshold_seconds": (
            AGENT_ONLINE_THRESHOLD_SECONDS
        ),

        # Event statistics
        "total_events": total_events,
        "created_events": created_events,
        "modified_events": modified_events,
        "deleted_events": deleted_events,

        # Latest event
        "latest_event": latest_event_data

    }), 200


@app.route("/api/admin/agent/status", methods=["GET"])
@login_required
@super_admin_required
def admin_agent_status():

    current_time = datetime.now(timezone.utc)

    agents = AgentStatus.query.order_by(
        AgentStatus.last_seen.desc(),
        AgentStatus.id.desc()
    ).all()

    agent_list = []

    online_count = 0
    offline_count = 0

    for agent in agents:

        last_seen = agent.last_seen

        # SQLite may return a naive datetime.
        # Treat stored timestamps as UTC.
        if last_seen.tzinfo is None:
            last_seen = last_seen.replace(tzinfo=timezone.utc)

        elapsed_seconds = (
            current_time - last_seen
        ).total_seconds()

        is_online = (
            elapsed_seconds <= AGENT_ONLINE_THRESHOLD_SECONDS
        )

        status = "ONLINE" if is_online else "OFFLINE"

        if is_online:
            online_count += 1
        else:
            offline_count += 1

        user = db.session.get(User, agent.user_id) if agent.user_id else None

        agent_list.append({
            "agent_id": agent.agent_id,
            "user_id": user.user_id if user else None,
            "username": user.username if user else "SYSTEM",
            "status": status,
            "last_seen": last_seen.isoformat(),
            "seconds_since_last_seen": round(elapsed_seconds, 2)
        })

    return jsonify({
        "total_agents": len(agents),
        "online_agents": online_count,
        "offline_agents": offline_count,
        "online_threshold_seconds": AGENT_ONLINE_THRESHOLD_SECONDS,
        "agents": agent_list
    }), 200


# ---------------- MONITORING AGENT API ----------------

@csrf.exempt
@app.route("/api/agent/events", methods=["POST"])
def receive_agent_event():

    if not AGENT_API_TOKEN:
        return jsonify({
            "error": "Agent authentication is not configured"
        }), 503

    auth_header = request.headers.get("Authorization", "")
    expected_header = f"Bearer {AGENT_API_TOKEN}"

    if not hmac.compare_digest(auth_header, expected_header):
        failed_event = Activity(
            user_id=None,
            action="AGENT AUTHENTICATION FAILURE",
            details=(
                f"Rejected monitoring agent request "
                f"from IP: {request.remote_addr or 'Unknown'}"
            )
        )

        db.session.add(failed_event)
        db.session.commit()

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


@csrf.exempt
@app.route("/api/agent/heartbeat", methods=["POST"])
def agent_heartbeat():

    # Check whether the agent API token is configured
    if not AGENT_API_TOKEN:
        return jsonify({
            "error": "Agent API token is not configured"
        }), 503

    # Authenticate agent
    auth_header = request.headers.get("Authorization", "")

    expected_header = f"Bearer {AGENT_API_TOKEN}"

    if not hmac.compare_digest(auth_header, expected_header):
        return jsonify({
            "error": "Unauthorized"
        }), 401

    # Read request data
    data = request.get_json(silent=True) or {}

    agent_id = data.get("agent_id")

    # Validate agent ID
    if not isinstance(agent_id, str) or not agent_id.strip():
        return jsonify({
            "error": "agent_id is required"
        }), 400

    agent_id = agent_id.strip()

    if len(agent_id) > 100:
        return jsonify({
            "error": "agent_id must not exceed 100 characters"
        }), 400

    # Resolve configured user association
    agent_user_id = None

    if AGENT_USER_ID:
        try:
            agent_user_id = int(AGENT_USER_ID)
        except ValueError:
            return jsonify({
                "error": "Invalid AGENT_USER_ID configuration"
            }), 500

        agent_user = db.session.get(User, agent_user_id)

        if not agent_user:
            return jsonify({
                "error": "Configured agent user does not exist"
            }), 500

    # Find existing agent status
    agent_status = AgentStatus.query.filter_by(
        agent_id=agent_id
    ).first()

    current_time = datetime.now(timezone.utc)

    if agent_status:
        # Update existing heartbeat
        agent_status.last_seen = current_time

        if agent_user_id is not None:
            agent_status.user_id = agent_user_id

    else:
        # Register new agent
        agent_status = AgentStatus(
            agent_id=agent_id,
            user_id=agent_user_id,
            last_seen=current_time
        )

        db.session.add(agent_status)

    db.session.commit()

    return jsonify({
        "message": "Heartbeat received successfully",
        "agent_id": agent_id,
        "status": "ONLINE",
        "last_seen": current_time.isoformat()
    }), 200

# ---------------- INITIALIZE DATABASE ----------------

with app.app_context():
    db.create_all()

    users_without_ids = User.query.filter(
        User.user_id.is_(None)
    ).all()

    for user in users_without_ids:
        new_id = generate_user_id()

        while User.query.filter_by(user_id=new_id).first():
            new_id = generate_user_id()

        user.user_id = new_id

    db.session.commit()

    db.session.execute(db.text("""
        CREATE UNIQUE INDEX IF NOT EXISTS
        idx_user_public_id
        ON user(user_id)
    """))

    db.session.commit()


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
    app.run(debug=DEBUG_MODE)
