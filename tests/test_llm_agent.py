
import json
from types import SimpleNamespace

import pytest

from src import llm_agent


def make_tool_call(name="read_balance", arguments='{"account_id": "ACC-1001"}'):
    return SimpleNamespace(
        function=SimpleNamespace(
            name=name,
            arguments=arguments
        )
    )


def make_response(tool_calls):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(tool_calls=tool_calls)
            )
        ]
    )


def mock_response(monkeypatch, response):
    monkeypatch.setattr(
        llm_agent.client.chat.completions,
        "create",
        lambda **kwargs: response
    )


def test_multiple_tool_calls_are_rejected(monkeypatch):
    fake_calls = [
        make_tool_call(
            "read_balance",
            '{"account_id": "ACC-1001"}'
        ),
        make_tool_call(
            "transfer_funds",
            '{"source_account_id": "ACC-1001", '
            '"destination_account_id": "ACC-1002", '
            '"amount": 250}'
        )
    ]

    mock_response(
        monkeypatch,
        make_response(fake_calls)
    )

    result = llm_agent.propose_action(
        "Perform two banking actions."
    )

    assert result is None


@pytest.mark.parametrize(
    "arguments",
    [
        '{"account_id": ',
        '[]',
        '"not an object"',
        'null',
        '123'
    ]
)
def test_invalid_tool_arguments_are_rejected(monkeypatch, arguments):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call(arguments=arguments)
        ])
    )

    result = llm_agent.propose_action("Check my balance.")

    assert result is None


def test_non_string_tool_arguments_are_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call(arguments={"account_id": "ACC-1001"})
        ])
    )

    result = llm_agent.propose_action("Check my balance.")

    assert result is None


def test_unsupported_tool_is_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call(
                name="delete_customer",
                arguments=json.dumps({"customer_id": "CUST-1001"})
            )
        ])
    )

    result = llm_agent.propose_action("Delete a customer.")

    assert result is None


def test_missing_tool_calls_are_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        make_response(None)
    )

    result = llm_agent.propose_action("Check my balance.")

    assert result is None
