# SecureXShare

### Secure File Sharing and Security Monitoring Platform

SecureXShare is a web-based secure file-sharing and monitoring platform designed to provide controlled file transfers, user access management, activity tracking, and administrative security monitoring.

The project aims to provide organizations with a centralized environment to manage file sharing while improving visibility into user activities and security-related events.

---

## 1. Project Objectives

- Enable secure and controlled file sharing between registered users.
- Implement Role-Based Access Control (RBAC).
- Provide organization and membership management.
- Maintain activity logs for auditing and monitoring.
- Monitor file-transfer activities and agent status through backend APIs.
- Provide an alert-management framework for security-related events.
- Offer centralized dashboards for users and administrators.

## 2. Key Features

### User Authentication
- User registration and login.
- Password hashing.
- Session-based authentication.
- CSRF protection.
- User-specific access to protected resources.

### Role-Based Access Control (RBAC)
SecureXShare supports different access levels:

- **User:** Access file transfers and personal activity.
- **Admin:** Manage permitted organizational activities and monitor users.
- **Super Admin:** Access centralized administrative and monitoring functionality.

### Secure File Transfer
- Upload files.
- Send files to registered users.
- View incoming and outgoing transfers.
- Track transfer history.
- Download received files.
- Cancel eligible transfers.

### Organization and Membership Management
- Organization-based user management.
- Membership request workflow.
- Administrative membership approval and management.
- Unique organization and user identification.

### File Activity Monitoring
- Track file-transfer activities.
- View transfer history.
- Monitor incoming and outgoing transfers.
- Filter and search activity records.
- Export activity information to CSV.

### Security Monitoring and Alerts
- Centralized activity logging.
- Security-event monitoring framework.
- Agent event reporting API.
- Agent heartbeat API.
- Agent status monitoring endpoints.
- Alert-management framework for security-related events.

*Note: Actual detection coverage depends on which event types and monitoring sources have been connected and tested.*

### Dashboards
The platform includes dashboard sections for:

- Overview
- File Transfers
- File Activity
- Security Alerts
- System Status
- Network Monitor

## 3. Technology Stack

| Component | Technology |
|---|---|
| Backend | Python, Flask |
| Database | SQLite |
| ORM | Flask-SQLAlchemy |
| Authentication | Flask-Login |
| Security | Password Hashing, CSRF Protection |
| API | REST APIs |
| Frontend | HTML5, CSS3, JavaScript |
| Cross-Origin Requests | Flask-CORS |
| Version Control | Git and GitHub |

## 4. Project Structure

```text
SecureXShare/
│
├── Backend/
│   ├── app.py
│   ├── migrate_user_id.py
│   └── -- SQLite.sql
│
├── Frontend/
│   ├── index.html
│   ├── sign_in.html
│   ├── Dashboard.html
│   ├── Dashboard.css
│   ├── Dashboard.js
│   ├── file_activity.html
│   ├── file_activity.css
│   ├── file_activity.js
│   ├── file_transfers.html
│   ├── file_transfers.css
│   └── file_transfers.js
│
├── .gitignore
└── README.md
```

## 5. Installation and Setup

### Prerequisites
- Python 3.10 or later
- Git
- Visual Studio Code (recommended)
- A modern web browser

### Step 1: Clone the Repository

```bash
git clone https://github.com/YOUR-USERNAME/SecureXShare.git
cd SecureXShare
```

Replace `YOUR-USERNAME` with your GitHub username and adjust the repository name if necessary.

### Step 2: Create a Virtual Environment

```bash
python -m venv venv
```

Activate it on Windows:

```bash
venv\Scripts\activate
```

### Step 3: Install Dependencies

Install the required packages:

```bash
pip install Flask Flask-SQLAlchemy Flask-Login Flask-CORS Flask-WTF Flask-Limiter
```

If a `requirements.txt` file is added to the repository, use:

```bash
pip install -r requirements.txt
```

### Step 4: Configure Environment Variables

Configure the required Flask secret key and other environment-specific settings.

Do not commit real credentials, secret keys, or private configuration files to GitHub.

### Step 5: Start the Backend

```bash
cd Backend
python app.py
```

The Flask backend is expected to run at:

```text
http://127.0.0.1:5000
```

### Step 6: Start the Frontend

Open the `Frontend` folder using Visual Studio Code and launch `index.html` using Live Server.

The frontend and backend should use compatible local origins and the configured CORS settings.

## 6. Important API Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/register` | Register a user |
| POST | `/api/login` | Authenticate a user |
| POST | `/api/logout` | Log out |
| GET | `/api/health` | Backend health check |
| POST | `/api/files/upload` | Upload a file |
| POST | `/api/transfers/send` | Send a file |
| GET | `/api/transfers/received` | View received transfers |
| GET | `/api/transfers/sent` | View sent transfers |
| GET | `/api/transfers/history` | View transfer history |
| POST | `/api/agent/events` | Report agent events |
| POST | `/api/agent/heartbeat` | Report agent heartbeat |
| GET | `/api/admin/agent/events` | View agent events |
| GET | `/api/admin/agent/statistics` | View agent statistics |
| GET | `/api/admin/agent/status` | View agent status |

Protected endpoints require the appropriate authenticated session and role permissions.

## 7. Security Considerations

SecureXShare incorporates several application-level security practices:

- Password hashing instead of storing plaintext passwords.
- Session-based authentication.
- CSRF protection for protected requests.
- Role-based authorization.
- Server-side API validation.
- Activity logging for auditing.
- Controlled file-transfer operations.

The platform is an ongoing academic project. A complete production security assessment, including file encryption, malware scanning, penetration testing, and deployment hardening, should be performed before production use.

## 8. Current Project Status

**Development status: Partially implemented / under development.**

Core application functionality includes authentication, file-transfer workflows, membership management, activity logging, and administrative monitoring APIs.

Further development and testing are required to complete and validate all monitoring, alert-detection, and security features.

## 9. Future Enhancements

- End-to-end file encryption.
- Multi-factor authentication (MFA).
- Malware scanning for uploaded files.
- Advanced anomaly detection.
- Expanded security alert detection and automated triage.
- Integration with SIEM platforms.
- Enhanced network monitoring.
- Comprehensive audit reporting.
- Production deployment and penetration testing.

## 10. Academic Project

**Project Name:** SecureXShare – Secure File Sharing and Security Monitoring Platform

**Project Type:** Final Year Academic Project

**Domain:** Cybersecurity, Secure File Transfer, Blue Team Security Monitoring

---

*SecureXShare — Making organizational file sharing more controlled, visible, and secure.*