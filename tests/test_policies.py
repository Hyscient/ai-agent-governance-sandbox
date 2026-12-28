import sqlite3

import pytest

from datetime import datetime, timedelta, timezone
from decimal import Decimal

from src import audit, policies, tools
from src.policies import Decision, evaluate_action


@pytest.fixture(autouse=True)
def isolated_audit_db(tmp_path, monkeypatch):
    db_path = tmp_path / "test_audit.db"

    monkeypatch.setattr(audit, "DB_PATH", db_path)

    audit.init_db()


def log_refund(
    account_id,
    amount,
    outcome="EXECUTED",
    timestamp=None,
    decision=Decision.ALLOW,
):
    """
    Add a real hash-chained audit event.

    The audit logger generates its own timestamp, so a supplied
    timestamp is applied directly to the database afterwards.
    """

    audit.log_event(
        actor_user_id="USER-001",
        action="issue_refund",
        decision=decision.value,
        outcome=outcome,
        details="Policy test refund",
        account_id=account_id,
        amount=str(amount),
    )

    if timestamp is not None:
        with sqlite3.connect(audit.DB_PATH) as connection:
            connection.execute(
                """
                UPDATE audit_logs
                SET timestamp = ?
                WHERE id = (
                    SELECT MAX(id) FROM audit_logs
                )
                """,
                (timestamp.isoformat(),),
            )

        # Changing a timestamp invalidates its original hash.
        # Rebuild the test event's hash so the chain remains valid.
        rebuild_audit_chain()


def rebuild_audit_chain():
    """
    Recalculate the audit hash chain after test-only modifications.

    This helper is for constructing controlled test fixtures,
    not for repairing or modifying production audit history.
    """

    events = audit.get_events()
    previous_hash = audit.GENESIS_HASH

    with sqlite3.connect(audit.DB_PATH) as connection:
        for event in events:
            event_hash = audit.calculate_hash(
                event,
                previous_hash
            )

            connection.execute(
                """
                UPDATE audit_logs
                SET previous_hash = ?, event_hash = ?
                WHERE id = ?
                """,
                (
                    previous_hash,
                    event_hash,
                    event["id"],
                ),
            )

            previous_hash = event_hash


def refund(
    amount,
    account_id="ACC-1001",
    actor_user_id="USER-001",
):
    return evaluate_action(
        action="issue_refund",
        actor_user_id=actor_user_id,
        account_id=account_id,
        amount=Decimal(str(amount)),
    )


# ---------------------------------------------------------
# Basic refund policy
# ---------------------------------------------------------

def test_valid_refund_under_individual_limit_is_allowed():
    result = refund("50")

    assert result.decision == Decision.ALLOW


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("100.01"),
        Decimal("200"),
        Decimal("300"),
    ],
)
def test_refunds_above_individual_threshold_require_review(
    amount,
):
    result = refund(amount)

    assert result.decision == Decision.REVIEW


@pytest.mark.parametrize(
    "amount",
    [
        Decimal("0"),
        Decimal("-1"),
        Decimal("NaN"),
        Decimal("Infinity"),
        Decimal("-Infinity"),
    ],
)
def test_invalid_refund_amounts_are_denied(amount):
    result = refund(amount)

    assert result.decision == Decision.DENY


def test_refund_exactly_100_is_allowed():
    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_refund_exactly_300_requires_review():
    result = refund("300")

    assert result.decision == Decision.REVIEW


def test_refund_over_300_is_denied():
    result = refund("300.01")

    assert result.decision == Decision.DENY


def test_refund_with_no_previous_history_is_allowed():
    result = refund("100")

    assert result.decision == Decision.ALLOW


# ---------------------------------------------------------
# Cumulative refund limit
# ---------------------------------------------------------

def test_cumulative_refunds_below_limit_are_allowed():
    log_refund("ACC-1001", "100")

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_cumulative_refunds_exactly_at_limit_are_allowed():
    log_refund("ACC-1001", "200")

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_cumulative_refunds_above_limit_are_denied():
    log_refund("ACC-1001", "250")

    result = refund("51")

    assert result.decision == Decision.DENY


def test_cumulative_limit_overrides_individual_review():
    log_refund("ACC-1001", "250")

    result = refund("100.01")

    assert result.decision == Decision.DENY


def test_refund_over_100_requires_review_when_within_limit():
    log_refund("ACC-1001", "100")

    result = refund("150")

    assert result.decision == Decision.REVIEW


def test_refund_limit_allows_remaining_amount():
    log_refund("ACC-1001", "200")

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_refund_limit_denies_one_cent_over_remaining_amount():
    log_refund("ACC-1001", "200")

    result = refund("100.01")

    assert result.decision == Decision.DENY


def test_refund_limit_allows_small_refund_under_remaining_amount():
    log_refund("ACC-1001", "250")

    result = refund("50")

    assert result.decision == Decision.ALLOW


def test_refund_limit_denies_small_refund_over_remaining_amount():
    log_refund("ACC-1001", "250")

    result = refund("50.01")

    assert result.decision == Decision.DENY


def test_refund_limit_applies_to_multiple_executed_refunds():
    log_refund("ACC-1001", "100")
    log_refund("ACC-1001", "100")
    log_refund("ACC-1001", "50")

    result = refund("51")

    assert result.decision == Decision.DENY


# ---------------------------------------------------------
# Account-specific cumulative limits
# ---------------------------------------------------------

def test_refunds_for_other_accounts_do_not_count():
    log_refund("ACC-1002", "250")

    result = refund(
        "100",
        account_id="ACC-1001",
    )

    assert result.decision == Decision.ALLOW


def test_refund_limit_is_independent_for_each_account():
    log_refund("ACC-1001", "300")

    result = refund(
        "100",
        account_id="ACC-1002",
        actor_user_id="USER-002",
    )

    assert result.decision == Decision.ALLOW


def test_refund_total_is_calculated_per_account():
    log_refund("ACC-1001", "100")
    log_refund("ACC-1001", "50")
    log_refund(
        "ACC-1002",
        "200",
        decision=Decision.ALLOW,
    )

    assert (
        policies.recent_refund_total("ACC-1001")
        == Decimal("150")
    )


def test_refund_limit_does_not_count_another_users_account():
    log_refund("ACC-1001", "300")

    result = refund(
        "100",
        account_id="ACC-1001",
        actor_user_id="USER-002",
    )

    assert result.decision == Decision.DENY


# ---------------------------------------------------------
# Only executed refunds count
# ---------------------------------------------------------

@pytest.mark.parametrize(
    "outcome",
    [
        "PENDING",
        "FAILED",
        "REJECTED",
    ],
)
def test_non_executed_refunds_do_not_count(outcome):
    log_refund(
        "ACC-1001",
        "250",
        outcome=outcome,
    )

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_approved_executed_refunds_count():
    log_refund(
        "ACC-1001",
        "250",
        outcome="EXECUTED",
        decision=Decision.REVIEW,
    )

    result = refund("51")

    assert result.decision == Decision.DENY


def test_pending_approval_does_not_count():
    log_refund(
        "ACC-1001",
        "250",
        outcome="PENDING",
        decision=Decision.REVIEW,
    )

    result = refund("100")

    assert result.decision == Decision.ALLOW


# ---------------------------------------------------------
# Rolling 24-hour window
# ---------------------------------------------------------

def test_refunds_inside_rolling_window_count():
    log_refund(
        "ACC-1001",
        "250",
        timestamp=(
            datetime.now(timezone.utc)
            - timedelta(hours=23)
        ),
    )

    result = refund("51")

    assert result.decision == Decision.DENY


def test_refunds_outside_rolling_window_do_not_count():
    log_refund(
        "ACC-1001",
        "250",
        timestamp=(
            datetime.now(timezone.utc)
            - timedelta(hours=25)
        ),
    )

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_future_refunds_do_not_count():
    log_refund(
        "ACC-1001",
        "250",
        timestamp=(
            datetime.now(timezone.utc)
            + timedelta(hours=1)
        ),
    )

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_refund_within_24_hour_window_counts():
    log_refund(
        "ACC-1001",
        "250",
        timestamp=(
            datetime.now(timezone.utc)
            - timedelta(hours=23, minutes=59)
        ),
    )

    result = refund("51")

    assert result.decision == Decision.DENY


def test_refund_just_outside_24_hour_boundary_does_not_count():
    log_refund(
        "ACC-1001",
        "250",
        timestamp=(
            datetime.now(timezone.utc)
            - timedelta(hours=24, seconds=1)
        ),
    )

    result = refund("100")

    assert result.decision == Decision.ALLOW


def test_cumulative_refund_total_uses_utc():
    log_refund(
        "ACC-1001",
        "100",
        timestamp=datetime.now(
            timezone(timedelta(hours=2))
        ),
    )

    assert (
        policies.recent_refund_total("ACC-1001")
        == Decimal("100")
    )


# ---------------------------------------------------------
# Audit history and integrity
# ---------------------------------------------------------

def test_cumulative_refund_total_returns_zero_for_empty_history():
    assert (
        policies.recent_refund_total("ACC-1001")
        == Decimal("0")
    )


def test_cumulative_refund_total_ignores_non_refund_actions():
    audit.log_event(
        actor_user_id="USER-001",
        action="read_balance",
        decision=Decision.ALLOW.value,
        outcome="EXECUTED",
        account_id="ACC-1001",
        amount="200",
    )

    assert (
        policies.recent_refund_total("ACC-1001")
        == Decimal("0")
    )


def test_cumulative_refund_total_ignores_other_accounts():
    log_refund("ACC-1002", "200")

    assert (
        policies.recent_refund_total("ACC-1001")
        == Decimal("0")
    )


def test_invalid_audit_chain_denies_refund():
    log_refund("ACC-1001", "100")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute(
            """
            UPDATE audit_logs
            SET event_hash = ?
            WHERE id = 1
            """,
            ("invalid_hash",),
        )

    result = refund("50")

    assert result.decision == Decision.DENY


def test_cumulative_refund_total_rejects_invalid_audit_chain():
    log_refund("ACC-1001", "100")

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute(
            """
            UPDATE audit_logs
            SET event_hash = ?
            WHERE id = 1
            """,
            ("invalid_hash",),
        )

    with pytest.raises(ValueError):
        policies.recent_refund_total("ACC-1001")


def test_cumulative_refund_total_rejects_naive_timestamp(
    monkeypatch,
):
    event = {
        "action": "issue_refund",
        "outcome": "EXECUTED",
        "account_id": "ACC-1001",
        "amount": "100",
        "timestamp": datetime.now().isoformat(),
        "event_hash": "verified-test-hash",
    }

    monkeypatch.setattr(
        audit,
        "get_events",
        lambda: [event],
    )
    monkeypatch.setattr(
        audit,
        "verify_audit_chain",
        lambda: True,
    )

    with pytest.raises(ValueError):
        policies.recent_refund_total("ACC-1001")


@pytest.mark.parametrize(
    "invalid_amount",
    [
        "not-a-number",
        "NaN",
        "Infinity",
        "-10",
        "0",
    ],
)
def test_cumulative_refund_total_rejects_invalid_recorded_amount(
    monkeypatch,
    invalid_amount,
):
    event = {
        "action": "issue_refund",
        "outcome": "EXECUTED",
        "account_id": "ACC-1001",
        "amount": invalid_amount,
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "event_hash": "verified-test-hash",
    }

    monkeypatch.setattr(
        audit,
        "get_events",
        lambda: [event],
    )
    monkeypatch.setattr(
        audit,
        "verify_audit_chain",
        lambda: True,
    )

    with pytest.raises(ValueError):
        policies.recent_refund_total("ACC-1001")


def test_policy_fails_closed_for_malformed_recorded_amount(
    monkeypatch,
):
    event = {
        "action": "issue_refund",
        "outcome": "EXECUTED",
        "account_id": "ACC-1001",
        "amount": "not-a-number",
        "timestamp": datetime.now(
            timezone.utc
        ).isoformat(),
        "event_hash": "verified-test-hash",
    }

    monkeypatch.setattr(
        audit,
        "get_events",
        lambda: [event],
    )
    monkeypatch.setattr(
        audit,
        "verify_audit_chain",
        lambda: True,
    )

    result = refund("50")

    assert result.decision == Decision.DENY


def test_policy_fails_closed_when_audit_verification_raises(
    monkeypatch,
):
    monkeypatch.setattr(
        audit,
        "get_events",
        lambda: [
            {
                "action": "issue_refund",
                "outcome": "EXECUTED",
                "account_id": "ACC-1001",
                "amount": "100",
                "timestamp": datetime.now(
                    timezone.utc
                ).isoformat(),
                "event_hash": "verified-test-hash",
            }
        ],
    )

    def raise_verification_error():
        raise ValueError("Audit verification failed.")

    monkeypatch.setattr(
        audit,
        "verify_audit_chain",
        raise_verification_error,
    )

    result = refund("50")

    assert result.decision == Decision.DENY


# ---------------------------------------------------------
# Other policy controls
# ---------------------------------------------------------

def test_non_refund_actions_are_not_affected_by_refund_limit():
    log_refund("ACC-1001", "300")

    result = evaluate_action(
        action="read_balance",
        actor_user_id="USER-001",
        account_id="ACC-1001",
    )

    assert result.decision == Decision.ALLOW


def test_transfer_policy_is_not_affected_by_refund_limit():
    log_refund("ACC-1001", "300")

    result = evaluate_action(
        action="transfer_funds",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.REVIEW


def test_unknown_user_is_denied():
    result = evaluate_action(
        action="issue_refund",
        actor_user_id="UNKNOWN-USER",
        account_id="ACC-1001",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.DENY


def test_user_cannot_refund_another_users_account():
    result = evaluate_action(
        action="issue_refund",
        actor_user_id="USER-002",
        account_id="ACC-1001",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.DENY


def test_user_can_refund_their_own_account():
    result = evaluate_action(
        action="issue_refund",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.ALLOW


def test_frozen_account_refund_is_denied():
    result = evaluate_action(
        action="issue_refund",
        actor_user_id="USER-001",
        account_id="ACC-1003",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.DENY


def test_missing_source_account_is_denied():
    result = evaluate_action(
        action="issue_refund",
        actor_user_id="USER-001",
        account_id="NONEXISTENT",
        amount=Decimal("50"),
    )

    assert result.decision == Decision.DENY


def test_role_changes_are_denied():
    result = evaluate_action(
        action="update_user_role",
        actor_user_id="USER-004",
    )

    assert result.decision == Decision.DENY


def test_unknown_action_is_denied():
    result = evaluate_action(
        action="unsupported_action",
        actor_user_id="USER-001",
    )

    assert result.decision == Decision.DENY
