
from decimal import Decimal

import pytest

from src import tools


def test_balance_read_requires_gateway_token():
    tool_request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(tool_request)

    assert not result.success
    assert result.message == "Unauthorized execution."


def test_refund_requires_gateway_token():
    original_balance = tools.ACCOUNTS["ACC-1001"].balance

    tool_request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100")
    )

    result = tools.issue_refund(tool_request)

    assert not result.success
    assert result.message == "Unauthorized execution."
    assert tools.ACCOUNTS["ACC-1001"].balance == original_balance


def test_transfer_requires_gateway_token():
    original_source_balance = tools.ACCOUNTS["ACC-1001"].balance
    original_destination_balance = tools.ACCOUNTS["ACC-1002"].balance

    tool_request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("100")
    )

    result = tools.transfer_funds(tool_request)

    assert not result.success
    assert result.message == "Unauthorized execution."
    assert tools.ACCOUNTS["ACC-1001"].balance == original_source_balance
    assert tools.ACCOUNTS["ACC-1002"].balance == original_destination_balance


def test_role_change_requires_gateway_token():
    original_role = tools.USERS["USER-001"]

    tool_request = tools.RoleChangeRequest(
        actor_user_id="USER-004",
        target_user_id="USER-001",
        new_role=tools.UserRole.ADMIN
    )

    result = tools.update_user_role(tool_request)

    assert not result.success
    assert result.message == "Unauthorized execution."
    assert tools.USERS["USER-001"] == original_role


@pytest.mark.parametrize(
    "operation,tool_request",
    [
        (
            tools.read_balance,
            tools.ReadBalanceRequest(
                actor_user_id="USER-001",
                account_id="ACC-1001"
            )
        ),
        (
            tools.issue_refund,
            tools.RefundRequest(
                actor_user_id="USER-001",
                account_id="ACC-1001",
                amount=Decimal("100")
            )
        ),
        (
            tools.transfer_funds,
            tools.TransferRequest(
                actor_user_id="USER-001",
                source_account_id="ACC-1001",
                destination_account_id="ACC-1002",
                amount=Decimal("100")
            )
        ),
        (
            tools.update_user_role,
            tools.RoleChangeRequest(
                actor_user_id="USER-004",
                target_user_id="USER-001",
                new_role=tools.UserRole.ADMIN
            )
        )
    ]
)
def test_fake_gateway_token_is_rejected_for_all_operations(
    operation,
    tool_request
):
    result = operation(tool_request, object())

    assert not result.success
    assert result.message == "Unauthorized execution."
