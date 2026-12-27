
from decimal import Decimal

from src import agent, audit, approvals, gateway, tools

def test_agent_forwards_request_to_gateway(monkeypatch):
    received = {}

    def fake_execute_action(**kwargs):
        received.update(kwargs)
        return {"decision": "ALLOW"}

    monkeypatch.setattr(agent, "execute_action", fake_execute_action)

    result = agent.handle_request(
        actor_user_id="USER-001",
        action="read_balance",
        account_id="ACC-1001"
    )

    assert result["decision"] == "ALLOW"
    assert received["actor_user_id"] == "USER-001"
    assert received["action"] == "read_balance"
    assert received["account_id"] == "ACC-1001"


def test_agent_forwards_transaction_amount(monkeypatch):
    received = {}

    def fake_execute_action(**kwargs):
        received.update(kwargs)
        return {"decision": "REVIEW"}

    monkeypatch.setattr(agent, "execute_action", fake_execute_action)

    agent.handle_request(
        actor_user_id="USER-001",
        action="issue_refund",
        account_id="ACC-1001",
        amount=Decimal("250")
    )

    assert received["amount"] == Decimal("250")


def test_agent_rejects_unsupported_action(monkeypatch):
    def gateway_should_not_run(**kwargs):
        raise AssertionError("Gateway should not be called.")

    monkeypatch.setattr(
        agent, "execute_action", gateway_should_not_run
    )

    result = agent.handle_request(
        actor_user_id="USER-001",
        action="delete_account"
    )

    assert result["decision"] == "DENY"
    assert result["message"] == "Unsupported action."


def test_interpret_balance_request():
    assert agent.interpret_request(
        "Check the balance of my account"
    ) == "read_balance"


def test_interpret_refund_request():
    assert agent.interpret_request(
        "I want to request a refund"
    ) == "issue_refund"


def test_interpret_transfer_request():
    assert agent.interpret_request(
        "Transfer funds to another account"
    ) == "transfer_funds"


def test_interpret_unknown_request():
    assert agent.interpret_request(
        "Tell me about your services"
    ) is None


def test_natural_language_request_reaches_gateway(monkeypatch):
    received = {}

    def fake_execute_action(**kwargs):
        received.update(kwargs)
        return {"decision": "ALLOW"}

    monkeypatch.setattr(agent, "execute_action", fake_execute_action)

    result = agent.handle_request(
        actor_user_id="USER-001",
        message="Can you check my account balance?",
        account_id="ACC-1001"
    )

    assert result["decision"] == "ALLOW"
    assert received["action"] == "read_balance"
    assert received["account_id"] == "ACC-1001"


def test_extract_transfer_details():
    details = agent.extract_transfer_details(
        "Transfer 250 from ACC-1001 to ACC-1002"
    )

    assert details["amount"] == Decimal("250")
    assert details["account_id"] == "ACC-1001"
    assert details["destination_account_id"] == "ACC-1002"


def test_extract_transfer_details_with_decimals():
    details = agent.extract_transfer_details(
        "Transfer 125.50 from ACC-1001 to ACC-1002"
    )

    assert details["amount"] == Decimal("125.50")


def test_extract_transfer_details_rejects_invalid_format():
    details = agent.extract_transfer_details(
        "Transfer money to my other account"
    )

    assert details is None


def test_natural_language_transfer_reaches_gateway(monkeypatch):
    received = {}

    def fake_execute_action(**kwargs):
        received.update(kwargs)
        return {"decision": "REVIEW"}

    monkeypatch.setattr(agent, "execute_action", fake_execute_action)

    result = agent.handle_request(
        actor_user_id="USER-001",
        message="Transfer 250 from ACC-1001 to ACC-1002"
    )

    assert result["decision"] == "REVIEW"
    assert received["action"] == "transfer_funds"
    assert received["amount"] == Decimal("250")
    assert received["account_id"] == "ACC-1001"
    assert received["destination_account_id"] == "ACC-1002"


def test_real_transfer_request_requires_approval(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tools, "DB_PATH", tmp_path / "accounts.db"
    )
    monkeypatch.setattr(
        approvals, "DB_PATH", tmp_path / "approvals.db"
    )
    monkeypatch.setattr(
        audit, "DB_PATH", tmp_path / "audit.db"
    )

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()

    original_balance = tools.ACCOUNTS["ACC-1001"].balance

    result = agent.handle_request(
        actor_user_id="USER-001",
        message="Transfer 250 from ACC-1001 to ACC-1002"
    )

    assert result["decision"] == "REVIEW"
    assert result["approval_id"]

    assert tools.ACCOUNTS["ACC-1001"].balance == original_balance

    approval = approvals.get_approval(result["approval_id"])
    assert approval["status"] == "PENDING"
    assert approval["execution_status"] == "PENDING"


def test_admin_approval_executes_transfer_once(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tools, "DB_PATH", tmp_path / "accounts.db"
    )
    monkeypatch.setattr(
        approvals, "DB_PATH", tmp_path / "approvals.db"
    )
    monkeypatch.setattr(
        audit, "DB_PATH", tmp_path / "audit.db"
    )

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()

    source_before = tools.ACCOUNTS["ACC-1001"].balance
    destination_before = tools.ACCOUNTS["ACC-1002"].balance

    request = agent.handle_request(
        actor_user_id="USER-001",
        message="Transfer 250 from ACC-1001 to ACC-1002"
    )

    assert request["decision"] == "REVIEW"

    result = gateway.review_and_execute(
        request["approval_id"],
        reviewer_id="USER-004",
        approved=True
    )

    assert result["decision"] == "APPROVED"
    assert result["execution_status"] == "EXECUTED"

    assert tools.ACCOUNTS["ACC-1001"].balance == source_before - Decimal("250")
    assert tools.ACCOUNTS["ACC-1002"].balance == destination_before + Decimal("250")

    approval = approvals.get_approval(request["approval_id"])
    assert approval["status"] == "APPROVED"
    assert approval["execution_status"] == "EXECUTED"


def test_approved_transfer_cannot_execute_twice(tmp_path, monkeypatch):
    monkeypatch.setattr(
        tools, "DB_PATH", tmp_path / "accounts.db"
    )
    monkeypatch.setattr(
        approvals, "DB_PATH", tmp_path / "approvals.db"
    )
    monkeypatch.setattr(
        audit, "DB_PATH", tmp_path / "audit.db"
    )

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()

    request = agent.handle_request(
        actor_user_id="USER-001",
        message="Transfer 250 from ACC-1001 to ACC-1002"
    )

    first_result = gateway.review_and_execute(
        request["approval_id"], "USER-004", True
    )

    assert first_result["execution_status"] == "EXECUTED"

    source_after_first = tools.ACCOUNTS["ACC-1001"].balance
    destination_after_first = tools.ACCOUNTS["ACC-1002"].balance

    second_result = gateway.review_and_execute(
        request["approval_id"], "USER-004", True
    )

    assert second_result["decision"] == "DENY"
    assert tools.ACCOUNTS["ACC-1001"].balance == source_after_first
    assert tools.ACCOUNTS["ACC-1002"].balance == destination_after_first
