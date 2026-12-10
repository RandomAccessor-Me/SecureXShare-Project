
import sqlite3
from pathlib import Path

# Use the same database directory as app.py
BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "securexshare.db"

conn = sqlite3.connect(DB_PATH, timeout=30)

try:
    # Ensure no other process is writing to the database.
    conn.execute("PRAGMA foreign_keys = OFF")

    # Start an explicit transaction.
    conn.execute("BEGIN IMMEDIATE")

    # Confirm all existing users have public IDs.
    missing = conn.execute(
        "SELECT COUNT(*) FROM user WHERE user_id IS NULL"
    ).fetchone()[0]

    if missing:
        raise RuntimeError(
            f"Migration stopped: {missing} users have no public ID."
        )

    # Create replacement table.
    conn.execute("""
        CREATE TABLE user_new (
            id INTEGER NOT NULL PRIMARY KEY,
            user_id VARCHAR(20) NOT NULL,
            username VARCHAR(80) NOT NULL UNIQUE,
            email VARCHAR(120) NOT NULL UNIQUE,
            password VARCHAR(255) NOT NULL
        )
    """)

    # Copy existing users without changing their IDs.
    conn.execute("""
        INSERT INTO user_new (
            id, user_id, username, email, password
        )
        SELECT id, user_id, username, email, password
        FROM user
    """)

    # Replace the old table.
    conn.execute("DROP TABLE user")
    conn.execute("ALTER TABLE user_new RENAME TO user")

    # Restore the public ID unique index.
    conn.execute("""
        CREATE UNIQUE INDEX idx_user_public_id
        ON user(user_id)
    """)

    # Check foreign-key integrity before committing.
    violations = conn.execute(
        "PRAGMA foreign_key_check"
    ).fetchall()

    if violations:
        raise RuntimeError(
            f"Foreign-key violations detected: {violations}"
        )

    conn.commit()
    print("Migration completed successfully.")

except Exception:
    conn.rollback()
    print("Migration failed. Changes were rolled back.")
    raise

finally:
    conn.close()
