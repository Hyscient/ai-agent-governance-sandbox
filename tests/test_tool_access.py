
from decimal import Decimal

from src import tools


def test_balance_read_requires_gateway_token():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request)

    assert not result.success
    assert result.message == "Unauthorized execution."


def test_refund_requires_gateway_token():
    original_balance = tools.ACCOUNTS["ACC-1001"].balance

    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100")
    )

    result = tools.issue_refund(request)

    assert not result.success
    assert tools.ACCOUNTS["ACC-1001"].balance == original_balance


def test_transfer_requires_gateway_token():
    original_balance = tools.ACCOUNTS["ACC-1001"].balance

    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("100")
    )

    result = tools.transfer_funds(request)

    assert not result.success
    assert tools.ACCOUNTS["ACC-1001"].balance == original_balance


def test_role_change_requires_gateway_token():
    original_role = tools.USERS["USER-001"]

    request = tools.RoleChangeRequest(
        actor_user_id="USER-004",
        target_user_id="USER-001",
        new_role=tools.UserRole.ADMIN
    )

    result = tools.update_user_role(request)

    assert not result.success
    assert tools.USERS["USER-001"] == original_role


def test_fake_gateway_token_is_rejected():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request, object())

    assert not result.success
    assert result.message == "Unauthorized execution."
