
import re
from decimal import Decimal, InvalidOperation

from src.gateway import execute_action


SUPPORTED_ACTIONS = {
    "read_balance",
    "issue_refund",
    "transfer_funds",
    "update_user_role"
}


def interpret_request(message):
    if not isinstance(message, str) or not message.strip():
        return None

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


def parse_amount(value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, TypeError, ValueError):
        return None

    if not amount.is_finite() or amount <= 0:
        return None

    return amount


def extract_transfer_details(message):
    pattern = (
        r"\btransfer\s+(\d+(?:\.\d{1,2})?)\s+"
        r"from\s+(ACC-\d+)\s+to\s+(ACC-\d+)\b"
    )

    match = re.search(pattern, message, re.IGNORECASE)

    if not match:
        return None

    amount, source, destination = match.groups()
    amount = parse_amount(amount)

    if amount is None:
        return None

    return {
        "amount": amount,
        "account_id": source.upper(),
        "destination_account_id": destination.upper()
    }


def extract_refund_details(message):
    pattern = (
        r"\brefund\s+(\d+(?:\.\d{1,2})?)\s+"
        r"to\s+(ACC-\d+)\b"
    )

    match = re.search(pattern, message, re.IGNORECASE)

    if not match:
        return None

    amount, account_id = match.groups()
    amount = parse_amount(amount)

    if amount is None:
        return None

    return {
        "amount": amount,
        "account_id": account_id.upper()
    }


def extract_account_id(message):
    match = re.search(r"\bACC-\d+\b", message, re.IGNORECASE)

    if not match:
        return None

    return match.group().upper()


def handle_request(
    actor_user_id,
    action=None,
    account_id="",
    amount=Decimal("0"),
    destination_account_id="",
    message=None
):
    if not isinstance(actor_user_id, str) or not actor_user_id.strip():
        return {
            "decision": "DENY",
            "message": "Invalid user ID."
        }

    if message is not None:
        if not isinstance(message, str) or not message.strip():
            return {
                "decision": "DENY",
                "message": "Invalid request message."
            }

        action = interpret_request(message)

        if action == "read_balance":
            extracted_account_id = extract_account_id(message)

            if extracted_account_id:
                account_id = extracted_account_id

            if not isinstance(account_id, str) or not account_id.strip():
                return {
                    "decision": "DENY",
                    "message": "Account ID not provided."
                }

        elif action == "transfer_funds":
            details = extract_transfer_details(message)

            if details is None:
                return {
                    "decision": "DENY",
                    "message": "Invalid transfer request format."
                }

            account_id = details["account_id"]
            amount = details["amount"]
            destination_account_id = details["destination_account_id"]

        elif action == "issue_refund":
            details = extract_refund_details(message)

            if details is None:
                return {
                    "decision": "DENY",
                    "message": "Invalid refund request format."
                }

            account_id = details["account_id"]
            amount = details["amount"]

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
