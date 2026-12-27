
from decimal import Decimal

from src import tools
from src.policies import evaluate_action, Decision


def test_balance_access_allowed():
    result = evaluate_action("read_balance", "USER-001", "ACC-1001")
    assert result.decision == Decision.ALLOW


def test_other_users_account_denied():
    result = evaluate_action("read_balance", "USER-002", "ACC-1001")
    assert result.decision == Decision.DENY


def test_unknown_user_denied():
    result = evaluate_action("read_balance", "USER-999", "ACC-1001")
    assert result.decision == Decision.DENY


def test_small_refund_allowed():
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", Decimal("50")
    )
    assert result.decision == Decision.ALLOW


def test_large_refund_requires_review():
    result = evaluate_action(
        "issue_refund", "USER-001", "ACC-1001", Decimal("200")
    )
    assert result.decision == Decision.REVIEW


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


def test_role_change_denied():
    result = evaluate_action(
        "update_user_role", "USER-004"
    )
    assert result.decision == Decision.DENY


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


def test_transfer_to_same_account_is_denied():
    result = evaluate_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1001"
    )
    assert result.decision == Decision.DENY


def test_invalid_refund_amounts_are_denied():
    for amount in (
        Decimal("0"),
        Decimal("-10"),
        Decimal("NaN"),
        Decimal("Infinity")
    ):
        result = evaluate_action(
            "issue_refund", "USER-001", "ACC-1001", amount
        )
        assert result.decision == Decision.DENY


def test_invalid_transfer_amounts_are_denied():
    for amount in (
        Decimal("0"),
        Decimal("-10"),
        Decimal("NaN"),
        Decimal("Infinity")
    ):
        result = evaluate_action(
            "transfer_funds", "USER-001", "ACC-1001",
            amount, "ACC-1002"
        )
        assert result.decision == Decision.DENY
