import hashlib
import json
import sqlite3

import pytest

from src import audit


@pytest.fixture
def audit_db(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")
    monkeypatch.setenv(
        "AUDIT_CHECKPOINT_HMAC_KEY",
        "test-secret-key-for-audit-checkpoints"
    )


def test_audit_log_saves_and_retrieves_event(audit_db):
    audit.log_event(
        "USER-001",
        "transfer_funds",
        "REVIEW",
        "PENDING",
        "Human approval required."
    )

    events = audit.get_events()

    assert len(events) == 1
    assert events[0]["actor_user_id"] == "USER-001"
    assert events[0]["decision"] == "REVIEW"
    assert events[0]["outcome"] == "PENDING"


def test_audit_log_saves_transaction_details(audit_db):
    audit.log_event(
        "USER-001",
        "transfer_funds",
        "APPROVED",
        "EXECUTED",
        "Transfer completed.",
        account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount="200"
    )

    event = audit.get_events()[0]

    assert event["account_id"] == "ACC-1001"
    assert event["destination_account_id"] == "ACC-1002"
    assert event["amount"] == "200"


def test_audit_chain_is_valid(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    assert audit.verify_audit_chain() is True


def test_audit_chain_detects_modified_record(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    assert audit.verify_audit_chain() is False


def test_legacy_records_are_reported_separately(audit_db):
    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE audit_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                timestamp TEXT NOT NULL,
                actor_user_id TEXT NOT NULL,
                action TEXT NOT NULL,
                decision TEXT NOT NULL,
                outcome TEXT NOT NULL,
                details TEXT
            )
        """)
        connection.execute("""
            INSERT INTO audit_logs
            (timestamp, actor_user_id, action, decision, outcome)
            VALUES ('2026-01-01', 'USER-001', 'read_balance', 'ALLOW', 'EXECUTED')
        """)

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    status = audit.get_audit_integrity_status()

    assert status["total_records"] == 2
    assert status["legacy_records"] == 1
    assert status["hash_chained_records"] == 1
    assert status["chain_valid"] is True
    assert status["integrity_status"] == "PARTIALLY_VERIFIED"


def test_missing_hash_after_chain_starts_fails(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET event_hash = NULL
            WHERE id = 2
        """)

    assert audit.verify_audit_chain() is False


def test_empty_audit_database_status(audit_db):
    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "NO_RECORDS"
    assert status["total_records"] == 0


def test_verified_audit_database_status(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "VERIFIED"
    assert status["legacy_records"] == 0
    assert status["hash_chained_records"] == 2


def test_invalid_audit_database_status(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "INVALID"
    assert status["chain_valid"] is False


def test_request_id_is_saved_and_retrieved(audit_db):
    request_id = "request-123"

    audit.log_event(
        "USER-001",
        "transfer_funds",
        "REVIEW",
        "PENDING",
        "Approval required.",
        request_id=request_id
    )

    events = audit.get_events()

    assert len(events) == 1
    assert events[0]["request_id"] == request_id


def test_request_id_is_included_in_event_hash(audit_db):
    request_id = "request-456"

    audit.log_event(
        "USER-001",
        "read_balance",
        "ALLOW",
        "EXECUTED",
        request_id=request_id
    )

    event = audit.get_events()[0]

    expected_hash = audit.calculate_hash(
        event,
        audit.GENESIS_HASH
    )

    assert event["event_hash"] == expected_hash
    assert audit.verify_audit_chain() is True


def test_modified_request_id_invalidates_audit_chain(audit_db):
    audit.log_event(
        "USER-001",
        "transfer_funds",
        "REVIEW",
        "PENDING",
        request_id="original-request"
    )

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET request_id = 'modified-request'
            WHERE id = 1
        """)

    assert audit.verify_audit_chain() is False


def test_historical_hash_without_request_id_remains_valid(audit_db):
    event = {
        "timestamp": "2026-01-01T00:00:00+00:00",
        "actor_user_id": "USER-001",
        "action": "read_balance",
        "decision": "ALLOW",
        "outcome": "EXECUTED",
        "details": "",
        "approval_id": None,
        "reviewer_id": None,
        "account_id": None,
        "destination_account_id": None,
        "amount": None
    }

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
        "previous_hash": audit.GENESIS_HASH
    }

    encoded = json.dumps(
        content,
        sort_keys=True
    ).encode("utf-8")

    historical_hash = hashlib.sha256(encoded).hexdigest()

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE audit_logs (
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
                event_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            event["timestamp"],
            event["actor_user_id"],
            event["action"],
            event["decision"],
            event["outcome"],
            event["details"],
            event["approval_id"],
            event["reviewer_id"],
            event["account_id"],
            event["destination_account_id"],
            event["amount"],
            audit.GENESIS_HASH,
            historical_hash
        ))

    events = audit.get_events()

    assert events[0]["request_id"] is None
    assert events[0]["event_hash"] == historical_hash
    assert audit.verify_audit_chain() is True


# HMAC checkpoint tests


def test_create_signed_audit_checkpoint(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()

    assert checkpoint is not None
    assert checkpoint["record_count"] == 2
    assert checkpoint["root_hash"] == audit.get_events()[-1]["event_hash"]
    assert checkpoint["signature"]
    assert checkpoint["checkpoint_id"] is not None


def test_verify_valid_audit_checkpoint(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()

    assert audit.verify_audit_checkpoint(checkpoint) is True


def test_checkpoint_detects_modified_signature(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()
    checkpoint["signature"] = "0" * 64

    assert audit.verify_audit_checkpoint(checkpoint) is False


def test_checkpoint_detects_modified_root_hash(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()
    checkpoint["root_hash"] = "0" * 64

    assert audit.verify_audit_checkpoint(checkpoint) is False


def test_checkpoint_detects_modified_checkpoint_record(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_checkpoints
            SET root_hash = ?
            WHERE checkpoint_id = ?
        """, ("0" * 64, checkpoint["checkpoint_id"]))

    stored_checkpoint = audit.get_audit_checkpoint(
        checkpoint["checkpoint_id"]
    )

    assert audit.verify_audit_checkpoint(stored_checkpoint) is False


def test_checkpoint_detects_modified_checkpointed_audit_event(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    assert audit.verify_audit_checkpoint(checkpoint) is False


def test_new_audit_events_do_not_invalidate_old_checkpoint(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    checkpoint = audit.create_audit_checkpoint()

    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    assert audit.verify_audit_checkpoint(checkpoint) is True


def test_checkpoint_requires_valid_audit_chain(audit_db):
    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    with pytest.raises(ValueError):
        audit.create_audit_checkpoint()


def test_checkpoint_requires_hmac_secret(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")
    monkeypatch.delenv("AUDIT_CHECKPOINT_HMAC_KEY", raising=False)

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with pytest.raises(ValueError):
        audit.create_audit_checkpoint()