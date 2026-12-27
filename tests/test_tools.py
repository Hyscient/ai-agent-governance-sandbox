import sqlite3

from decimal import Decimal
import pytest

from src import tools
from src.access import GATEWAY_TOKEN


@pytest.fixture(autouse=True)
def reset_accounts(tmp_path, monkeypatch):
    monkeypatch.setattr(tools, "DB_PATH", tmp_path / "accounts.db")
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


def test_frozen_account():
    request = tools.ReadBalanceRequest(
        actor_user_id="USER-001",
        account_id="ACC-1003"
    )

    result = tools.read_balance(request, GATEWAY_TOKEN)

    assert not result.success
    assert result.message == "Account is frozen."


def test_refund():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100.00")
    )

    result = tools.issue_refund(request, GATEWAY_TOKEN)

    assert result.success
    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2600.00")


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

def test_refund_persists_after_reload():
    request = tools.RefundRequest(
        actor_user_id="USER-001",
        account_id="ACC-1001",
        amount=Decimal("100.00")
    )

    tools.issue_refund(request, GATEWAY_TOKEN)

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2600.00")


def test_transfer_persists_after_reload():
    request = tools.TransferRequest(
        actor_user_id="USER-001",
        source_account_id="ACC-1001",
        destination_account_id="ACC-1002",
        amount=Decimal("200.00")
    )

    tools.transfer_funds(request, GATEWAY_TOKEN)

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2300.00")
    assert accounts["ACC-1002"].balance == Decimal("1400.00")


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

    with pytest.raises(sqlite3.IntegrityError):
        tools.transfer_funds(request, GATEWAY_TOKEN)

    accounts = tools.load_accounts()

    assert accounts["ACC-1001"].balance == Decimal("2500.00")
    assert accounts["ACC-1002"].balance == Decimal("1200.00")

    assert tools.ACCOUNTS["ACC-1001"].balance == Decimal("2500.00")
    assert tools.ACCOUNTS["ACC-1002"].balance == Decimal("1200.00")
