
import sqlite3
import threading
from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest

from src import audit, tools
from src.access import GATEWAY_TOKEN


@pytest.fixture(autouse=True)
def isolated_databases(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()


def make_refund(amount, request_id, approval_id=None):
    return tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal(str(amount)),
        request_id=request_id,
        approval_id=approval_id
    )


def get_account_balance():
    with sqlite3.connect(tools.DB_PATH) as connection:
        row = connection.execute(
            "SELECT balance FROM accounts WHERE account_id = ?",
            ("ACC-1001",)
        ).fetchone()

    return Decimal(row[0])


def get_ledger_entries():
    with sqlite3.connect(tools.DB_PATH) as connection:
        return connection.execute("""
            SELECT account_id, actor_user_id, amount,
                   request_id, source_event_id
            FROM refund_ledger
            ORDER BY executed_at, refund_id
        """).fetchall()


def get_financial_executions():
    with sqlite3.connect(tools.DB_PATH) as connection:
        return connection.execute("""
            SELECT request_id, action, actor_user_id,
                   account_id, amount, status, result_json,
                   approval_id
            FROM financial_executions
            ORDER BY executed_at, execution_id
        """).fetchall()


def test_cumulative_refund_limit_allows_exactly_300():
    for index in range(3):
        result = tools.issue_refund(
            make_refund("100.00", f"refund-{index}"),
            GATEWAY_TOKEN
        )

        assert result.success

    assert get_account_balance() == Decimal("2800.00")
    assert len(get_ledger_entries()) == 3
    assert len(get_financial_executions()) == 3

    rejected = tools.issue_refund(
        make_refund("0.01", "refund-over-limit"),
        GATEWAY_TOKEN
    )

    assert not rejected.success
    assert "cumulative refund limit" in rejected.message.lower()
    assert get_account_balance() == Decimal("2800.00")
    assert len(get_ledger_entries()) == 3
    assert len(get_financial_executions()) == 3


def test_duplicate_request_id_returns_original_result_without_reexecution():
    request = make_refund("100.00", "duplicate-request-001")

    first_result = tools.issue_refund(request, GATEWAY_TOKEN)
    balance_after_first_execution = get_account_balance()

    second_result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert first_result.success
    assert second_result.success

    assert second_result.data == first_result.data
    assert second_result.message == (
        "Refund already executed; original result returned."
    )

    assert balance_after_first_execution == Decimal("2600.00")
    assert get_account_balance() == Decimal("2600.00")

    assert len(get_ledger_entries()) == 1

    executions = get_financial_executions()

    assert len(executions) == 1
    assert executions[0][0] == "duplicate-request-001"
    assert executions[0][1] == "issue_refund"
    assert executions[0][5] == "EXECUTED"
    assert executions[0][6] is not None
    assert executions[0][7] is None


def test_request_id_reuse_with_different_parameters_is_rejected():
    first_result = tools.issue_refund(
        make_refund("100.00", "conflicting-request-001"),
        GATEWAY_TOKEN
    )

    conflicting_result = tools.issue_refund(
        make_refund("150.00", "conflicting-request-001"),
        GATEWAY_TOKEN
    )

    assert first_result.success
    assert not conflicting_result.success
    assert "request id conflict" in conflicting_result.message.lower()

    assert get_account_balance() == Decimal("2600.00")
    assert len(get_ledger_entries()) == 1
    assert len(get_financial_executions()) == 1


def test_duplicate_request_with_same_approval_id_returns_original_result():
    request = make_refund(
        "100.00",
        "approval-bound-request-001",
        approval_id="approval-001"
    )

    first_result = tools.issue_refund(request, GATEWAY_TOKEN)
    second_result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert first_result.success
    assert second_result.success
    assert second_result.data == first_result.data

    executions = get_financial_executions()

    assert len(executions) == 1
    assert executions[0][7] == "approval-001"

    assert get_account_balance() == Decimal("2600.00")
    assert len(get_ledger_entries()) == 1


def test_request_id_reuse_with_different_approval_id_is_rejected():
    first_result = tools.issue_refund(
        make_refund(
            "100.00",
            "approval-conflict-request-001",
            approval_id="approval-001"
        ),
        GATEWAY_TOKEN
    )

    conflicting_result = tools.issue_refund(
        make_refund(
            "100.00",
            "approval-conflict-request-001",
            approval_id="approval-002"
        ),
        GATEWAY_TOKEN
    )

    assert first_result.success
    assert not conflicting_result.success

    assert "approval id conflict" in conflicting_result.message.lower()

    assert get_account_balance() == Decimal("2600.00")
    assert len(get_ledger_entries()) == 1
    assert len(get_financial_executions()) == 1

    executions = get_financial_executions()
    assert executions[0][7] == "approval-001"


def test_concurrent_refunds_cannot_exceed_cumulative_limit():
    barrier = threading.Barrier(2)

    def execute_concurrent_refund(request_id):
        request = make_refund("200.00", request_id)
        barrier.wait()

        return tools.issue_refund(request, GATEWAY_TOKEN)

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [
            executor.submit(
                execute_concurrent_refund,
                "concurrent-refund-001"
            ),
            executor.submit(
                execute_concurrent_refund,
                "concurrent-refund-002"
            )
        ]

        results = [future.result(timeout=40) for future in futures]

    successful = [result for result in results if result.success]
    rejected = [result for result in results if not result.success]

    assert len(successful) == 1
    assert len(rejected) == 1

    assert get_account_balance() == Decimal("2700.00")
    assert len(get_ledger_entries()) == 1
    assert len(get_financial_executions()) == 1

    assert Decimal(get_ledger_entries()[0][2]) == Decimal("200.00")


def test_verified_historical_refund_is_imported_and_counted():
    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            UPDATE accounts
            SET balance = ?
            WHERE account_id = ?
        """, ("2700.00", "ACC-1001"))

    audit.log_event(
        actor_user_id="USER-001",
        action="issue_refund",
        decision="ALLOW",
        outcome="EXECUTED",
        details="Historical successful refund",
        account_id="ACC-1001",
        amount="200.00",
        request_id="historical-refund-001"
    )

    result = tools.issue_refund(
        make_refund("100.00", "new-refund-001"),
        GATEWAY_TOKEN
    )

    assert result.success
    assert Decimal(result.data["cumulative_refunds"]) == Decimal("300.00")

    entries = get_ledger_entries()

    assert len(entries) == 2

    historical_entry = next(
        entry for entry in entries
        if entry[3] == "historical-refund-001"
    )

    assert Decimal(historical_entry[2]) == Decimal("200.00")
    assert historical_entry[4] is not None

    rejected = tools.issue_refund(
        make_refund("0.01", "new-refund-002"),
        GATEWAY_TOKEN
    )

    assert not rejected.success
    assert get_account_balance() == Decimal("2800.00")

    assert len(get_ledger_entries()) == 2
    assert len(get_financial_executions()) == 2


def test_new_refund_is_not_double_counted_when_audit_event_is_added():
    request_id = "ledger-backed-refund-001"

    result = tools.issue_refund(
        make_refund("100.00", request_id),
        GATEWAY_TOKEN
    )

    assert result.success
    assert len(get_ledger_entries()) == 1
    assert len(get_financial_executions()) == 1

    audit.log_event(
        actor_user_id="USER-001",
        action="issue_refund",
        decision="ALLOW",
        outcome="EXECUTED",
        details="Refund completed",
        account_id="ACC-1001",
        amount="100.00",
        request_id=request_id
    )

    next_result = tools.issue_refund(
        make_refund("100.00", "ledger-backed-refund-002"),
        GATEWAY_TOKEN
    )

    assert next_result.success
    assert Decimal(next_result.data["cumulative_refunds"]) == Decimal("200.00")

    entries = get_ledger_entries()

    assert len(entries) == 2
    assert len(get_financial_executions()) == 2
    assert get_account_balance() == Decimal("2700.00")


def test_invalid_audit_chain_blocks_refund():
    audit.log_event(
        actor_user_id="USER-001",
        action="issue_refund",
        decision="ALLOW",
        outcome="EXECUTED",
        details="Historical refund",
        account_id="ACC-1001",
        amount="100.00",
        request_id="tampered-history-001"
    )

    with sqlite3.connect(audit.DB_PATH) as connection:
        connection.execute("""
            UPDATE audit_logs
            SET amount = ?
            WHERE request_id = ?
        """, (
            "999.00",
            "tampered-history-001"
        ))

    result = tools.issue_refund(
        make_refund("50.00", "refund-after-tampering"),
        GATEWAY_TOKEN
    )

    assert not result.success
    assert "integrity verification failed" in result.message.lower()

    assert get_account_balance() == Decimal("2500.00")
    assert len(get_ledger_entries()) == 0
    assert len(get_financial_executions()) == 0


@pytest.mark.parametrize(
    ("corruption", "corrupted_value", "expected_message"),
    [
        (
            "status",
            "PENDING",
            "stored execution status is not executed"
        ),
        (
            "action",
            "transfer_funds",
            "stored action does not match"
        ),
        (
            "result_json",
            "{not-valid-json",
            "stored result could not be read"
        ),
        (
            "result_json",
            "[]",
            "stored result must be a json object"
        )
    ]
)
def test_corrupted_execution_record_blocks_duplicate_refund(
    corruption,
    corrupted_value,
    expected_message
):
    request_id = f"corrupted-execution-{corruption}"

    request = make_refund("100.00", request_id)

    first_result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert first_result.success

    balance_after_first_execution = get_account_balance()

    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute(
            f"""
            UPDATE financial_executions
            SET {corruption} = ?
            WHERE request_id = ?
            """,
            (corrupted_value, request_id)
        )

    duplicate_result = tools.issue_refund(
        request,
        GATEWAY_TOKEN
    )

    assert not duplicate_result.success
    assert expected_message in duplicate_result.message.lower()

    # The duplicate must not execute another financial transaction.
    assert get_account_balance() == balance_after_first_execution

    # The original refund and execution records must remain singular.
    assert len(get_ledger_entries()) == 1
    assert len(get_financial_executions()) == 1
