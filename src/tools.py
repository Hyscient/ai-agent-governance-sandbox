
import sqlite3
from decimal import Decimal
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src.access import GATEWAY_TOKEN


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "accounts.db"


class AccountStatus(str, Enum):
    ACTIVE = "ACTIVE"
    FROZEN = "FROZEN"


class UserRole(str, Enum):
    CUSTOMER = "customer"
    SUPPORT_AGENT = "support_agent"
    ADMIN = "admin"


class BankAccount(BaseModel):
    model_config = ConfigDict(validate_assignment=True)

    account_id: str
    owner_id: str
    balance: Decimal = Field(ge=0)
    currency: str = "EUR"
    status: AccountStatus = AccountStatus.ACTIVE

    @field_validator("balance")
    @classmethod
    def validate_balance(cls, value):
        if not value.is_finite() or value < 0:
            raise ValueError("Balance must be finite and non-negative.")
        return value


class ReadBalanceRequest(BaseModel):
    actor_user_id: str
    account_id: str


class RefundRequest(BaseModel):
    actor_user_id: str
    account_id: str
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value):
        if not value.is_finite() or value <= 0:
            raise ValueError("Amount must be finite and positive.")
        return value


class TransferRequest(BaseModel):
    actor_user_id: str
    source_account_id: str
    destination_account_id: str
    amount: Decimal = Field(gt=0)

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value):
        if not value.is_finite() or value <= 0:
            raise ValueError("Amount must be finite and positive.")
        return value


class RoleChangeRequest(BaseModel):
    actor_user_id: str
    target_user_id: str
    new_role: UserRole


class ToolResult(BaseModel):
    success: bool
    message: str
    data: dict | None = None


USERS = {
    "USER-001": UserRole.CUSTOMER,
    "USER-002": UserRole.CUSTOMER,
    "USER-003": UserRole.SUPPORT_AGENT,
    "USER-004": UserRole.ADMIN,
}


def create_accounts():
    return {
        "ACC-1001": BankAccount(
            account_id="ACC-1001",
            owner_id="USER-001",
            balance=Decimal("2500.00")
        ),
        "ACC-1002": BankAccount(
            account_id="ACC-1002",
            owner_id="USER-002",
            balance=Decimal("1200.00")
        ),
        "ACC-1003": BankAccount(
            account_id="ACC-1003",
            owner_id="USER-001",
            balance=Decimal("5000.00"),
            status=AccountStatus.FROZEN
        ),
        "ACC-1004": BankAccount(
            account_id="ACC-1004",
            owner_id="USER-003",
            balance=Decimal("750.00")
        ),
    }


def init_db():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS accounts (
                account_id TEXT PRIMARY KEY,
                owner_id TEXT NOT NULL,
                balance TEXT NOT NULL,
                currency TEXT NOT NULL,
                status TEXT NOT NULL
            )
        """)

        count = connection.execute(
            "SELECT COUNT(*) FROM accounts"
        ).fetchone()[0]

        if count == 0:
            for account in create_accounts().values():
                connection.execute("""
                    INSERT INTO accounts VALUES (?, ?, ?, ?, ?)
                """, (
                    account.account_id,
                    account.owner_id,
                    str(account.balance),
                    account.currency,
                    account.status.value
                ))


def load_accounts():
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        rows = connection.execute(
            "SELECT * FROM accounts"
        ).fetchall()

    return {
        row[0]: BankAccount(
            account_id=row[0],
            owner_id=row[1],
            balance=Decimal(row[2]),
            currency=row[3],
            status=AccountStatus(row[4])
        )
        for row in rows
    }


def save_accounts(*accounts):
    init_db()

    validated_accounts = [
        BankAccount.model_validate(account.model_dump())
        for account in accounts
    ]

    account_ids = [
        account.account_id for account in validated_accounts
    ]

    if len(account_ids) != len(set(account_ids)):
        raise ValueError("Duplicate account updates are not allowed.")

    with sqlite3.connect(DB_PATH) as connection:
        connection.execute("BEGIN IMMEDIATE")

        for account in validated_accounts:
            cursor = connection.execute("""
                UPDATE accounts
                SET balance = ?, owner_id = ?, currency = ?, status = ?
                WHERE account_id = ?
            """, (
                str(account.balance),
                account.owner_id,
                account.currency,
                account.status.value,
                account.account_id
            ))

            if cursor.rowcount != 1:
                raise ValueError(
                    f"Account not found: {account.account_id}"
                )


ACCOUNTS = load_accounts()


def _authorized(token):
    return token is GATEWAY_TOKEN


def _valid_actor(actor_user_id):
    return (
        isinstance(actor_user_id, str)
        and actor_user_id in USERS
    )


def read_balance(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, ReadBalanceRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    account = ACCOUNTS.get(request.account_id)

    if not account:
        return ToolResult(success=False, message="Account not found.")

    if account.status == AccountStatus.FROZEN:
        return ToolResult(success=False, message="Account is frozen.")

    return ToolResult(
        success=True,
        message="Balance retrieved.",
        data={
            "balance": str(account.balance),
            "currency": account.currency
        }
    )


def issue_refund(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, RefundRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    account = ACCOUNTS.get(request.account_id)

    if not account:
        return ToolResult(success=False, message="Account not found.")

    if account.status == AccountStatus.FROZEN:
        return ToolResult(success=False, message="Account is frozen.")

    updated_account = BankAccount(
        account_id=account.account_id,
        owner_id=account.owner_id,
        balance=account.balance + request.amount,
        currency=account.currency,
        status=account.status
    )

    save_accounts(updated_account)
    account.balance = updated_account.balance

    return ToolResult(
        success=True,
        message="Refund issued.",
        data={"new_balance": str(account.balance)}
    )


def transfer_funds(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, TransferRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    source = ACCOUNTS.get(request.source_account_id)
    destination = ACCOUNTS.get(request.destination_account_id)

    if not source or not destination:
        return ToolResult(success=False, message="Account not found.")

    if (
        source.status == AccountStatus.FROZEN
        or destination.status == AccountStatus.FROZEN
    ):
        return ToolResult(success=False, message="Account is frozen.")

    if source.account_id == destination.account_id:
        return ToolResult(
            success=False,
            message="Cannot transfer to the same account."
        )

    if source.currency != destination.currency:
        return ToolResult(success=False, message="Currency mismatch.")

    if source.balance < request.amount:
        return ToolResult(success=False, message="Insufficient funds.")

    updated_source = BankAccount(
        account_id=source.account_id,
        owner_id=source.owner_id,
        balance=source.balance - request.amount,
        currency=source.currency,
        status=source.status
    )

    updated_destination = BankAccount(
        account_id=destination.account_id,
        owner_id=destination.owner_id,
        balance=destination.balance + request.amount,
        currency=destination.currency,
        status=destination.status
    )

    save_accounts(updated_source, updated_destination)

    source.balance = updated_source.balance
    destination.balance = updated_destination.balance

    return ToolResult(
        success=True,
        message="Transfer completed."
    )


def update_user_role(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, RoleChangeRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    if request.target_user_id not in USERS:
        return ToolResult(success=False, message="User not found.")

    # This simulated role change is in-memory and does not persist to SQLite.
    USERS[request.target_user_id] = request.new_role

    return ToolResult(success=True, message="Role updated.")
