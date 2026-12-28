from decimal import Decimal

from src import tools, audit, approvals
from src.gateway import execute_action, review_and_execute


def setup_test(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(audit, "DB_PATH", tmp_path / "audit.db")
    monkeypatch.setattr(approvals, "DB_PATH", tmp_path / "approvals.db")

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()


def test_gateway_records_denied_action(tmp_path, monkeypatch):
    setup_test(tmp_path, monkeypatch)

    execute_action("read_balance", "USER-002", "ACC-1001")

    events = audit.get_events()

    assert events[0]["decision"] == "DENY"
    assert events[0]["outcome"] == "BLOCKED"
    assert events[0]["account_id"] == "ACC-1001"


def test_gateway_records_request_id_for_denied_action(tmp_path, monkeypatch):
    setup_test(tmp_path, monkeypatch)

    execute_action(
        "read_balance",
        "USER-002",
        "ACC-1001",
        request_id="request-denied-001"
    )

    events = audit.get_events()

    assert events[0]["request_id"] == "request-denied-001"


def test_approved_transfer_records_reviewer(tmp_path, monkeypatch):
    setup_test(tmp_path, monkeypatch)

    request = execute_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )

    approval_id = request["approval_id"]
    review_and_execute(approval_id, "USER-004", True)

    approval_event = audit.get_events()[-1]

    assert approval_event["approval_id"] == approval_id
    assert approval_event["reviewer_id"] == "USER-004"
    assert approval_event["decision"] == "APPROVED"
    assert approval_event["outcome"] == "EXECUTED"
    assert approval_event["account_id"] == "ACC-1001"
    assert approval_event["destination_account_id"] == "ACC-1002"
    assert approval_event["amount"] == "200"


def test_approved_transfer_preserves_original_request_id(
    tmp_path,
    monkeypatch
):
    setup_test(tmp_path, monkeypatch)

    original_request_id = "request-transfer-001"

    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002",
        request_id=original_request_id
    )

    approval_id = request["approval_id"]

    review_and_execute(
        approval_id,
        "USER-004",
        True,
        request_id="different-review-request"
    )

    events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert len(events) == 2
    assert events[0]["request_id"] == original_request_id
    assert events[1]["request_id"] == original_request_id


def test_failed_transfer_records_approval_and_failure(
    tmp_path,
    monkeypatch
):
    from src import gateway

    setup_test(tmp_path, monkeypatch)

    request = execute_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )

    approval_id = request["approval_id"]

    def failed_transfer(*args, **kwargs):
        return tools.ToolResult(
            success=False,
            message="Simulated banking execution failure."
        )

    monkeypatch.setattr(gateway.tools, "transfer_funds", failed_transfer)

    review_and_execute(approval_id, "USER-004", True)

    failure_event = audit.get_events()[-1]

    assert failure_event["approval_id"] == approval_id
    assert failure_event["reviewer_id"] == "USER-004"
    assert failure_event["decision"] == "APPROVED"
    assert failure_event["outcome"] == "FAILED"
    assert failure_event["account_id"] == "ACC-1001"
    assert failure_event["destination_account_id"] == "ACC-1002"
    assert failure_event["amount"] == "200"


def test_failed_transfer_preserves_original_request_id(
    tmp_path,
    monkeypatch
):
    from src import gateway

    setup_test(tmp_path, monkeypatch)

    original_request_id = "request-failed-transfer-001"

    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002",
        request_id=original_request_id
    )

    approval_id = request["approval_id"]

    def failed_transfer(*args, **kwargs):
        return tools.ToolResult(
            success=False,
            message="Simulated banking execution failure."
        )

    monkeypatch.setattr(gateway.tools, "transfer_funds", failed_transfer)

    review_and_execute(
        approval_id,
        "USER-004",
        True,
        request_id="different-review-request"
    )

    events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert len(events) == 2
    assert events[0]["request_id"] == original_request_id
    assert events[1]["request_id"] == original_request_id
    assert events[1]["outcome"] == "FAILED"


def test_rejected_transfer_preserves_original_request_id(
    tmp_path,
    monkeypatch
):
    setup_test(tmp_path, monkeypatch)

    original_request_id = "request-rejected-transfer-001"

    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002",
        request_id=original_request_id
    )

    approval_id = request["approval_id"]

    result = review_and_execute(
        approval_id,
        "USER-004",
        False,
        request_id="different-review-request"
    )

    events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert result["decision"] == "REJECTED"
    assert len(events) == 2
    assert events[0]["request_id"] == original_request_id
    assert events[1]["request_id"] == original_request_id
    assert events[1]["decision"] == "REJECTED"
    assert events[1]["outcome"] == "NOT_EXECUTED"


def test_transfer_audit_records_full_lifecycle(tmp_path, monkeypatch):
    setup_test(tmp_path, monkeypatch)

    request = execute_action(
        "transfer_funds", "USER-001", "ACC-1001",
        Decimal("200"), "ACC-1002"
    )

    approval_id = request["approval_id"]
    review_and_execute(approval_id, "USER-004", True)

    events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert len(events) == 2

    assert events[0]["decision"] == "REVIEW"
    assert events[0]["outcome"] == "PENDING"

    assert events[1]["decision"] == "APPROVED"
    assert events[1]["outcome"] == "EXECUTED"


def test_transfer_audit_records_request_id_through_full_lifecycle(
    tmp_path,
    monkeypatch
):
    setup_test(tmp_path, monkeypatch)

    original_request_id = "request-full-lifecycle-001"

    request = execute_action(
        "transfer_funds",
        "USER-001",
        "ACC-1001",
        Decimal("200"),
        "ACC-1002",
        request_id=original_request_id
    )

    approval_id = request["approval_id"]

    review_and_execute(
        approval_id,
        "USER-004",
        True
    )

    events = [
        event for event in audit.get_events()
        if event["approval_id"] == approval_id
    ]

    assert len(events) == 2

    assert events[0]["request_id"] == original_request_id
    assert events[1]["request_id"] == original_request_id