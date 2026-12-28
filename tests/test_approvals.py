import sqlite3
from concurrent.futures import ThreadPoolExecutor

import pytest

from src import approvals, tools
from src.approvals import (
    request_approval,
    get_approval,
    review_approval,
    update_execution_status,
    block_approval
)


@pytest.fixture(autouse=True)
def isolated_database(tmp_path, monkeypatch):
    monkeypatch.setattr(
        approvals,
        "DB_PATH",
        tmp_path / "approvals.db"
    )


def create_request(
    actor_user_id="USER-001",
    amount=200,
    request_id=None
):
    return request_approval(
        "transfer_funds",
        actor_user_id,
        "ACC-1001",
        amount,
        "ACC-1002",
        request_id=request_id
    )


def test_create_approval():
    approval_id = create_request()

    approval = get_approval(approval_id)

    assert approval is not None
    assert approval["approval_id"] == approval_id
    assert approval["status"] == "PENDING"
    assert approval["execution_status"] == "PENDING"


def test_retrieve_missing_approval():
    assert get_approval("missing-id") is None


def test_reject_invalid_approval_id():
    assert get_approval(None) is None
    assert get_approval("") is None
    assert get_approval("   ") is None


def test_approval_ids_are_unique():
    first = create_request()
    second = create_request()

    assert first != second


def test_request_id_is_stored_and_retrieved():
    approval_id = create_request(request_id="request-123")

    approval = get_approval(approval_id)

    assert approval["request_id"] == "request-123"


def test_request_id_is_optional_for_backward_compatibility():
    approval_id = create_request()

    approval = get_approval(approval_id)

    assert approval["request_id"] is None


def test_request_id_does_not_change_parameter_fingerprint():
    first_id = create_request(request_id="request-001")
    second_id = create_request(request_id="request-002")

    first = get_approval(first_id)
    second = get_approval(second_id)

    assert first["parameter_hash"] == second["parameter_hash"]


def test_request_id_column_is_migrated_for_existing_database():
    with sqlite3.connect(approvals.DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE approvals (
                approval_id TEXT PRIMARY KEY,
                action TEXT NOT NULL,
                actor_user_id TEXT NOT NULL,
                account_id TEXT,
                destination_account_id TEXT,
                amount TEXT NOT NULL,
                status TEXT NOT NULL,
                reviewer_id TEXT,
                execution_status TEXT NOT NULL,
                parameter_hash TEXT
            )
        """)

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
                parameter_hash
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "legacy-approval",
            "transfer_funds",
            "USER-001",
            "ACC-1001",
            "ACC-1002",
            "200",
            "PENDING",
            None,
            "PENDING",
            None
        ))

    approval = get_approval("legacy-approval")

    assert approval is not None
    assert "request_id" in approval
    assert approval["request_id"] is None
    assert approval["parameter_hash"] is not None


def test_non_admin_cannot_review():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-001",
        True
    ) is False


def test_unknown_reviewer_cannot_review():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "UNKNOWN",
        True
    ) is False


def test_admin_can_review():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is True


def test_requester_cannot_review_own_approval():
    approval_id = create_request("USER-004")

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is False


def test_approval_cannot_be_reviewed_twice():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is True

    assert review_approval(
        approval_id,
        "USER-004",
        False
    ) is False


def test_rejected_approval_cannot_be_reused():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        False
    ) is True

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is False


def test_unknown_approval_cannot_be_reviewed():
    assert review_approval(
        "missing-id",
        "USER-004",
        True
    ) is False


def test_invalid_review_decision_is_rejected():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        "yes"
    ) is False


def test_execution_status_can_be_updated_after_approval():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is True

    assert update_execution_status(
        approval_id,
        "EXECUTED"
    ) is True

    assert get_approval(approval_id)["execution_status"] == "EXECUTED"


def test_execution_status_can_be_updated_after_rejection():
    approval_id = create_request()

    assert review_approval(
        approval_id,
        "USER-004",
        False
    ) is True

    assert update_execution_status(
        approval_id,
        "NOT_EXECUTED"
    ) is True


def test_invalid_execution_status_is_rejected():
    approval_id = create_request()

    assert update_execution_status(
        approval_id,
        "INVALID"
    ) is False


def test_execution_status_cannot_be_updated_before_review():
    approval_id = create_request()

    assert update_execution_status(
        approval_id,
        "EXECUTED"
    ) is False


def test_terminal_execution_status_cannot_be_overwritten():
    approval_id = create_request()

    review_approval(approval_id, "USER-004", True)

    assert update_execution_status(
        approval_id,
        "EXECUTED"
    ) is True

    assert update_execution_status(
        approval_id,
        "FAILED"
    ) is False


def test_invalid_approval_id_cannot_update_execution_status():
    assert update_execution_status(
        "",
        "EXECUTED"
    ) is False


def test_admin_can_block_pending_approval():
    approval_id = create_request()

    assert block_approval(
        approval_id,
        "USER-004"
    ) is True

    approval = get_approval(approval_id)

    assert approval["status"] == "BLOCKED"
    assert approval["execution_status"] == "NOT_EXECUTED"


def test_non_admin_cannot_block_approval():
    approval_id = create_request()

    assert block_approval(
        approval_id,
        "USER-001"
    ) is False


def test_requester_cannot_block_own_approval():
    approval_id = create_request("USER-004")

    assert block_approval(
        approval_id,
        "USER-004"
    ) is False


def test_approved_approval_cannot_be_blocked():
    approval_id = create_request()

    review_approval(approval_id, "USER-004", True)

    assert block_approval(
        approval_id,
        "USER-004"
    ) is False


def test_rejected_approval_cannot_be_blocked():
    approval_id = create_request()

    review_approval(approval_id, "USER-004", False)

    assert block_approval(
        approval_id,
        "USER-004"
    ) is False


def test_concurrent_reviewers_only_one_wins(monkeypatch):
    approval_id = create_request()

    # Temporarily register a second administrator for this test.
    monkeypatch.setitem(
        tools.USERS,
        "ADMIN-TEST-002",
        tools.USERS["USER-004"]
    )

    reviewers = ["USER-004", "ADMIN-TEST-002"]

    def review(reviewer):
        return review_approval(
            approval_id,
            reviewer,
            True
        )

    with ThreadPoolExecutor(max_workers=2) as executor:
        results = list(executor.map(review, reviewers))

    assert results.count(True) == 1
    assert results.count(False) == 1

    approval = get_approval(approval_id)

    assert approval["status"] == "APPROVED"
    assert approval["reviewer_id"] in reviewers


def test_parameter_fingerprint_is_created():
    approval_id = create_request()

    approval = get_approval(approval_id)

    assert approval["parameter_hash"] is not None
    assert approvals.verify_approval_parameters(approval) is True


def test_amount_tampering_invalidates_fingerprint():
    approval_id = create_request()

    approval = get_approval(approval_id)
    approval["amount"] = "999"

    assert approvals.verify_approval_parameters(approval) is False


def test_tampered_approval_is_blocked_before_review():
    approval_id = create_request()

    with sqlite3.connect(approvals.DB_PATH) as connection:
        connection.execute("""
            UPDATE approvals
            SET amount = ?
            WHERE approval_id = ?
        """, ("999", approval_id))

    assert review_approval(
        approval_id,
        "USER-004",
        True
    ) is False

    approval = get_approval(approval_id)

    assert approval["status"] == "BLOCKED"
    assert approval["execution_status"] == "NOT_EXECUTED"


def test_equivalent_decimal_formats_have_same_fingerprint():
    first = approvals.calculate_parameter_hash(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        "ACC-1002",
        "200.00"
    )

    second = approvals.calculate_parameter_hash(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        "ACC-1002",
        "200.0"
    )

    assert first == second
