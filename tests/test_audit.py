
import sqlite3

from src import audit


def test_audit_log_saves_and_retrieves_event(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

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


def test_audit_log_saves_transaction_details(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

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


def test_audit_chain_is_valid(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    assert audit.verify_audit_chain() is True


def test_audit_chain_detects_modified_record(tmp_path, monkeypatch):
    db_path = tmp_path / "audit.db"
    monkeypatch.setattr(audit, "DB_PATH", db_path)

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    assert audit.verify_audit_chain() is False


def test_legacy_records_are_reported_separately(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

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


def test_missing_hash_after_chain_starts_fails(tmp_path, monkeypatch):
    db_path = tmp_path / "audit.db"
    monkeypatch.setattr(audit, "DB_PATH", db_path)

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET event_hash = NULL
            WHERE id = 2
        """)

    assert audit.verify_audit_chain() is False


def test_empty_audit_database_status(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "NO_RECORDS"
    assert status["total_records"] == 0


def test_verified_audit_database_status(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")
    audit.log_event("USER-001", "issue_refund", "ALLOW", "EXECUTED")

    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "VERIFIED"
    assert status["legacy_records"] == 0
    assert status["hash_chained_records"] == 2


def test_invalid_audit_database_status(tmp_path, monkeypatch):
    db_path = tmp_path / "audit.db"
    monkeypatch.setattr(audit, "DB_PATH", db_path)

    audit.log_event("USER-001", "read_balance", "ALLOW", "EXECUTED")

    with sqlite3.connect(db_path) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET outcome = 'MODIFIED'
            WHERE id = 1
        """)

    status = audit.get_audit_integrity_status()

    assert status["integrity_status"] == "INVALID"
    assert status["chain_valid"] is False
