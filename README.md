# 🛡️ SecureXShare

### Secure File Transfer Monitoring System

SecureXShare is a cybersecurity-focused application designed to monitor file transfers, detect unauthorized file movements, and verify file integrity.

The project aims to improve data confidentiality, visibility, and security by maintaining file activity logs and identifying suspicious file operations.

## 🚀 Project Objectives

- Monitor file transfer activities.
- Detect unauthorized file movements.
- Verify file integrity using cryptographic hashing.
- Generate alerts for security policy violations.
- Maintain audit logs and security reports.
- Improve visibility into file movement across systems.

## ✨ Key Features

### 1. Secure File Transfer

Provides a platform for uploading and downloading files.

### 2. File Activity Monitoring

Records file-related activities to improve visibility and accountability.

### 3. File Integrity Verification

Uses SHA-256 hashing to verify whether file contents have been modified.

### 4. Unauthorized File Movement Detection

Aims to identify suspicious or unauthorized file movement.

### 5. Security Alerts

Provides alerts for detected policy violations.

### 6. Audit Logs

Maintains activity records for security analysis and auditing.

## 🛠️ Technology Stack

| Component               | Technology            |
| ----------------------- | --------------------- |
| Frontend                | HTML, CSS, JavaScript |
| Backend                 | Python, Flask         |
| Database                | SQLite                |
| Authentication          | Flask-Login, Werkzeug |
| File Integrity          | SHA-256               |
| Development Environment | Visual Studio Code    |

## 📂 Project Structure

```text
SecureXShare/
│
├── frontend/
│   ├── index.html
│   ├── signup.html
│   ├── signup.js
│   ├── index.css
│   └── dashboard.html
│
├── backend/
│   ├── app.py
│   └── uploads/
│
├── .gitignore
└── README.md
```

_Adjust this structure to match your actual project files._

## ⚙️ Installation and Setup

### Prerequisites

- Python 3.x
- Git
- Visual Studio Code

### Step 1: Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/SecureXShare.git
```

### Step 2: Navigate to the project

```bash
cd SecureXShare
```

### Step 3: Create a virtual environment

```bash
python -m venv venv
```

### Step 4: Activate the environment

Windows:

```bash
venv\Scripts\activate
```

### Step 5: Install dependencies

```bash
pip install flask flask-cors flask-sqlalchemy flask-login werkzeug
```

### Step 6: Start the backend

Navigate to the backend folder if `app.py` is located there:

```bash
cd backend
python app.py
```

### Step 7: Open the frontend

Open `frontend/index.html` using VS Code Live Server.

Make sure the backend is running before testing registration, login, and file operations.

## 🔐 Security Considerations

- Password hashing for account security.
- SHA-256 file integrity verification.
- File activity logging.
- Protection against unauthorized file access.
- Secure handling of uploaded files.

## 🎯 Project Motivation

Unauthorized file transfers, malicious file modifications, and data leakage are important cybersecurity concerns.

SecureXShare aims to address these challenges by combining file transfer functionality, activity monitoring, and integrity verification in one application.

## 🚧 Future Enhancements

- Windows filesystem monitoring agent.
- Real-time file movement detection.
- Advanced security alerting.
- USB file transfer monitoring.
- Network share monitoring.
- Cloud file movement monitoring.
- Advanced security dashboards and reports.

## 👨‍💻 Project Status

Currently under development.

## 📜 License

This project is developed for educational and cybersecurity learning purposes.
