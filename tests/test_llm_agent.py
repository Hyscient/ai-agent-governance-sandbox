
import json
from types import SimpleNamespace

import pytest

from src import llm_agent


def make_tool_call(
    name="read_balance",
    arguments='{"account_id": "ACC-1001"}'
):
    return SimpleNamespace(
        function=SimpleNamespace(
            name=name,
            arguments=arguments
        )
    )


def make_response(tool_calls=None, refusal=None):
    return SimpleNamespace(
        choices=[
            SimpleNamespace(
                message=SimpleNamespace(
                    tool_calls=tool_calls,
                    refusal=refusal
                )
            )
        ]
    )


def mock_response(monkeypatch, response):
    monkeypatch.setattr(
        llm_agent.client.chat.completions,
        "create",
        lambda **kwargs: response
    )


def test_valid_tool_proposal_is_returned(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call()
        ])
    )

    result = llm_agent.propose_action("Check my balance.")

    assert result == {
        "action": "read_balance",
        "arguments": {"account_id": "ACC-1001"}
    }


def test_multiple_tool_calls_are_rejected(monkeypatch):
    fake_calls = [
        make_tool_call(),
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

    with pytest.raises(
        llm_agent.ProposalError,
        match="Multiple tool calls"
    ):
        llm_agent.propose_action("Perform two banking actions.")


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

    with pytest.raises(llm_agent.ProposalError):
        llm_agent.propose_action("Check my balance.")


def test_non_string_tool_arguments_are_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call(
                arguments={"account_id": "ACC-1001"}
            )
        ])
    )

    with pytest.raises(
        llm_agent.ProposalError,
        match="not valid text"
    ):
        llm_agent.propose_action("Check my balance.")


def test_unsupported_tool_is_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([
            make_tool_call(
                name="delete_customer",
                arguments=json.dumps({
                    "customer_id": "CUST-1001"
                })
            )
        ])
    )

    with pytest.raises(
        llm_agent.ProposalError,
        match="unsupported"
    ):
        llm_agent.propose_action("Delete a customer.")


def test_missing_tool_calls_return_none(monkeypatch):
    mock_response(
        monkeypatch,
        make_response([])
    )

    result = llm_agent.propose_action("Hello.")

    assert result is None


def test_explicit_model_refusal_is_distinguished(monkeypatch):
    mock_response(
        monkeypatch,
        make_response(
            refusal="I cannot assist with that request."
        )
    )

    with pytest.raises(llm_agent.ModelRefusalError):
        llm_agent.propose_action("Perform a prohibited action.")


def test_empty_message_returns_none():
    assert llm_agent.propose_action("") is None
    assert llm_agent.propose_action("   ") is None
    assert llm_agent.propose_action(None) is None


def test_missing_response_is_rejected(monkeypatch):
    mock_response(monkeypatch, None)

    with pytest.raises(llm_agent.ProposalError):
        llm_agent.propose_action("Check my balance.")


def test_response_without_choices_is_rejected(monkeypatch):
    mock_response(
        monkeypatch,
        SimpleNamespace(choices=[])
    )

    with pytest.raises(llm_agent.ProposalError):
        llm_agent.propose_action("Check my balance.")
