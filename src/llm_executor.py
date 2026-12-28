
from decimal import Decimal, InvalidOperation

from src.gateway import execute_action


def parse_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None

    if not amount.is_finite() or amount <= 0:
        return None

    return amount


def valid_account_id(value):
    return isinstance(value, str) and bool(value.strip())


def execute_proposal(actor_user_id, proposal, request_id=None):
    if not isinstance(proposal, dict):
        return {"decision": "DENY", "message": "Invalid proposal."}

    action = proposal.get("action")
    arguments = proposal.get("arguments")

    if not isinstance(arguments, dict):
        return {"decision": "DENY", "message": "Invalid arguments."}

    if action == "read_balance":
        if set(arguments) != {"account_id"}:
            return {"decision": "DENY", "message": "Invalid arguments."}

        account_id = arguments["account_id"]

        if not valid_account_id(account_id):
            return {"decision": "DENY", "message": "Invalid account ID."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=account_id,
            request_id=request_id
        )

    if action == "issue_refund":
        if set(arguments) != {"account_id", "amount"}:
            return {"decision": "DENY", "message": "Invalid arguments."}

        account_id = arguments["account_id"]
        amount = parse_amount(arguments["amount"])

        if not valid_account_id(account_id):
            return {"decision": "DENY", "message": "Invalid account ID."}

        if amount is None:
            return {"decision": "DENY", "message": "Invalid amount."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=account_id,
            amount=amount,
            request_id=request_id
        )

    if action == "transfer_funds":
        required = {
            "source_account_id",
            "destination_account_id",
            "amount"
        }

        if set(arguments) != required:
            return {"decision": "DENY", "message": "Invalid arguments."}

        source = arguments["source_account_id"]
        destination = arguments["destination_account_id"]
        amount = parse_amount(arguments["amount"])

        if not valid_account_id(source) or not valid_account_id(destination):
            return {"decision": "DENY", "message": "Invalid account ID."}

        if amount is None:
            return {"decision": "DENY", "message": "Invalid amount."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=source,
            destination_account_id=destination,
            amount=amount,
            request_id=request_id
        )

    if action == "update_user_role":
        required = {"target_user_id", "new_role"}

        if set(arguments) != required:
            return {"decision": "DENY", "message": "Invalid arguments."}

        target_user_id = arguments["target_user_id"]
        new_role = arguments["new_role"]

        if (
            not valid_account_id(target_user_id)
            or not isinstance(new_role, str)
            or not new_role.strip()
        ):
            return {
                "decision": "DENY",
                "message": "Invalid role-change arguments."
            }

        # Role changes are intentionally prohibited by the gateway policy.
        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            request_id=request_id
        )

    return {"decision": "DENY", "message": "Unsupported action."}
