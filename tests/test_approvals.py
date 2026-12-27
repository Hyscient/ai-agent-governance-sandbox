
import pytest

from src import approvals
from src.approvals import (
    request_approval,
    get_approval,
    review_approval
)


@pytest.fixture(autouse=True)
def reset_approvals(tmp_path, monkeypatch):
    monkeypatch.setattr(
        approvals,
        "DB_PATH",
        tmp_path / "approvals.db"
    )


def create_request():
    return request_approval(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        200,
        "ACC-1002"
    )


def test_create_approval_request():
    approval_id = create_request()
    approval = get_approval(approval_id)

    assert approval is not None
    assert approval["approval_id"] == approval_id
    assert approval["status"] == "PENDING"
    assert approval["execution_status"] == "PENDING"


def test_admin_can_approve():
    approval_id = create_request()

    assert review_approval(approval_id, "USER-004", True)
    assert get_approval(approval_id)["status"] == "APPROVED"


def test_admin_can_reject():
    approval_id = create_request()

    assert review_approval(approval_id, "USER-004", False)

    approval = get_approval(approval_id)

    assert approval["status"] == "REJECTED"
    assert approval["execution_status"] == "PENDING"


def test_non_admin_cannot_approve():
    approval_id = create_request()

    assert not review_approval(approval_id, "USER-003", True)
    assert get_approval(approval_id)["status"] == "PENDING"


def test_unknown_reviewer_cannot_approve():
    approval_id = create_request()

    assert not review_approval(approval_id, "USER-999", True)
    assert get_approval(approval_id)["status"] == "PENDING"


def test_requester_cannot_approve_own_request():
    approval_id = create_request()

    assert not review_approval(approval_id, "USER-001", True)
    assert get_approval(approval_id)["status"] == "PENDING"


def test_approval_cannot_be_reused():
    approval_id = create_request()

    assert review_approval(approval_id, "USER-004", True)
    assert not review_approval(approval_id, "USER-004", True)

    assert get_approval(approval_id)["status"] == "APPROVED"


def test_rejected_approval_cannot_be_reused():
    approval_id = create_request()

    assert review_approval(approval_id, "USER-004", False)
    assert not review_approval(approval_id, "USER-004", True)

    assert get_approval(approval_id)["status"] == "REJECTED"


def test_unknown_approval_cannot_be_reviewed():
    assert not review_approval(
        "non-existent-approval",
        "USER-004",
        True
    )


def test_invalid_decision_is_rejected():
    approval_id = create_request()

    assert not review_approval(
        approval_id,
        "USER-004",
        "approve"
    )

    assert get_approval(approval_id)["status"] == "PENDING"


def test_approval_survives_database_retrieval():
    approval_id = create_request()
    approval = get_approval(approval_id)

    assert approval is not None
    assert approval["approval_id"] == approval_id
    assert approval["amount"] == "200"
    assert approval["actor_user_id"] == "USER-001"
    assert approval["action"] == "transfer_funds"
    assert approval["account_id"] == "ACC-1001"
    assert approval["destination_account_id"] == "ACC-1002"


def test_missing_approval_returns_none():
    assert get_approval("non-existent-approval") is None


def test_each_approval_request_has_unique_id():
    first_id = create_request()
    second_id = create_request()

    assert first_id != second_id
