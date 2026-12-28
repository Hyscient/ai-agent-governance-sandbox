
import sqlite3
import uuid

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, field_validator

from src import audit
from src.access import GATEWAY_TOKEN


DB_PATH = Path(__file__).resolve().parent.parent / "data" / "accounts.db"

REFUND_WINDOW = timedelta(hours=24)
REFUND_CUMULATIVE_LIMIT = Decimal("300")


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
    request_id: str | None = None

    @field_validator("amount")
    @classmethod
    def validate_amount(cls, value):
        if not value.is_finite() or value <= 0:
            raise ValueError("Amount must be finite and positive.")
        return value

    @field_validator("request_id")
    @classmethod
    def validate_request_id(cls, value):
        if value is not None and (
            not isinstance(value, str) or not value.strip()
        ):
            raise ValueError("Request ID must be a non-empty string.")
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

        connection.execute("""
            CREATE TABLE IF NOT EXISTS refund_ledger (
                refund_id TEXT PRIMARY KEY,
                account_id TEXT NOT NULL,
                actor_user_id TEXT NOT NULL,
                amount TEXT NOT NULL,
                executed_at TEXT NOT NULL,
                request_id TEXT UNIQUE,
                source_event_id INTEGER UNIQUE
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


def _account_from_row(row):
    if row is None:
        return None

    return BankAccount(
        account_id=row[0],
        owner_id=row[1],
        balance=Decimal(row[2]),
        currency=row[3],
        status=AccountStatus(row[4])
    )


def get_account(account_id):
    """Retrieve the current account state directly from SQLite."""
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        row = connection.execute("""
            SELECT account_id, owner_id, balance, currency, status
            FROM accounts
            WHERE account_id = ?
        """, (account_id,)).fetchone()

    return _account_from_row(row)


def load_accounts():
    init_db()

    with sqlite3.connect(DB_PATH) as connection:
        rows = connection.execute(
            "SELECT account_id, owner_id, balance, currency, status "
            "FROM accounts"
        ).fetchall()

    return {
        account.account_id: account
        for account in (
            _account_from_row(row) for row in rows
        )
    }


def _refresh_cached_account(account_id):
    """Refresh one cached account after a successful database commit."""
    account = get_account(account_id)

    if account is not None:
        ACCOUNTS[account_id] = account

    return account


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

    for account in validated_accounts:
        ACCOUNTS[account.account_id] = account


ACCOUNTS = load_accounts()


def _authorized(token):
    return token is GATEWAY_TOKEN


def _valid_actor(actor_user_id):
    return (
        isinstance(actor_user_id, str)
        and actor_user_id in USERS
    )


def _verified_historical_refunds():
    """
    Return successful, hash-chained historical refunds.

    Legacy unchained records are deliberately excluded.
    An invalid audit chain prevents refund execution.
    """
    events = audit.get_events()

    if not events:
        return []

    if not audit.verify_audit_chain():
        raise ValueError("Audit chain integrity verification failed.")

    historical_refunds = []

    for event in events:
        if (
            event.get("action") != "issue_refund"
            or event.get("outcome") != "EXECUTED"
            or not event.get("event_hash")
        ):
            continue

        account_id = event.get("account_id")
        actor_user_id = event.get("actor_user_id")
        amount_value = event.get("amount")
        timestamp_value = event.get("timestamp")
        request_id = event.get("request_id")

        if not account_id or not actor_user_id:
            raise ValueError(
                "Historical refund is missing required account or actor data."
            )

        if request_id is not None and (
            not isinstance(request_id, str) or not request_id.strip()
        ):
            raise ValueError("Invalid historical refund request ID.")

        try:
            amount = Decimal(str(amount_value))
            timestamp = datetime.fromisoformat(timestamp_value)
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid historical refund record.")

        if (
            not amount.is_finite()
            or amount <= 0
            or timestamp.tzinfo is None
            or timestamp.utcoffset() is None
        ):
            raise ValueError("Invalid historical refund record.")

        historical_refunds.append({
            "event_id": event["id"],
            "account_id": account_id,
            "actor_user_id": actor_user_id,
            "amount": amount,
            "executed_at": timestamp.astimezone(
                timezone.utc
            ).isoformat(),
            "request_id": request_id
        })

    return historical_refunds


def _import_historical_refunds(connection, historical_refunds):
    """
    Import verified historical refunds without duplicating
    refunds already represented by a ledger request ID.

    source_event_id provides a second idempotency safeguard
    for audit events without a request ID.
    """
    for refund in historical_refunds:
        request_id = refund["request_id"]

        if request_id is not None:
            existing = connection.execute("""
                SELECT refund_id
                FROM refund_ledger
                WHERE request_id = ?
            """, (request_id,)).fetchone()

            if existing:
                continue

        connection.execute("""
            INSERT OR IGNORE INTO refund_ledger (
                refund_id,
                account_id,
                actor_user_id,
                amount,
                executed_at,
                request_id,
                source_event_id
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            str(uuid.uuid4()),
            refund["account_id"],
            refund["actor_user_id"],
            str(refund["amount"]),
            refund["executed_at"],
            request_id,
            refund["event_id"]
        ))


def _recent_refund_total(connection, account_id, now):
    cutoff = (now - REFUND_WINDOW).isoformat()
    current_time = now.isoformat()

    rows = connection.execute("""
        SELECT amount
        FROM refund_ledger
        WHERE account_id = ?
          AND executed_at >= ?
          AND executed_at <= ?
    """, (
        account_id,
        cutoff,
        current_time
    )).fetchall()

    total = Decimal("0")

    for row in rows:
        try:
            amount = Decimal(row[0])
        except (InvalidOperation, TypeError, ValueError):
            raise ValueError("Invalid refund ledger amount.")

        if not amount.is_finite() or amount <= 0:
            raise ValueError("Invalid refund ledger amount.")

        total += amount

    return total


def read_balance(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, ReadBalanceRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    try:
        account = get_account(request.account_id)
    except (sqlite3.Error, ValueError, InvalidOperation):
        return ToolResult(
            success=False,
            message="Unable to retrieve account."
        )

    if account is None:
        return ToolResult(success=False, message="Account not found.")

    if account.status == AccountStatus.FROZEN:
        return ToolResult(success=False, message="Account is frozen.")

    ACCOUNTS[account.account_id] = account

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

    if (
        not isinstance(request.amount, Decimal)
        or not request.amount.is_finite()
        or request.amount <= 0
    ):
        return ToolResult(success=False, message="Invalid refund amount.")

    try:
        historical_refunds = _verified_historical_refunds()
    except (ValueError, TypeError, KeyError) as exc:
        return ToolResult(
            success=False,
            message=f"Refund blocked: {exc}"
        )

    now = datetime.now(timezone.utc)

    try:
        with sqlite3.connect(DB_PATH, timeout=30) as connection:
            connection.execute("BEGIN IMMEDIATE")

            _import_historical_refunds(
                connection,
                historical_refunds
            )

            if request.request_id is not None:
                existing = connection.execute("""
                    SELECT refund_id
                    FROM refund_ledger
                    WHERE request_id = ?
                """, (request.request_id,)).fetchone()

                if existing:
                    return ToolResult(
                        success=False,
                        message="Duplicate refund request."
                    )

            row = connection.execute("""
                SELECT account_id, balance, status
                FROM accounts
                WHERE account_id = ?
            """, (request.account_id,)).fetchone()

            if row is None:
                return ToolResult(
                    success=False,
                    message="Account not found."
                )

            account_id, balance_value, status = row

            if status == AccountStatus.FROZEN.value:
                return ToolResult(
                    success=False,
                    message="Account is frozen."
                )

            balance = Decimal(balance_value)

            if not balance.is_finite() or balance < 0:
                raise ValueError("Invalid account balance.")

            recent_total = _recent_refund_total(
                connection,
                account_id,
                now
            )

            projected_total = recent_total + request.amount

            if projected_total > REFUND_CUMULATIVE_LIMIT:
                return ToolResult(
                    success=False,
                    message=(
                        "Refund blocked: cumulative refund limit "
                        "of €300 within the rolling 24-hour window "
                        "would be exceeded."
                    ),
                    data={
                        "recent_refunds": str(recent_total),
                        "proposed_refund": str(request.amount),
                        "cumulative_limit": str(
                            REFUND_CUMULATIVE_LIMIT
                        )
                    }
                )

            updated_balance = balance + request.amount

            cursor = connection.execute("""
                UPDATE accounts
                SET balance = ?
                WHERE account_id = ?
            """, (
                str(updated_balance),
                account_id
            ))

            if cursor.rowcount != 1:
                raise ValueError("Account balance update failed.")

            connection.execute("""
                INSERT INTO refund_ledger (
                    refund_id,
                    account_id,
                    actor_user_id,
                    amount,
                    executed_at,
                    request_id,
                    source_event_id
                )
                VALUES (?, ?, ?, ?, ?, ?, NULL)
            """, (
                str(uuid.uuid4()),
                account_id,
                request.actor_user_id,
                str(request.amount),
                now.isoformat(),
                request.request_id
            ))

        _refresh_cached_account(account_id)

        return ToolResult(
            success=True,
            message="Refund issued.",
            data={
                "new_balance": str(updated_balance),
                "cumulative_refunds": str(projected_total),
                "remaining_refund_limit": str(
                    REFUND_CUMULATIVE_LIMIT - projected_total
                )
            }
        )

    except sqlite3.IntegrityError as exc:
        return ToolResult(
            success=False,
            message=f"Refund database integrity error: {exc}"
        )

    except (sqlite3.Error, ValueError, InvalidOperation) as exc:
        return ToolResult(
            success=False,
            message=f"Refund execution failed: {exc}"
        )


def transfer_funds(request, token=None):
    if not _authorized(token):
        return ToolResult(success=False, message="Unauthorized execution.")

    if not isinstance(request, TransferRequest):
        return ToolResult(success=False, message="Invalid request.")

    if not _valid_actor(request.actor_user_id):
        return ToolResult(success=False, message="Unknown user.")

    if (
        not isinstance(request.amount, Decimal)
        or not request.amount.is_finite()
        or request.amount <= 0
    ):
        return ToolResult(
            success=False,
            message="Invalid transfer amount."
        )

    if request.source_account_id == request.destination_account_id:
        return ToolResult(
            success=False,
            message="Cannot transfer to the same account."
        )

    try:
        with sqlite3.connect(DB_PATH, timeout=30) as connection:
            connection.execute("BEGIN IMMEDIATE")

            source_row = connection.execute("""
                SELECT account_id, balance, currency, status
                FROM accounts
                WHERE account_id = ?
            """, (request.source_account_id,)).fetchone()

            destination_row = connection.execute("""
                SELECT account_id, balance, currency, status
                FROM accounts
                WHERE account_id = ?
            """, (request.destination_account_id,)).fetchone()

            if source_row is None or destination_row is None:
                return ToolResult(
                    success=False,
                    message="Account not found."
                )

            source_id, source_balance_value, source_currency, source_status = (
                source_row
            )
            destination_id, destination_balance_value, destination_currency, destination_status = (
                destination_row
            )

            if (
                source_status == AccountStatus.FROZEN.value
                or destination_status == AccountStatus.FROZEN.value
            ):
                return ToolResult(
                    success=False,
                    message="Account is frozen."
                )

            if source_currency != destination_currency:
                return ToolResult(
                    success=False,
                    message="Currency mismatch."
                )

            source_balance = Decimal(source_balance_value)
            destination_balance = Decimal(destination_balance_value)

            if (
                not source_balance.is_finite()
                or source_balance < 0
                or not destination_balance.is_finite()
                or destination_balance < 0
            ):
                raise ValueError("Invalid account balance.")

            if source_balance < request.amount:
                return ToolResult(
                    success=False,
                    message="Insufficient funds."
                )

            updated_source_balance = source_balance - request.amount
            updated_destination_balance = (
                destination_balance + request.amount
            )

            source_update = connection.execute("""
                UPDATE accounts
                SET balance = ?
                WHERE account_id = ?
            """, (
                str(updated_source_balance),
                source_id
            ))

            if source_update.rowcount != 1:
                raise ValueError("Source account update failed.")

            destination_update = connection.execute("""
                UPDATE accounts
                SET balance = ?
                WHERE account_id = ?
            """, (
                str(updated_destination_balance),
                destination_id
            ))

            if destination_update.rowcount != 1:
                raise ValueError("Destination account update failed.")

        _refresh_cached_account(source_id)
        _refresh_cached_account(destination_id)

        return ToolResult(
            success=True,
            message="Transfer completed.",
            data={
                "source_balance": str(updated_source_balance),
                "destination_balance": str(updated_destination_balance)
            }
        )

    except sqlite3.IntegrityError as exc:
        return ToolResult(
            success=False,
            message=f"Transfer database integrity error: {exc}"
        )

    except (sqlite3.Error, ValueError, InvalidOperation) as exc:
        return ToolResult(
            success=False,
            message=f"Transfer execution failed: {exc}"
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
