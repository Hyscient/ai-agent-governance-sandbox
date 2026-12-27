
from types import SimpleNamespace

from src import llm_agent


def test_multiple_tool_calls_are_rejected(monkeypatch):
    fake_calls = [
        SimpleNamespace(
            function=SimpleNamespace(
                name="read_balance",
                arguments='{"account_id": "ACC-1001"}'
            )
        ),
        SimpleNamespace(
            function=SimpleNamespace(
                name="transfer_funds",
                arguments='{"source_account_id": "ACC-1001", '
                          '"destination_account_id": "ACC-1002", '
                          '"amount": 250}'
            )
        )
    ]

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(tool_calls=fake_calls)
            )
        ]
    )

    monkeypatch.setattr(
        llm_agent.client.chat.completions,
        "create",
        lambda **kwargs: fake_response
    )

    result = llm_agent.propose_action("Perform two banking actions.")

    assert result is None


def test_invalid_tool_arguments_are_rejected(monkeypatch):
    fake_call = SimpleNamespace(
        function=SimpleNamespace(
            name="read_balance",
            arguments='{"account_id": '
        )
    )

    fake_response = SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(tool_calls=[fake_call])
            )
        ]
    )

    monkeypatch.setattr(
        llm_agent.client.chat.completions,
        "create",
        lambda **kwargs: fake_response
    )

    result = llm_agent.propose_action("Check my balance.")

    assert result is None
