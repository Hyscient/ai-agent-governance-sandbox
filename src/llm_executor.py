from decimal import Decimal, InvalidOperation

from src.gateway import execute_action


def execute_proposal(actor_user_id, proposal):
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

        if not isinstance(account_id, str):
            return {"decision": "DENY", "message": "Invalid account ID."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=account_id
        )

    if action == "issue_refund":
        if set(arguments) != {"account_id", "amount"}:
            return {"decision": "DENY", "message": "Invalid arguments."}

        account_id = arguments["account_id"]

        if not isinstance(account_id, str):
            return {"decision": "DENY", "message": "Invalid account ID."}

        try:
            amount = Decimal(str(arguments["amount"]))
        except (InvalidOperation, TypeError, ValueError):
            return {"decision": "DENY", "message": "Invalid amount."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=account_id,
            amount=amount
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

        if not isinstance(source, str) or not isinstance(destination, str):
            return {"decision": "DENY", "message": "Invalid account ID."}

        try:
            amount = Decimal(str(arguments["amount"]))
        except (InvalidOperation, TypeError, ValueError):
            return {"decision": "DENY", "message": "Invalid amount."}

        return execute_action(
            action=action,
            actor_user_id=actor_user_id,
            account_id=source,
            destination_account_id=destination,
            amount=amount
        )

    if action == "update_user_role":
        return execute_action(
            action=action,
            actor_user_id=actor_user_id
        )

    return {"decision": "DENY", "message": "Unsupported action."}