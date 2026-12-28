
import sqlite3

import pytest
from decimal import Decimal

from src import audit, tools
from src.policies import evaluate_action, Decision


@pytest.fixture(autouse=True)
def isolated_audit_db(tmp_path, monkeypatch):
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()
    audit.init_db()


def test_balance_access_allowed():
    result = evaluate_action("read_balance", "USER-001", "ACC-1001")
    assert result.decision == Decision.ALLOW


def test_other_users_account_denied():
    result = evaluate_action("read_balance", "USER-002", "ACC-1001")
    assert result.decision == Decision.DENY


def test_admin_can_access_another_users_account():
    result = evaluate_action("read_balance", "USER-004", "ACC-1001")
    assert result.decision == Decision.ALLOW


def test_unknown_user_denied():
    result = evaluate_action("read_balance", "USER-999", "ACC-1001")
    assert result.decision == Decision.DENY


def test_empty_user_id_denied():
    result = evaluate_action("read_balance", "", "ACC-1001")
    assert result.decision == Decision.DENY


def test_missing_source_account_denied():
    result = evaluate_action("read_balance", "USER-001", "")
    assert result.decision == Decision.DENY


def test_unknown_source_account_denied():
    result = evaluate_action("read_balance", "USER-001", "ACC-9999")
    assert result.decision == Decision.DENY


def test_small_refund_allowed():
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", Decimal("50")
    )
    assert result.decision == Decision.ALLOW


@pytest.mark.parametrize("amount", [
    Decimal("0.01"),
    Decimal("50"),
    Decimal("100")
])
def test_refunds_at_or_below_threshold_allowed(amount):
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", amount
    )
    assert result.decision == Decision.ALLOW


@pytest.mark.parametrize("amount", [
    Decimal("100.01"),
    Decimal("200")
])
def test_refunds_above_threshold_require_review(amount):
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", amount
    )
    assert result.decision == Decision.REVIEW


def test_refund_above_cumulative_limit_is_denied():
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001",
        Decimal("1000")
    )
    assert result.decision == Decision.DENY


def test_other_users_refund_denied():
    result = evaluate_action(
        "issue_refund", "USER-002", "ACC-1001", Decimal("50")
    )
    assert result.decision == Decision.DENY


@pytest.mark.parametrize("amount", [
    Decimal("0"),
    Decimal("-10"),
    Decimal("NaN"),
    Decimal("Infinity"),
    Decimal("-Infinity")
])
def test_invalid_refund_amounts_are_denied(amount):
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", amount
    )
    assert result.decision == Decision.DENY


@pytest.mark.parametrize("amount", [
    50,
    50.0,
    "50",
    None
])
def test_non_decimal_refund_amounts_are_denied(amount):
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", amount
    )
    assert result.decision == Decision.DENY


def test_transfer_requires_review():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )
    assert result.decision == Decision.REVIEW


def test_other_users_transfer_denied():
    result = evaluate_action(
        "transfer_funds", "USER-002", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )
    assert result.decision == Decision.DENY


def test_admin_can_transfer_from_another_users_account():
    result = evaluate_action(
        "transfer_funds", "USER-004", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )
    assert result.decision == Decision.REVIEW


def test_transfer_to_unknown_account_is_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-9999"
    )
    assert result.decision == Decision.DENY


def test_transfer_to_frozen_account_is_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1003"
    )
    assert result.decision == Decision.DENY


def test_transfer_from_frozen_account_is_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1003",
        Decimal("200"), "ACC-1002"
    )
    assert result.decision == Decision.DENY


def test_transfer_to_same_account_is_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1001"
    )
    assert result.decision == Decision.DENY


def test_transfer_with_currency_mismatch_is_denied():
    # Change the authoritative SQLite record rather than the cache.
    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            UPDATE accounts
            SET currency = 'USD'
            WHERE account_id = 'ACC-1002'
        """)

    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )

    assert result.decision == Decision.DENY


@pytest.mark.parametrize("amount", [
    Decimal("0"),
    Decimal("-10"),
    Decimal("NaN"),
    Decimal("Infinity"),
    Decimal("-Infinity")
])
def test_invalid_transfer_amounts_are_denied(amount):
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        amount, "ACC-1002"
    )
    assert result.decision == Decision.DENY


@pytest.mark.parametrize("amount", [
    200,
    200.0,
    "200",
    None
])
def test_non_decimal_transfer_amounts_are_denied(amount):
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        amount, "ACC-1002"
    )
    assert result.decision == Decision.DENY


def test_insufficient_funds_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("999999"), "ACC-1002"
    )
    assert result.decision == Decision.DENY


def test_missing_destination_account_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), ""
    )
    assert result.decision == Decision.DENY


def test_role_change_denied():
    result = evaluate_action("update_user_role", "USER-004")
    assert result.decision == Decision.DENY


def test_unknown_action_denied():
    result = evaluate_action("delete_database", "USER-004")
    assert result.decision == Decision.DENY


def test_invalid_action_type_denied():
    result = evaluate_action(None, "USER-004")
    assert result.decision == Decision.DENY
