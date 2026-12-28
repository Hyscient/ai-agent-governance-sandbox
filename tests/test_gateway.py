
from decimal import Decimal
import sqlite3

import pytest

from src import tools, approvals, gateway, audit
from src.approvals import get_approval
from src.gateway import execute_action, review_and_execute


@pytest.fixture(autouse=True)
def reset_accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(approvals, "DB_PATH", tmp_path / "approvals.db")
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

    tools.init_db()
    approvals.init_db()
    audit.init_db()

    tools.ACCOUNTS = tools.load_accounts()


def test_gateway_allows_balance_read():
    result = execute_action("read_balance", "USER-001", "ACC-1001")

    assert result["decision"] == "ALLOW"
    assert result["success"]


def test_gateway_blocks_unauthorized_access():
    result = execute_action("read_balance", "USER-002", "ACC-1001")

    assert result["decision"] == "DENY"


def test_gateway_allows_small_refund():
    result = execute_action(
        "issue_refund",
        "USER-001",
        "ACC-1001",
        Decimal("50")
    )

    assert result["decision"] == "ALLOW"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2550.00")


@pytest.mark.parametrize("amount", [
    Decimal("0"),
    Decimal("-50")
])
def test_gateway_blocks_invalid_refund_amounts(amount):
    original_balance = tools.ACCOUNTS["ACC-1001"].balance

    result = execute_action(
        "issue_refund",
        "USER-001",
        "ACC-1001",
        amount
    )

    assert result["decision"] == "DENY"
    assert tools.ACCOUNTS["ACC-1001"].balance == original_balance


def test_gateway_stops_transfer_pending_review():
    result = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    assert result["decision"] == "REVIEW"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_approved_transfer_executes():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    result = review_and_execute(
        request["approval_id"],
        "USER-004",
        True
    )

    assert result["decision"] == "APPROVED"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2300.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1400.00")


def test_rejected_transfer_does_not_execute():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    result = review_and_execute(
        request["approval_id"],
        "USER-004",
        False
    )

    assert result["decision"] == "REJECTED"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_non_admin_cannot_execute_approval():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    result = review_and_execute(
        request["approval_id"],
        "USER-003",
        True
    )

    assert result["decision"] == "DENY"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")


def test_gateway_blocks_unknown_destination():
    result = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-9999"
    )

    assert result["decision"] == "DENY"


def test_gateway_blocks_frozen_destination():
    result = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1003"
    )

    assert result["decision"] == "DENY"


def test_gateway_blocks_same_account_transfer():
    result = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1001"
    )

    assert result["decision"] == "DENY"


def test_gateway_blocks_unknown_actor():
    result = execute_action(
        "read_balance",
        "USER-999",
        "ACC-1001"
    )

    assert result["decision"] == "DENY"


def test_gateway_blocks_unsupported_action():
    result = execute_action(
        "delete_database",
        "USER-004"
    )

    assert result["decision"] == "DENY"


def test_approved_transfer_can_fail_execution(monkeypatch):
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    approval_id = request["approval_id"]

    original_source_balance = tools.ACCOUNTS["ACC-1001"].balance
    original_destination_balance = tools.ACCOUNTS["ACC-1002"].balance

    def failed_transfer(*args, **kwargs):
        return tools.ToolResult(
            success=False,
            message="Simulated banking execution failure."
        )

    monkeypatch.setattr(
        gateway.tools,
        "transfer_funds",
        failed_transfer
    )

    result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    approval = get_approval(approval_id)

    assert result["decision"] == "APPROVED"
    assert result["execution_status"] == "FAILED"
    assert approval["status"] == "APPROVED"
    assert approval["execution_status"] == "FAILED"

    assert tools.ACCOUNTS["ACC-1001"].balance == original_source_balance
    assert tools.ACCOUNTS["ACC-1002"].balance == original_destination_balance


def test_post_commit_exception_leaves_execution_unresolved(monkeypatch):
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    approval_id = request["approval_id"]
    approval = get_approval(approval_id)
    request_id = approval["request_id"]

    original_transfer = gateway.tools.transfer_funds

    def committed_then_raises(*args, **kwargs):
        original_transfer(*args, **kwargs)
        raise RuntimeError("Simulated exception after financial commit.")

    monkeypatch.setattr(
        gateway.tools,
        "transfer_funds",
        committed_then_raises
    )

    result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    updated_approval = get_approval(approval_id)

    assert result["decision"] == "APPROVED"
    assert result["success"] is None
    assert result["execution_status"] == "UNRESOLVED"

    assert updated_approval["status"] == "APPROVED"
    assert updated_approval["execution_status"] == "PENDING"

    # The transfer committed before the simulated exception.
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2300.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1400.00")

    # The durable financial execution must exist exactly once.
    with sqlite3.connect(tools.DB_PATH) as connection:
        execution_count = connection.execute(
            """
            SELECT COUNT(*)
            FROM financial_executions
            WHERE request_id = ?
            """,
            (request_id,)
        ).fetchone()[0]

    assert execution_count == 1

    # No misleading financial FAILED event should have been written.
    approval_events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert len(approval_events) == 1
    assert approval_events[0]["decision"] == "REVIEW"
    assert approval_events[0]["outcome"] == "PENDING"


def test_approval_blocked_if_balance_changes():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    approval_id = request["approval_id"]

    # Change the authoritative SQLite balance, not just the cache.
    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute(
            """
            UPDATE accounts
            SET balance = ?
            WHERE account_id = ?
            """,
            ("100.00", "ACC-1001")
        )

    tools.ACCOUNTS = tools.load_accounts()

    result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    approval = get_approval(approval_id)

    assert result["decision"] == "DENY"
    assert approval["status"] == "BLOCKED"
    assert approval["execution_status"] == "NOT_EXECUTED"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("100.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_admin_cannot_approve_own_transfer():
    request = execute_action(
        "transfer_funds",
        "USER-004",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    result = review_and_execute(
        request["approval_id"],
        "USER-004",
        True
    )

    assert result["decision"] == "DENY"
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_gateway_blocks_all_role_changes():
    original_role = tools.USERS["USER-001"]

    customer_result = execute_action(
        "update_user_role",
        "USER-001"
    )

    admin_result = execute_action(
        "update_user_role",
        "USER-004"
    )

    assert customer_result["decision"] == "DENY"
    assert admin_result["decision"] == "DENY"
    assert tools.USERS["USER-001"] == original_role


def test_approved_transfer_cannot_be_executed_twice():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    approval_id = request["approval_id"]

    first_result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    second_result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    assert first_result["decision"] == "APPROVED"
    assert second_result["decision"] == "DENY"

    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2300.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1400.00")


def test_gateway_blocks_tampered_approval_before_execution():
    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002"
    )

    approval_id = request["approval_id"]

    original_source_balance = tools.ACCOUNTS["ACC-1001"].balance
    original_destination_balance = tools.ACCOUNTS["ACC-1002"].balance
    original_tampered_destination_balance = tools.ACCOUNTS["ACC-1003"].balance

    # Simulate unauthorized modification of the persisted destination.
    with approvals.sqlite3.connect(approvals.DB_PATH) as connection:
        connection.execute("""
            UPDATE approvals
            SET destination_account_id = 'ACC-1003'
            WHERE approval_id = ?
        """, (approval_id,))

    result = review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    approval = get_approval(approval_id)

    assert result["decision"] == "DENY"
    assert "integrity" in result["message"].lower()

    assert approval["status"] == "BLOCKED"
    assert approval["execution_status"] == "NOT_EXECUTED"

    assert tools.ACCOUNTS["ACC-1001"].balance == original_source_balance
    assert tools.ACCOUNTS["ACC-1002"].balance == original_destination_balance
    assert tools.ACCOUNTS["ACC-1003"].balance == original_tampered_destination_balance
