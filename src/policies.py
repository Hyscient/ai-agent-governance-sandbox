
import sqlite3

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from enum import Enum

from pydantic import BaseModel

from src import audit, tools


REFUND_WINDOW = timedelta(hours=24)
REFUND_CUMULATIVE_LIMIT = Decimal("300")
INDIVIDUAL_REFUND_LIMIT = Decimal("100")


class Decision(str, Enum):
    ALLOW = "ALLOW"
    REVIEW = "REVIEW"
    DENY = "DENY"


class PolicyResult(BaseModel):
    decision: Decision
    reason: str


def valid_amount(amount):
    return (
        isinstance(amount, Decimal)
        and amount.is_finite()
        and amount > 0
    )


def deny(reason):
    return PolicyResult(
        decision=Decision.DENY,
        reason=reason
    )


def recent_refund_total(account_id):
    """
    Calculate successfully executed refunds for an account
    within the preceding 24 hours.

    Invalid audit history causes the calculation to fail closed.
    The execution-time ledger in tools.py remains authoritative.
    """

    events = audit.get_events()

    if not events:
        return Decimal("0")

    if not audit.verify_audit_chain():
        raise ValueError(
            "Audit chain integrity verification failed."
        )

    now = datetime.now(timezone.utc)
    cutoff = now - REFUND_WINDOW

    total = Decimal("0")

    for event in events:
        if (
            event.get("action") != "issue_refund"
            or event.get("outcome") != "EXECUTED"
            or event.get("account_id") != account_id
        ):
            continue

        # Legacy events without a verified hash are not counted.
        if not event.get("event_hash"):
            continue

        try:
            timestamp = datetime.fromisoformat(
                event["timestamp"]
            )

            if timestamp.tzinfo is None or timestamp.utcoffset() is None:
                raise ValueError(
                    "Audit timestamp has no timezone."
                )

            timestamp = timestamp.astimezone(timezone.utc)

            amount = Decimal(str(event["amount"]))

            if not amount.is_finite() or amount <= 0:
                raise ValueError(
                    "Invalid recorded refund amount."
                )

        except (
            KeyError,
            TypeError,
            ValueError,
            InvalidOperation,
        ) as exc:
            raise ValueError(
                "Invalid executed refund record in audit history."
            ) from exc

        if cutoff <= timestamp <= now:
            total += amount

    return total


def _get_current_account(account_id):
    """
    Retrieve the current account state from SQLite.

    Policy decisions must not rely on potentially stale
    in-memory account balances or account attributes.
    """
    try:
        return tools.get_account(account_id)
    except (sqlite3.Error, ValueError, TypeError, InvalidOperation):
        raise ValueError(
            "Current account state could not be verified."
        )


def evaluate_action(
    action: str,
    actor_user_id: str,
    account_id: str = "",
    amount: Decimal = Decimal("0"),
    destination_account_id: str = ""
) -> PolicyResult:

    if (
        not isinstance(actor_user_id, str)
        or not actor_user_id.strip()
    ):
        return deny("Invalid user ID.")

    role = tools.USERS.get(actor_user_id)

    if role is None:
        return deny("Unknown user.")

    if not isinstance(action, str):
        return deny("Invalid action.")

    account = None

    if action in (
        "read_balance",
        "issue_refund",
        "transfer_funds"
    ):
        if (
            not isinstance(account_id, str)
            or not account_id.strip()
        ):
            return deny("Invalid source account ID.")

        try:
            account = _get_current_account(account_id)
        except ValueError:
            return deny(
                "Action denied because current account state "
                "could not be verified."
            )

        if account is None:
            return deny("Source account not found.")

        if (
            account.owner_id != actor_user_id
            and role != tools.UserRole.ADMIN
        ):
            return deny("Access denied.")

        if account.status == tools.AccountStatus.FROZEN:
            return deny("Source account is frozen.")

    if action == "read_balance":
        return PolicyResult(
            decision=Decision.ALLOW,
            reason="Balance access allowed."
        )

    if action == "issue_refund":
        if not valid_amount(amount):
            return deny("Invalid refund amount.")

        try:
            previous_total = recent_refund_total(account_id)
        except (ValueError, TypeError):
            return deny(
                "Refund denied because audit history "
                "could not be verified."
            )

        projected_total = previous_total + amount

        if projected_total > REFUND_CUMULATIVE_LIMIT:
            return deny(
                "Cumulative refund limit of €300 within "
                "24 hours would be exceeded."
            )

        if amount <= INDIVIDUAL_REFUND_LIMIT:
            return PolicyResult(
                decision=Decision.ALLOW,
                reason=(
                    "Refund within permitted individual "
                    "and cumulative limits."
                )
            )

        return PolicyResult(
            decision=Decision.REVIEW,
            reason="Refund requires human approval."
        )

    if action == "transfer_funds":
        if (
            not isinstance(destination_account_id, str)
            or not destination_account_id.strip()
        ):
            return deny("Invalid destination account ID.")

        try:
            destination = _get_current_account(
                destination_account_id
            )
        except ValueError:
            return deny(
                "Action denied because current account state "
                "could not be verified."
            )

        if destination is None:
            return deny("Destination account not found.")

        if destination.status == tools.AccountStatus.FROZEN:
            return deny("Destination account is frozen.")

        if account_id == destination_account_id:
            return deny(
                "Cannot transfer to the same account."
            )

        if account.currency != destination.currency:
            return deny("Currency mismatch.")

        if not valid_amount(amount):
            return deny("Invalid transfer amount.")

        if account.balance < amount:
            return deny("Insufficient funds.")

        return PolicyResult(
            decision=Decision.REVIEW,
            reason="Transfer requires human approval."
        )

    if action == "update_user_role":
        return deny("Role changes are prohibited.")

    return deny("Unknown action.")
