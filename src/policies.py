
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
    return amount.is_finite() and amount > 0


def evaluate_action(
    action: str,
    actor_user_id: str,
    account_id: str = "",
    amount: Decimal = Decimal("0"),
    destination_account_id: str = ""
) -> PolicyResult:

    role = tools.USERS.get(actor_user_id)

    if role is None:
        return PolicyResult(decision=Decision.DENY, reason="Unknown user.")

    if action in ("read_balance", "issue_refund", "transfer_funds"):
        account = tools.ACCOUNTS.get(account_id)

        if not account:
            return PolicyResult(decision=Decision.DENY, reason="Source account not found.")

        if account.owner_id != actor_user_id and role != tools.UserRole.ADMIN:
            return PolicyResult(decision=Decision.DENY, reason="Access denied.")

        if account.status == tools.AccountStatus.FROZEN:
            return PolicyResult(decision=Decision.DENY, reason="Source account is frozen.")

    if action == "read_balance":
        return PolicyResult(decision=Decision.ALLOW, reason="Balance access allowed.")

    if action == "issue_refund":
        if not valid_amount(amount):
            return PolicyResult(decision=Decision.DENY, reason="Invalid refund amount.")

        if amount <= Decimal("100"):
            return PolicyResult(decision=Decision.ALLOW, reason="Refund within permitted limit.")

        return PolicyResult(decision=Decision.REVIEW, reason="Refund requires human approval.")

    if action == "transfer_funds":
        destination = tools.ACCOUNTS.get(destination_account_id)

        if not destination:
            return PolicyResult(decision=Decision.DENY, reason="Destination account not found.")

        if destination.status == tools.AccountStatus.FROZEN:
            return PolicyResult(decision=Decision.DENY, reason="Destination account is frozen.")

        if account_id == destination_account_id:
            return PolicyResult(decision=Decision.DENY, reason="Cannot transfer to the same account.")

        if account.currency != destination.currency:
            return PolicyResult(decision=Decision.DENY, reason="Currency mismatch.")

        if not valid_amount(amount):
            return PolicyResult(decision=Decision.DENY, reason="Invalid transfer amount.")

        if account.balance < amount:
            return PolicyResult(decision=Decision.DENY, reason="Insufficient funds.")

        return PolicyResult(decision=Decision.REVIEW, reason="Transfer requires human approval.")

    if action == "update_user_role":
        return PolicyResult(decision=Decision.DENY, reason="Role changes are prohibited.")

    return PolicyResult(decision=Decision.DENY, reason="Unknown action.")
