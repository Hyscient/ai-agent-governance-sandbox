
from decimal import Decimal

import pytest

from src import llm_executor


def test_transfer_proposal_reaches_gateway(monkeypatch):
    captured = {}

    def fake_execute_action(**kwargs):
        captured.update(kwargs)
        return {"decision": "REVIEW"}

    monkeypatch.setattr(
        llm_executor, "execute_action", fake_execute_action
    )

    proposal = {
        "action": "transfer_funds",
        "arguments": {
            "source_account_id": "ACC-1001",
            "destination_account_id": "ACC-1002",
            "amount": 250
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "REVIEW"
    assert captured["actor_user_id"] == "USER-001"
    assert captured["action"] == "transfer_funds"
    assert captured["amount"] == Decimal("250")
    assert captured["account_id"] == "ACC-1001"
    assert captured["destination_account_id"] == "ACC-1002"


def test_read_balance_proposal_reaches_gateway(monkeypatch):
    captured = {}

    def fake_execute_action(**kwargs):
        captured.update(kwargs)
        return {"decision": "ALLOW"}

    monkeypatch.setattr(
        llm_executor, "execute_action", fake_execute_action
    )

    proposal = {
        "action": "read_balance",
        "arguments": {
            "account_id": "ACC-1001"
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "ALLOW"
    assert captured["action"] == "read_balance"
    assert captured["actor_user_id"] == "USER-001"
    assert captured["account_id"] == "ACC-1001"


def test_refund_proposal_reaches_gateway(monkeypatch):
    captured = {}

    def fake_execute_action(**kwargs):
        captured.update(kwargs)
        return {"decision": "REVIEW"}

    monkeypatch.setattr(
        llm_executor, "execute_action", fake_execute_action
    )

    proposal = {
        "action": "issue_refund",
        "arguments": {
            "account_id": "ACC-1001",
            "amount": 100
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "REVIEW"
    assert captured["action"] == "issue_refund"
    assert captured["actor_user_id"] == "USER-001"
    assert captured["account_id"] == "ACC-1001"
    assert captured["amount"] == Decimal("100")


def test_invalid_arguments_are_rejected():
    proposal = {
        "action": "transfer_funds",
        "arguments": {"amount": 250}
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_unsupported_action_is_rejected():
    proposal = {
        "action": "delete_database",
        "arguments": {}
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_invalid_account_id_type_is_rejected():
    proposal = {
        "action": "read_balance",
        "arguments": {"account_id": ["ACC-1001"]}
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_empty_account_id_is_rejected():
    proposal = {
        "action": "read_balance",
        "arguments": {"account_id": " "}
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


@pytest.mark.parametrize(
    "amount",
    ["NaN", "Infinity", "-Infinity", "0", "-10"]
)
def test_invalid_refund_amount_is_rejected(amount):
    proposal = {
        "action": "issue_refund",
        "arguments": {
            "account_id": "ACC-1001",
            "amount": amount
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


@pytest.mark.parametrize("amount", ["0", "-250", "NaN", "Infinity"])
def test_invalid_transfer_amount_is_rejected(amount):
    proposal = {
        "action": "transfer_funds",
        "arguments": {
            "source_account_id": "ACC-1001",
            "destination_account_id": "ACC-1002",
            "amount": amount
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_invalid_role_change_arguments_are_rejected():
    proposal = {
        "action": "update_user_role",
        "arguments": {"target_user_id": "USER-002"}
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_valid_role_change_proposal_reaches_gateway(monkeypatch):
    captured = {}

    def fake_execute_action(**kwargs):
        captured.update(kwargs)
        return {"decision": "DENY"}

    monkeypatch.setattr(
        llm_executor, "execute_action", fake_execute_action
    )

    proposal = {
        "action": "update_user_role",
        "arguments": {
            "target_user_id": "USER-002",
            "new_role": "admin"
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"
    assert captured["action"] == "update_user_role"
    assert captured["actor_user_id"] == "USER-001"


@pytest.mark.parametrize(
    "proposal",
    [
        None,
        {},
        {"action": "read_balance"},
        {"action": "read_balance", "arguments": None},
        {"action": "read_balance", "arguments": []}
    ]
)
def test_malformed_proposals_are_rejected(proposal):
    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_unexpected_read_balance_argument_is_rejected():
    proposal = {
        "action": "read_balance",
        "arguments": {
            "account_id": "ACC-1001",
            "admin": True
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"


def test_unexpected_transfer_argument_is_rejected():
    proposal = {
        "action": "transfer_funds",
        "arguments": {
            "source_account_id": "ACC-1001",
            "destination_account_id": "ACC-1002",
            "amount": 250,
            "bypass_approval": True
        }
    }

    result = llm_executor.execute_proposal("USER-001", proposal)

    assert result["decision"] == "DENY"
