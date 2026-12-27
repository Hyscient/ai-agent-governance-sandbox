
from decimal import Decimal
from enum import Enum

from pydantic import BaseModel

from src import tools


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
    return PolicyResult(decision=Decision.DENY, reason=reason)


def evaluate_action(
    action: str,
    actor_user_id: str,
    account_id: str = "",
    amount: Decimal = Decimal("0"),
    destination_account_id: str = ""
) -> PolicyResult:

    if not isinstance(actor_user_id, str) or not actor_user_id.strip():
        return deny("Invalid user ID.")

    role = tools.USERS.get(actor_user_id)

    if role is None:
        return deny("Unknown user.")

    if not isinstance(action, str):
        return deny("Invalid action.")

    if action in ("read_balance", "issue_refund", "transfer_funds"):
        if not isinstance(account_id, str) or not account_id.strip():
            return deny("Invalid source account ID.")

        account = tools.ACCOUNTS.get(account_id)

        if not account:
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

        if amount <= Decimal("100"):
            return PolicyResult(
                decision=Decision.ALLOW,
                reason="Refund within permitted limit."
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

        destination = tools.ACCOUNTS.get(destination_account_id)

        if not destination:
            return deny("Destination account not found.")

        if destination.status == tools.AccountStatus.FROZEN:
            return deny("Destination account is frozen.")

        if account_id == destination_account_id:
            return deny("Cannot transfer to the same account.")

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
