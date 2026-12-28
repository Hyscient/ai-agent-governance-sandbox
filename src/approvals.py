
import hashlib
import hmac
import json
import sqlite3
from decimal import Decimal, InvalidOperation
from uuid import uuid4
from pathlib import Path

from src.tools import USERS, UserRole


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "approvals.db"

EXECUTION_STATUSES = {
    "PENDING",
    "NOT_EXECUTED",
    "EXECUTED",
    "FAILED"
}

TERMINAL_EXECUTION_STATUSES = {
    "NOT_EXECUTED",
    "EXECUTED",
    "FAILED"
}


def canonical_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        raise ValueError("Invalid approval amount.")

    if not amount.is_finite():
        raise ValueError("Approval amount must be finite.")

    return format(amount.normalize(), "f")


def calculate_parameter_hash(
    action,
    actor_user_id,
    account_id,
    destination_account_id,
    amount
):
    parameters = {
        "action": action,
        "actor_user_id": actor_user_id,
        "account_id": account_id,
        "destination_account_id": destination_account_id,
        "amount": canonical_amount(amount)
    }

    canonical_payload = json.dumps(
        parameters,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=True
    )

    return hashlib.sha256(
        canonical_payload.encode("utf-8")
    ).hexdigest()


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
                execution_status TEXT NOT NULL,
                parameter_hash TEXT,
                request_id TEXT
            )
        """)

        columns = {
            row[1]
            for row in connection.execute(
                "PRAGMA table_info(approvals)"
            ).fetchall()
        }

        new_columns = {
            "parameter_hash": "TEXT",
            "request_id": "TEXT"
        }

        for column, data_type in new_columns.items():
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE approvals ADD COLUMN {column} {data_type}"
                )

        # Backfill existing records during migration.
        # These fingerprints establish a baseline from the existing
        # database values; they cannot prove those values were never
        # modified before this migration.
        rows = connection.execute("""
            SELECT approval_id, action, actor_user_id,
                   account_id, destination_account_id, amount
            FROM approvals
            WHERE parameter_hash IS NULL
        """).fetchall()

        for row in rows:
            approval_id, action, actor, account, destination, amount = row

            fingerprint = calculate_parameter_hash(
                action,
                actor,
                account,
                destination,
                amount
            )

            connection.execute("""
                UPDATE approvals
                SET parameter_hash = ?
                WHERE approval_id = ?
                  AND parameter_hash IS NULL
            """, (fingerprint, approval_id))


def request_approval(
    action,
    actor_user_id,
    account_id,
    amount,
    destination_account_id="",
    request_id=None
):
    init_db()

    approval_id = str(uuid4())
    amount_string = str(amount)

    parameter_hash = calculate_parameter_hash(
        action,
        actor_user_id,
        account_id,
        destination_account_id,
        amount_string
    )

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            INSERT INTO approvals (
                approval_id,
                action,
                actor_user_id,
                account_id,
                destination_account_id,
                amount,
                status,
                reviewer_id,
                execution_status,
                parameter_hash,
                request_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            approval_id,
            action,
            actor_user_id,
            account_id,
            destination_account_id,
            amount_string,
            "PENDING",
            None,
            "PENDING",
            parameter_hash,
            request_id
        ))

    return approval_id


def get_approval(approval_id):
    if not isinstance(approval_id, str) or not approval_id.strip():
        return None

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute(
            "SELECT * FROM approvals WHERE approval_id = ?",
            (approval_id,)
        ).fetchone()

    return dict(row) if row else None


def verify_approval_parameters(approval):
    if not isinstance(approval, dict):
        return False

    stored_hash = approval.get("parameter_hash")

    if not isinstance(stored_hash, str) or not stored_hash:
        return False

    try:
        calculated_hash = calculate_parameter_hash(
            approval["action"],
            approval["actor_user_id"],
            approval["account_id"],
            approval["destination_account_id"],
            approval["amount"]
        )
    except (KeyError, TypeError, ValueError):
        return False

    return hmac.compare_digest(stored_hash, calculated_hash)


def review_approval(approval_id, reviewer_id, approved):
    if (
        not isinstance(approval_id, str)
        or not approval_id.strip()
        or not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
        or not isinstance(approved, bool)
    ):
        return False

    if USERS.get(reviewer_id) != UserRole.ADMIN:
        return False

    init_db()

    status = "APPROVED" if approved else "REJECTED"

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute("""
            SELECT *
            FROM approvals
            WHERE approval_id = ?
              AND status = 'PENDING'
              AND actor_user_id <> ?
        """, (approval_id, reviewer_id)).fetchone()

        if row is None:
            return False

        columns = [
            description[0]
            for description in connection.execute(
                "SELECT * FROM approvals LIMIT 0"
            ).description
        ]

        approval = dict(zip(columns, row))

        if not verify_approval_parameters(approval):
            connection.execute("""
                UPDATE approvals
                SET status = 'BLOCKED',
                    reviewer_id = ?,
                    execution_status = 'NOT_EXECUTED'
                WHERE approval_id = ?
                  AND status = 'PENDING'
            """, (reviewer_id, approval_id))

            return False

        cursor = connection.execute("""
            UPDATE approvals
            SET status = ?, reviewer_id = ?
            WHERE approval_id = ?
              AND status = 'PENDING'
              AND actor_user_id <> ?
        """, (status, reviewer_id, approval_id, reviewer_id))

    return cursor.rowcount == 1


def update_execution_status(approval_id, status):
    if (
        not isinstance(approval_id, str)
        or not approval_id.strip()
        or status not in TERMINAL_EXECUTION_STATUSES
    ):
        return False

    if status in {"EXECUTED", "FAILED"}:
        permitted_approval_status = "APPROVED"
    else:
        permitted_approval_status = "REJECTED"

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute("""
            UPDATE approvals
            SET execution_status = ?
            WHERE approval_id = ?
              AND status = ?
              AND execution_status = 'PENDING'
        """, (
            status,
            approval_id,
            permitted_approval_status
        ))

    return cursor.rowcount == 1


def recover_execution_status(approval_id, execution_record):
    """
    Recover an approval's execution status from a verified financial
    execution record.

    This function never executes a financial operation. It only permits
    APPROVED/PENDING -> APPROVED/EXECUTED when the supplied durable
    execution record matches the persisted approval.

    The caller must independently verify the financial execution record
    against the authoritative financial ledger and audit evidence.
    """

    if (
        not isinstance(approval_id, str)
        or not approval_id.strip()
        or not isinstance(execution_record, dict)
    ):
        return False

    required_fields = {
        "approval_id",
        "request_id",
        "action",
        "actor_user_id",
        "account_id",
        "destination_account_id",
        "amount",
        "status"
    }

    if not required_fields.issubset(execution_record):
        return False

    # Only successful financial executions can repair approval status.
    if execution_record.get("status") != "EXECUTED":
        return False

    record_approval_id = execution_record.get("approval_id")
    record_request_id = execution_record.get("request_id")

    if (
        not isinstance(record_approval_id, str)
        or record_approval_id != approval_id
        or not isinstance(record_request_id, str)
        or not record_request_id.strip()
    ):
        return False

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        connection.execute("BEGIN IMMEDIATE")

        row = connection.execute("""
            SELECT *
            FROM approvals
            WHERE approval_id = ?
              AND status = 'APPROVED'
              AND execution_status = 'PENDING'
        """, (approval_id,)).fetchone()

        if row is None:
            return False

        approval = dict(row)

        # A recoverable approval must have a previously recorded request ID.
        # Legacy approvals without one require manual assessment.
        stored_request_id = approval.get("request_id")

        if (
            not isinstance(stored_request_id, str)
            or not stored_request_id.strip()
            or not hmac.compare_digest(
                stored_request_id,
                record_request_id
            )
        ):
            return False

        # The original reviewer must remain identifiable and authorized.
        reviewer_id = approval.get("reviewer_id")

        if (
            not isinstance(reviewer_id, str)
            or not reviewer_id.strip()
            or reviewer_id == approval["actor_user_id"]
            or USERS.get(reviewer_id) != UserRole.ADMIN
        ):
            return False

        # Verify the original approval's parameter fingerprint.
        if not verify_approval_parameters(approval):
            return False

        # Match every financial parameter against the durable execution.
        if (
            execution_record.get("action") != approval["action"]
            or execution_record.get("actor_user_id") != approval["actor_user_id"]
            or execution_record.get("account_id") != approval["account_id"]
            or execution_record.get("destination_account_id")
            != approval["destination_account_id"]
        ):
            return False

        try:
            approval_amount = canonical_amount(approval["amount"])
            execution_amount = canonical_amount(execution_record["amount"])
        except (TypeError, ValueError):
            return False

        if approval_amount != execution_amount:
            return False

        cursor = connection.execute("""
            UPDATE approvals
            SET execution_status = 'EXECUTED'
            WHERE approval_id = ?
              AND status = 'APPROVED'
              AND execution_status = 'PENDING'
              AND request_id = ?
        """, (
            approval_id,
            record_request_id
        ))

    return cursor.rowcount == 1


def block_approval(approval_id, reviewer_id):
    if (
        not isinstance(approval_id, str)
        or not approval_id.strip()
        or not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
        or USERS.get(reviewer_id) != UserRole.ADMIN
    ):
        return False

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        cursor = connection.execute("""
            UPDATE approvals
            SET status = 'BLOCKED',
                reviewer_id = ?,
                execution_status = 'NOT_EXECUTED'
            WHERE approval_id = ?
              AND status = 'PENDING'
              AND actor_user_id <> ?
        """, (reviewer_id, approval_id, reviewer_id))

    return cursor.rowcount == 1
