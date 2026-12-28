import hashlib
import hmac
import json
import os
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "audit.db"
GENESIS_HASH = "0" * 64
CHECKPOINT_KEY_ENV = "AUDIT_CHECKPOINT_HMAC_KEY"


def calculate_hash(event, previous_hash):
    content = {
        "timestamp": event["timestamp"],
        "actor_user_id": event["actor_user_id"],
        "action": event["action"],
        "decision": event["decision"],
        "outcome": event["outcome"],
        "details": event["details"],
        "approval_id": event["approval_id"],
        "reviewer_id": event["reviewer_id"],
        "account_id": event["account_id"],
        "destination_account_id": event["destination_account_id"],
        "amount": event["amount"],
        "previous_hash": previous_hash
    }

    # Preserve compatibility with historical audit hashes.
    if event.get("request_id") is not None:
        content["request_id"] = event["request_id"]

    encoded = json.dumps(content, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _get_checkpoint_key():
    key = os.getenv(CHECKPOINT_KEY_ENV)

    if not key:
        raise ValueError(
            f"Missing required environment variable: {CHECKPOINT_KEY_ENV}"
        )

    return key.encode("utf-8")


def _checkpoint_payload(checkpoint):
    return {
        "checkpoint_id": checkpoint["checkpoint_id"],
        "created_at": checkpoint["created_at"],
        "record_count": checkpoint["record_count"],
        "root_hash": checkpoint["root_hash"]
    }


def _sign_checkpoint(checkpoint, key):
    payload = json.dumps(
        _checkpoint_payload(checkpoint),
        sort_keys=True,
        separators=(",", ":")
    ).encode("utf-8")

    return hmac.new(
        key,
        payload,
        hashlib.sha256
    ).hexdigest()


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor_user_id TEXT NOT NULL,
                action TEXT NOT NULL,
                decision TEXT NOT NULL,
                outcome TEXT NOT NULL,
                details TEXT,
                approval_id TEXT,
                reviewer_id TEXT,
                account_id TEXT,
                destination_account_id TEXT,
                amount TEXT,
                previous_hash TEXT,
                event_hash TEXT,
                request_id TEXT
            )
        """)

        columns = {
            row[1] for row in connection.execute(
                "PRAGMA table_info(audit_logs)"
            )
        }

        new_columns = {
            "approval_id": "TEXT",
            "reviewer_id": "TEXT",
            "account_id": "TEXT",
            "destination_account_id": "TEXT",
            "amount": "TEXT",
            "previous_hash": "TEXT",
            "event_hash": "TEXT",
            "request_id": "TEXT"
        }

        for column, data_type in new_columns.items():
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE audit_logs ADD COLUMN {column} {data_type}"
                )

        connection.execute("""
            CREATE TABLE IF NOT EXISTS audit_checkpoints (
                checkpoint_id TEXT PRIMARY KEY,
                created_at TEXT NOT NULL,
                record_count INTEGER NOT NULL,
                root_hash TEXT NOT NULL,
                signature TEXT NOT NULL
            )
        """)


def log_event(
    actor_user_id,
    action,
    decision,
    outcome,
    details="",
    approval_id=None,
    reviewer_id=None,
    account_id=None,
    destination_account_id=None,
    amount=None,
    request_id=None
):
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        connection.execute("BEGIN IMMEDIATE")

        previous = connection.execute(
            "SELECT event_hash FROM audit_logs ORDER BY id DESC LIMIT 1"
        ).fetchone()

        previous_hash = (
            previous["event_hash"] if previous and previous["event_hash"]
            else GENESIS_HASH
        )

        event = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "actor_user_id": actor_user_id,
            "action": action,
            "decision": decision,
            "outcome": outcome,
            "details": details,
            "approval_id": approval_id,
            "reviewer_id": reviewer_id,
            "account_id": account_id,
            "destination_account_id": destination_account_id,
            "amount": str(amount) if amount is not None else None,
            "request_id": request_id
        }

        event_hash = calculate_hash(event, previous_hash)

        connection.execute("""
            INSERT INTO audit_logs (
                timestamp,
                actor_user_id,
                action,
                decision,
                outcome,
                details,
                approval_id,
                reviewer_id,
                account_id,
                destination_account_id,
                amount,
                previous_hash,
                event_hash,
                request_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            event["timestamp"],
            actor_user_id,
            action,
            decision,
            outcome,
            details,
            approval_id,
            reviewer_id,
            account_id,
            destination_account_id,
            event["amount"],
            previous_hash,
            event_hash,
            request_id
        ))


def get_events():
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        rows = connection.execute(
            "SELECT * FROM audit_logs ORDER BY id"
        ).fetchall()

    return [dict(row) for row in rows]


def _verify_events(events):
    previous_hash = GENESIS_HASH
    chain_started = False

    for event in events:
        if not event["event_hash"]:
            if chain_started:
                return False
            continue

        chain_started = True

        if event["previous_hash"] != previous_hash:
            return False

        expected_hash = calculate_hash(event, previous_hash)

        if not hmac.compare_digest(
            event["event_hash"],
            expected_hash
        ):
            return False

        previous_hash = event["event_hash"]

    return chain_started


def verify_audit_chain():
    return _verify_events(get_events())


def get_audit_integrity_status():
    events = get_events()

    legacy = [event for event in events if not event["event_hash"]]
    chained = [event for event in events if event["event_hash"]]

    valid = verify_audit_chain()

    if not events:
        status = "NO_RECORDS"
    elif not valid:
        status = "INVALID"
    elif legacy:
        status = "PARTIALLY_VERIFIED"
    else:
        status = "VERIFIED"

    return {
        "integrity_status": status,
        "total_records": len(events),
        "legacy_records": len(legacy),
        "hash_chained_records": len(chained),
        "chain_valid": valid,
        "first_chained_record": chained[0]["id"] if chained else None
    }


def create_audit_checkpoint():
    key = _get_checkpoint_key()

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        connection.execute("BEGIN IMMEDIATE")

        rows = connection.execute(
            "SELECT * FROM audit_logs ORDER BY id"
        ).fetchall()

        events = [dict(row) for row in rows]

        if not _verify_events(events):
            raise ValueError(
                "Cannot create checkpoint: audit chain is invalid."
            )

        if not events:
            raise ValueError(
                "Cannot create checkpoint: audit log is empty."
            )

        checkpoint = {
            "checkpoint_id": str(uuid.uuid4()),
            "created_at": datetime.now(timezone.utc).isoformat(),
            "record_count": len(events),
            "root_hash": events[-1]["event_hash"]
        }

        checkpoint["signature"] = _sign_checkpoint(
            checkpoint,
            key
        )

        connection.execute("""
            INSERT INTO audit_checkpoints (
                checkpoint_id,
                created_at,
                record_count,
                root_hash,
                signature
            )
            VALUES (?, ?, ?, ?, ?)
        """, (
            checkpoint["checkpoint_id"],
            checkpoint["created_at"],
            checkpoint["record_count"],
            checkpoint["root_hash"],
            checkpoint["signature"]
        ))

    return checkpoint


def get_audit_checkpoint(checkpoint_id):
    if not isinstance(checkpoint_id, str) or not checkpoint_id.strip():
        return None

    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        row = connection.execute("""
            SELECT *
            FROM audit_checkpoints
            WHERE checkpoint_id = ?
        """, (checkpoint_id,)).fetchone()

    return dict(row) if row else None


def verify_audit_checkpoint(checkpoint):
    if not isinstance(checkpoint, dict):
        return False

    required_fields = {
        "checkpoint_id",
        "created_at",
        "record_count",
        "root_hash",
        "signature"
    }

    if not required_fields.issubset(checkpoint):
        return False

    try:
        key = _get_checkpoint_key()

        if not isinstance(checkpoint["record_count"], int):
            return False

        if checkpoint["record_count"] <= 0:
            return False

        if not isinstance(checkpoint["root_hash"], str):
            return False

        if not isinstance(checkpoint["signature"], str):
            return False

        expected_signature = _sign_checkpoint(
            checkpoint,
            key
        )

        if not hmac.compare_digest(
            checkpoint["signature"],
            expected_signature
        ):
            return False

        events = get_events()
        record_count = checkpoint["record_count"]

        if len(events) < record_count:
            return False

        checkpointed_events = events[:record_count]

        if not _verify_events(checkpointed_events):
            return False

        actual_root_hash = checkpointed_events[-1]["event_hash"]

        if not isinstance(actual_root_hash, str):
            return False

        if not hmac.compare_digest(
            checkpoint["root_hash"],
            actual_root_hash
        ):
            return False

        return True

    except (ValueError, KeyError, TypeError):
        return False