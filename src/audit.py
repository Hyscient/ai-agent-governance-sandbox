
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "audit.db"
GENESIS_HASH = "0" * 64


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

    encoded = json.dumps(content, sort_keys=True).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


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
                event_hash TEXT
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
            "event_hash": "TEXT"
        }

        for column, data_type in new_columns.items():
            if column not in columns:
                connection.execute(
                    f"ALTER TABLE audit_logs ADD COLUMN {column} {data_type}"
                )


def log_event(
    actor_user_id, action, decision, outcome, details="",
    approval_id=None, reviewer_id=None, account_id=None,
    destination_account_id=None, amount=None
):
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row

        # Serialise audit writes so each event links to the latest record.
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
            "amount": str(amount) if amount is not None else None
        }

        event_hash = calculate_hash(event, previous_hash)

        connection.execute("""
            INSERT INTO audit_logs (
                timestamp, actor_user_id, action, decision,
                outcome, details, approval_id, reviewer_id,
                account_id, destination_account_id, amount,
                previous_hash, event_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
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
            event_hash
        ))


def get_events():
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        connection.row_factory = sqlite3.Row
        rows = connection.execute(
            "SELECT * FROM audit_logs ORDER BY id"
        ).fetchall()

    return [dict(row) for row in rows]


def verify_audit_chain():
    events = get_events()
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

        if event["event_hash"] != expected_hash:
            return False

        previous_hash = event["event_hash"]

    return chain_started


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
