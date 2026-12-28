
import sqlite3
from decimal import Decimal

import pytest
from pydantic import ValidationError

from src import tools
from src.access import GATEWAY_TOKEN


@pytest.fixture(autouse=True)
def reset_accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
    monkeypatch.setattr(
        tools.audit,
        "DB_PATH",
        tmp_path / "audit.db"
    )

    tools.init_db()
    tools.ACCOUNTS = tools.load_accounts()


def test_read_balance():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request, GATEWAY_TOKEN)

    assert result.success
    assert result.data["balance"] == "2500.00"
    assert result.data["currency"] == "EUR"


def test_read_balance_requires_gateway_token():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request)

    assert not result.success
    assert result.message == "Unauthorized execution."


def test_refund_requires_gateway_token():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100")
    )

    result = tools.issue_refund(request)

    assert not result.success
    assert result.message == "Unauthorized execution."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")


def test_transfer_requires_gateway_token():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request)

    assert not result.success
    assert result.message == "Unauthorized execution."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


@pytest.mark.parametrize("token", [None, "invalid-token", object()])
def test_invalid_gateway_tokens_are_rejected(token):
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request, token)

    assert not result.success
    assert result.message == "Unauthorized execution."


def test_frozen_account():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1003"
    )

    result = tools.read_balance(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account is frozen."


def test_unknown_user_cannot_read_balance():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-999",
        account_id="ACC-1001"
    )

    result = tools.read_balance(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Unknown user."


def test_unknown_user_cannot_issue_refund():
    request = tools.RefundRequest(
        actor_user_id="USER-999",
        account_id="ACC-1001",
        amount=Decimal("100")
    )

    result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Unknown user."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")


def test_unknown_user_cannot_transfer():
    request = tools.TransferRequest(
        actor_user_id="USER-999",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Unknown user."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_invalid_request_type_is_rejected():
    result = tools.read_balance(
        {"actor_user_id": "USER-001", "account_id": "ACC-1001"},
        GATEWAY_TOKEN
    )

    assert not result.success
    assert result.message == "Invalid request."


def test_missing_account_is_rejected():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-9999"
    )

    result = tools.read_balance(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account not found."


def test_refund():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100.00")
    )

    result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert result.success
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2600.00")


def test_refund_persists_after_reload():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100.00")
    )

    result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert result.success

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2600.00")


def test_refund_to_frozen_account_is_rejected():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1003",
        amount=Decimal("100")
    )

    result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account is frozen."
    assert tools.ACCOUNTS["ACC-1003"].balance == Decimal("5000.00")


def test_invalid_refund_amount_rejected_by_request_model():
    with pytest.raises(ValidationError):
        tools.RefundRequest(
            actor_user_id="USER-001",
            account_id="ACC-1001",
            amount=Decimal("-10")
        )


def test_transfer():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200.00")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert result.success
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2300.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1400.00")


def test_transfer_persists_after_reload():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200.00")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert result.success

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2300.00")
    assert accounts["ACC-1002"].balance == Decimal("1400.00")


def test_transfer_rejects_unknown_source_account():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-9999",
        destination_account_id="ACC-1002",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account not found."


def test_transfer_rejects_unknown_destination_account():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-9999",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account not found."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")


def test_transfer_rejects_frozen_source_account():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1003",
        destination_account_id="ACC-1002",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account is frozen."


def test_transfer_rejects_frozen_destination_account():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1003",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account is frozen."


def test_transfer_rejects_same_account():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1001",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Cannot transfer to the same account."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")


def test_transfer_rejects_currency_mismatch():
    # Update the authoritative database, not just the in-memory cache.
    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            UPDATE accounts
            SET currency = 'USD'
            WHERE account_id = 'ACC-1002'
        """)

    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Currency mismatch."

    accounts = tools.load_accounts()
    assert accounts["ACC-1001"].balance == Decimal("2500.00")
    assert accounts["ACC-1002"].balance == Decimal("1200.00")


def test_transfer_rejects_insufficient_funds():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("999999")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Insufficient funds."
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_transfer_rolls_back_if_database_update_fails():
    with sqlite3.connect(tools.DB_PATH) as connection:
        connection.execute("""
            CREATE TRIGGER fail_destination_update
            BEFORE UPDATE ON accounts
            WHEN OLD.account_id = 'ACC-1002'
            BEGIN
                SELECT RAISE(ABORT, 'Simulated database failure.');
            END;
        """)

    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200.00")
    )

    result = tools.transfer_funds(request, GATEWAY_TOKEN)

    assert not result.success
    assert "Transfer database integrity error" in result.message

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2500.00")
    assert accounts["ACC-1002"].balance == Decimal("1200.00")

    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")


def test_save_accounts_rejects_duplicate_account_updates():
    account = tools.ACCOUNTS["ACC-1001"]

    with pytest.raises(ValueError, match="Duplicate account updates"):
        tools.save_accounts(account, account)

    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
