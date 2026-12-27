
import sqlite3
from uuid import uuid4
from pathlib import Path

from src.tools import USERS, UserRole


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "approvals.db"


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS approvals (
                approval_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                actor_user_id TEXT NOT NULL,
                account_id TEXT,
                destination_account_id TEXT,
                amount TEXT NOT NULL,
                status TEXT NOT NULL,
                reviewer_id TEXT,
                execution_status TEXT NOT NULL
            )
        """)


def request_approval(action, actor_user_id, account_id, amount,
                     destination_account_id=""):

    init_db()
    approval_id = str(uuid4())[:8]

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            INSERT INTO approvals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            approval_id, action, actor_user_id, account_id,
            destination_account_id, str(amount), "PENDING",
            None, "PENDING"
        ))

    return approval_id


def get_approval(approval_id):
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        row = connection.execute(
            "SELECT * FROM approvals WHERE approval_id = ?",
            (approval_id,)
        ).fetchone()

    return dict(row) if row else None


def review_approval(approval_id, reviewer_id, approved):
    request = get_approval(approval_id)

    if not request or request["status"] != "PENDING":
        return False

    if USERS.get(reviewer_id) != UserRole.ADMIN:
        return False

    if reviewer_id == request["actor_user_id"]:
        return False

    status = "APPROVED" if approved else "REJECTED"

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute("""
            UPDATE approvals
            SET status = ?, reviewer_id = ?
            WHERE approval_id = ? AND status = 'PENDING'
        """, (status, reviewer_id, approval_id))

    return cursor.rowcount == 1


def update_execution_status(approval_id, status):
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            UPDATE approvals
            SET execution_status = ?
            WHERE approval_id = ?
        """, (status, approval_id))


def block_approval(approval_id, reviewer_id):
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute("""
            UPDATE approvals
            SET status = 'BLOCKED',
                reviewer_id = ?,
                execution_status = 'NOT_EXECUTED'
            WHERE approval_id = ? AND status = 'PENDING'
        """, (reviewer_id, approval_id))

    return cursor.rowcount == 1
