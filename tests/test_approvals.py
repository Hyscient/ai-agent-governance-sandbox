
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
        approvals, "DB_PATH", tmp_path / "approvals.db"
    )


def test_create_approval_request():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200, "ACC-1002"
    )

    approval = get_approval(approval_id)

    assert approval["status"] == "PENDING"
    assert approval["execution_status"] == "PENDING"


def test_admin_can_approve():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200
    )

    assert review_approval(approval_id, "USER-004", True)
    assert get_approval(approval_id)["status"] == "APPROVED"


def test_non_admin_cannot_approve():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200
    )

    assert not review_approval(approval_id, "USER-003", True)


def test_requester_cannot_approve_own_request():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200
    )

    assert not review_approval(approval_id, "USER-001", True)


def test_approval_cannot_be_reused():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200
    )

    assert review_approval(approval_id, "USER-004", True)
    assert not review_approval(approval_id, "USER-004", True)


def test_approval_survives_database_retrieval():
    approval_id = request_approval(
        "transfer_funds", "USER-001", "ACC-1001", 200
    )

    approval = get_approval(approval_id)

    assert approval is not None
    assert approval["approval_id"] == approval_id
    assert approval["amount"] == "200"
