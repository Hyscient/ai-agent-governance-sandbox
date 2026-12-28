
import sqlite3
from decimal import Decimal

import pytest

from src import approvals, audit, gateway, reconciliation, tools
from src.access import GATEWAY_TOKEN


@pytest.fixture(autouse=True)
def isolated_databases(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")
    monkeypatch.setattr(approvals, "DB_PATH", tmp_path / "approvals.db")

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()
    approvals.init_db()


def get_balance(account_id):
    with sqlite3.connect(tools.DB_PATH) as connection:
        row = connection.execute(
            "SELECT balance FROM accounts WHERE account_id = ?",
            (account_id,)
        ).fetchone()

    return Decimal(row[0])


def get_execution_count():
    with sqlite3.connect(tools.DB_PATH) as connection:
        return connection.execute(
            "SELECT COUNT(*) FROM financial_executions"
        ).fetchone()[0]


def get_audit_events():
    return audit.get_events()


def create_executed_refund(request_id="refund-recovery-001"):
    result = tools.issue_refund(
        tools.RefundRequest(
            actor_user_id="USER-001",
            account_id="ACC-1001",
            amount=Decimal("100.00"),
            request_id=request_id
        ),
        GATEWAY_TOKEN
    )

    assert result.success

    return result


def create_approved_transfer(
    request_id="transfer-recovery-001",
    amount="200.00"
):
    approval_id = approvals.request_approval(
        action="transfer_funds",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal(amount),
        destination_account_id="ACC-1002",
        request_id=request_id
    )

    assert approvals.review_approval(
        approval_id,
        "USER-004",
        True
    )

    return approval_id


def execute_approved_transfer(
    approval_id,
    request_id="transfer-recovery-001",
    amount="200.00"
):
    return tools.transfer_funds(
        tools.TransferRequest(
            actor_user_id="USER-001",
            source_account_id="ACC-1001",
            destination_account_id="ACC-1002",
            amount=Decimal(amount),
            request_id=request_id,
            approval_id=approval_id
        ),
        GATEWAY_TOKEN
    )


def test_approved_pending_transfer_without_execution_is_unresolved():
    approval_id = create_approved_transfer(
        request_id="transfer-approved-not-executed-001"
    )

    approval_before = approvals.get_approval(approval_id)

    assert approval_before["status"] == "APPROVED"
    assert approval_before["execution_status"] == "PENDING"

    original_source_balance = get_balance("ACC-1001")
    original_destination_balance = get_balance("ACC-1002")

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED_WITH_UNRESOLVED"
    assert report["financial_executions_checked"] == 0
    assert report["approved_pending_approvals_checked"] == 1
    assert report["recovered"] == []
    assert len(report["unresolved"]) == 1

    unresolved = report["unresolved"][0]

    assert unresolved["approval_id"] == approval_id
    assert unresolved["request_id"] == "transfer-approved-not-executed-001"
    assert "no matching durable financial execution record" in (
        unresolved["reason"].lower()
    )

    assert approvals.get_approval(
        approval_id
    )["execution_status"] == "PENDING"

    assert get_execution_count() == 0
    assert get_balance("ACC-1001") == original_source_balance
    assert get_balance("ACC-1002") == original_destination_balance
    assert get_audit_events() == []


def test_unapproved_pending_transfer_is_not_reported_as_approved_gap():
    approval_id = approvals.request_approval(
        action="transfer_funds",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("200.00"),
        destination_account_id="ACC-1002",
        request_id="transfer-not-yet-approved-001"
    )

    approval = approvals.get_approval(approval_id)

    assert approval["status"] == "PENDING"
    assert approval["execution_status"] == "PENDING"

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED"
    assert report["approved_pending_approvals_checked"] == 0
    assert report["unresolved"] == []
    assert report["recovered"] == []
    assert get_execution_count() == 0
    assert get_audit_events() == []


def test_refund_missing_audit_event_is_recovered():
    create_executed_refund()

    original_balance = get_balance("ACC-1001")
    original_execution_count = get_execution_count()

    assert len(get_audit_events()) == 0

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED"
    assert len(report["recovered"]) == 1
    assert report["unresolved"] == []

    assert get_balance("ACC-1001") == original_balance
    assert get_execution_count() == original_execution_count

    events = get_audit_events()

    assert len(events) == 1
    assert events[0]["action"] == "RECONCILIATION_RECOVERY"
    assert events[0]["outcome"] == "AUDIT_EVIDENCE_RESTORED"
    assert events[0]["event_hash"]


def test_approved_transfer_missing_audit_and_status_is_recovered():
    approval_id = create_approved_transfer()

    execution_result = execute_approved_transfer(approval_id)

    assert execution_result.success

    approval_before = approvals.get_approval(approval_id)

    assert approval_before["status"] == "APPROVED"
    assert approval_before["execution_status"] == "PENDING"

    original_source_balance = get_balance("ACC-1001")
    original_destination_balance = get_balance("ACC-1002")

    assert len(get_audit_events()) == 0

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED"
    assert len(report["recovered"]) == 1
    assert report["unresolved"] == []

    approval_after = approvals.get_approval(approval_id)

    assert approval_after["status"] == "APPROVED"
    assert approval_after["execution_status"] == "EXECUTED"

    assert get_balance("ACC-1001") == original_source_balance
    assert get_balance("ACC-1002") == original_destination_balance
    assert get_execution_count() == 1

    events = get_audit_events()

    assert len(events) == 1
    assert events[0]["action"] == "RECONCILIATION_RECOVERY"


def test_reconciliation_recovers_gateway_post_commit_exception(
    monkeypatch
):
    request_id = "gateway-post-commit-crash-001"
    amount = Decimal("200.00")

    # Use the actual gateway to create the approval request and its
    # original REVIEW/PENDING audit event.
    review_result = gateway.execute_action(
        action="transfer_funds",
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=amount,
        destination_account_id="ACC-1002",
        request_id=request_id
    )

    assert review_result["decision"] == "REVIEW"
    approval_id = review_result["approval_id"]

    original_source_balance = get_balance("ACC-1001")
    original_destination_balance = get_balance("ACC-1002")

    original_transfer = gateway.tools.transfer_funds
    execution_calls = []

    def commit_then_raise(request, token):
        execution_calls.append(request.request_id)

        # The real financial operation commits the balance changes
        # and durable execution record.
        result = original_transfer(request, token)

        assert result.success

        # Simulate a failure after the financial commit but before
        # the gateway receives the successful result.
        raise RuntimeError("Simulated post-commit gateway interruption.")

    monkeypatch.setattr(
        gateway.tools,
        "transfer_funds",
        commit_then_raise
    )

    gateway_result = gateway.review_and_execute(
        approval_id=approval_id,
        reviewer_id="USER-004",
        approved=True
    )

    # The gateway must not claim that the transaction failed or
    # attempt an automatic retry.
    assert gateway_result["decision"] == "APPROVED"
    assert gateway_result["success"] is None
    assert gateway_result["execution_status"] == "UNRESOLVED"

    approval_after_exception = approvals.get_approval(approval_id)

    assert approval_after_exception["status"] == "APPROVED"
    assert approval_after_exception["execution_status"] == "PENDING"

    # The financial operation committed exactly once.
    assert execution_calls == [request_id]
    assert get_execution_count() == 1

    committed_source_balance = get_balance("ACC-1001")
    committed_destination_balance = get_balance("ACC-1002")

    assert committed_source_balance == (
        original_source_balance - amount
    )
    assert committed_destination_balance == (
        original_destination_balance + amount
    )

    # The gateway must not have written a false FAILED event.
    events_before_reconciliation = get_audit_events()

    assert len(events_before_reconciliation) == 1
    assert events_before_reconciliation[0]["action"] == "transfer_funds"
    assert events_before_reconciliation[0]["outcome"] == "PENDING"

    # Reconciliation should use the durable execution record to
    # restore approval status and missing audit evidence.
    first_report = reconciliation.reconcile_executions()

    assert first_report["status"] == "COMPLETED"
    assert len(first_report["recovered"]) == 1
    assert first_report["unresolved"] == []

    recovered_approval = approvals.get_approval(approval_id)

    assert recovered_approval["status"] == "APPROVED"
    assert recovered_approval["execution_status"] == "EXECUTED"

    events_after_reconciliation = get_audit_events()

    assert len(events_after_reconciliation) == 2
    assert events_after_reconciliation[0]["action"] == "transfer_funds"
    assert events_after_reconciliation[0]["outcome"] == "PENDING"
    assert events_after_reconciliation[1]["action"] == (
        "RECONCILIATION_RECOVERY"
    )
    assert events_after_reconciliation[1]["outcome"] == (
        "AUDIT_EVIDENCE_RESTORED"
    )

    # A second reconciliation must be idempotent. It must not call
    # the financial tool again or change either account balance.
    second_report = reconciliation.reconcile_executions()

    assert second_report["status"] == "COMPLETED"
    assert len(second_report["recovered"]) == 1
    assert second_report["recovered"][0]["created"] is False
    assert second_report["unresolved"] == []

    assert execution_calls == [request_id]
    assert get_execution_count() == 1
    assert get_balance("ACC-1001") == committed_source_balance
    assert get_balance("ACC-1002") == committed_destination_balance
    assert len(get_audit_events()) == 2


def test_reconciliation_after_approval_update_before_audit():
    approval_id = create_approved_transfer()

    execution_result = execute_approved_transfer(approval_id)

    assert execution_result.success

    assert approvals.update_execution_status(
        approval_id,
        "EXECUTED"
    )

    original_source_balance = get_balance("ACC-1001")
    original_destination_balance = get_balance("ACC-1002")

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED"
    assert len(report["recovered"]) == 1

    assert approvals.get_approval(
        approval_id
    )["execution_status"] == "EXECUTED"

    assert get_balance("ACC-1001") == original_source_balance
    assert get_balance("ACC-1002") == original_destination_balance
    assert get_execution_count() == 1

    assert len(get_audit_events()) == 1


def test_reconciliation_is_idempotent():
    create_executed_refund("refund-idempotency-001")

    first_report = reconciliation.reconcile_executions()

    assert len(first_report["recovered"]) == 1
    assert first_report["recovered"][0]["created"] is True

    original_balance = get_balance("ACC-1001")
    original_execution_count = get_execution_count()
    original_event_count = len(get_audit_events())

    second_report = reconciliation.reconcile_executions()

    assert second_report["status"] == "COMPLETED"
    assert len(second_report["recovered"]) == 1
    assert second_report["recovered"][0]["created"] is False

    assert get_balance("ACC-1001") == original_balance
    assert get_execution_count() == original_execution_count
    assert len(get_audit_events()) == original_event_count


def test_recovery_can_be_retried_after_interruption_during_audit_logging(
    monkeypatch
):
    approval_id = create_approved_transfer(
        request_id="transfer-crash-001"
    )

    result = execute_approved_transfer(
        approval_id,
        request_id="transfer-crash-001"
    )

    assert result.success

    original_source_balance = get_balance("ACC-1001")
    original_destination_balance = get_balance("ACC-1002")

    original_logger = audit.log_reconciliation_event_once

    class SimulatedCrash(BaseException):
        pass

    def crash_during_audit_logging(**kwargs):
        raise SimulatedCrash("Simulated interruption before audit commit.")

    monkeypatch.setattr(
        audit,
        "log_reconciliation_event_once",
        crash_during_audit_logging
    )

    with pytest.raises(SimulatedCrash):
        reconciliation.reconcile_executions()

    assert get_execution_count() == 1
    assert get_balance("ACC-1001") == original_source_balance
    assert get_balance("ACC-1002") == original_destination_balance

    assert approvals.get_approval(
        approval_id
    )["execution_status"] == "EXECUTED"

    monkeypatch.setattr(
        audit,
        "log_reconciliation_event_once",
        original_logger
    )

    retry_report = reconciliation.reconcile_executions()

    assert retry_report["status"] == "COMPLETED"
    assert len(retry_report["recovered"]) == 1

    assert get_execution_count() == 1
    assert get_balance("ACC-1001") == original_source_balance
    assert get_balance("ACC-1002") == original_destination_balance

    assert len(get_audit_events()) == 1


def test_invalid_audit_chain_blocks_reconciliation():
    create_executed_refund("refund-tampering-001")

    audit.log_event(
        actor_user_id="USER-001",
        action="read_balance",
        decision="ALLOW",
        outcome="EXECUTED",
        details="Integrity test event"
    )

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET details = ?
            WHERE action = ?
        """, (
            "Tampered event",
            "read_balance"
        ))

    original_balance = get_balance("ACC-1001")
    original_execution_count = get_execution_count()
    original_event_count = len(get_audit_events())

    report = reconciliation.reconcile_executions()

    assert report["status"] == "BLOCKED"
    assert report["recovered"] == []
    assert report["errors"]

    assert get_balance("ACC-1001") == original_balance
    assert get_execution_count() == original_execution_count
    assert len(get_audit_events()) == original_event_count


def test_mismatched_execution_fingerprint_is_unresolved():
    create_executed_refund("refund-fingerprint-001")

    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            UPDATE financial_executions
            SET parameter_fingerprint = ?
            WHERE request_id = ?
        """, (
            "invalid-fingerprint",
            "refund-fingerprint-001"
        ))

    original_balance = get_balance("ACC-1001")

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED_WITH_UNRESOLVED"
    assert report["recovered"] == []
    assert len(report["unresolved"]) == 1

    assert "fingerprint" in report["unresolved"][0]["reason"].lower()

    assert get_balance("ACC-1001") == original_balance
    assert len(get_audit_events()) == 0


def test_conflicting_financial_audit_event_is_not_automatically_repaired():
    create_executed_refund("refund-conflict-001")

    audit.log_event(
        actor_user_id="USER-001",
        action="transfer_funds",
        decision="APPROVED",
        outcome="EXECUTED",
        details="Conflicting financial event",
        approval_id=None,
        account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount="100.00",
        request_id="refund-conflict-001"
    )

    original_balance = get_balance("ACC-1001")
    original_event_count = len(get_audit_events())

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED_WITH_UNRESOLVED"
    assert report["recovered"] == []
    assert len(report["unresolved"]) == 1

    assert get_balance("ACC-1001") == original_balance
    assert len(get_audit_events()) == original_event_count


def test_legacy_backfilled_refund_is_not_automatically_recovered():
    request_id = "legacy-refund:historical-001"

    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            INSERT INTO refund_ledger (
                refund_id,
                account_id,
                actor_user_id,
                amount,
                executed_at,
                request_id,
                source_event_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            "legacy-refund-id-001",
            "ACC-1001",
            "USER-001",
            "50.00",
            "2026-01-01T10:00:00+00:00",
            request_id,
            1
        ))

        connection.execute("""
            INSERT INTO financial_executions (
                execution_id,
                request_id,
                approval_id,
                action,
                actor_user_id,
                account_id,
                destination_account_id,
                amount,
                executed_at,
                status,
                parameter_fingerprint,
                result_json
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            "legacy-execution-001",
            request_id,
            None,
            "issue_refund",
            "USER-001",
            "ACC-1001",
            None,
            "50.00",
            "2026-01-01T10:00:00+00:00",
            "EXECUTED",
            tools._execution_fingerprint(
                action="issue_refund",
                request_id=request_id,
                actor_user_id="USER-001",
                account_id="ACC-1001",
                destination_account_id=None,
                amount=Decimal("50.00")
            ),
            None
        ))

    report = reconciliation.reconcile_executions()

    assert report["status"] == "COMPLETED_WITH_UNRESOLVED"
    assert report["recovered"] == []
    assert len(report["unresolved"]) == 1
    assert "legacy" in report["unresolved"][0]["reason"].lower()

    assert len(get_audit_events()) == 0
