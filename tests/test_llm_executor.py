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
    assert captured["amount"] == 250
    assert captured["account_id"] == "ACC-1001"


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