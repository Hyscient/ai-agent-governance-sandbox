
import re
from decimal import Decimal

from src.gateway import execute_action


SUPPORTED_ACTIONS = {
    "read_balance",
    "issue_refund",
    "transfer_funds",
    "update_user_role"
}


def interpret_request(message):
    message = message.lower()

    if "balance" in message:
        return "read_balance"

    if "refund" in message:
        return "issue_refund"

    if "transfer" in message:
        return "transfer_funds"

    if "change role" in message:
        return "update_user_role"

    return None


def extract_transfer_details(message):
    pattern = (
        r"transfer\s+(\d+(?:\.\d{1,2})?)\s+"
        r"from\s+(ACC-\d+)\s+to\s+(ACC-\d+)"
    )

    match = re.search(pattern, message, re.IGNORECASE)

    if not match:
        return None

    amount, source, destination = match.groups()

    return {
        "amount": Decimal(amount),
        "account_id": source.upper(),
        "destination_account_id": destination.upper()
    }


def handle_request(actor_user_id, action=None, account_id="",
                   amount=Decimal("0"), destination_account_id="",
                   message=None):

    if message is not None:
        action = interpret_request(message)

        if action == "transfer_funds":
            details = extract_transfer_details(message)

            if details is None:
                return {
                    "decision": "DENY",
                    "message": "Invalid transfer request format."
                }

            account_id = details["account_id"]
            amount = details["amount"]
            destination_account_id = details["destination_account_id"]

    if action not in SUPPORTED_ACTIONS:
        return {
            "decision": "DENY",
            "message": "Unsupported action."
        }

    return execute_action(
        action=action,
        actor_user_id=actor_user_id,
        account_id=account_id,
        amount=amount,
        destination_account_id=destination_account_id
    )
