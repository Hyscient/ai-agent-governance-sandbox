
from decimal import Decimal, InvalidOperation

from src import tools
from src.access import GATEWAY_TOKEN
from src.policies import Decision, evaluate_action
from src.approvals import (
    request_approval,
    get_approval,
    review_approval,
    update_execution_status,
    block_approval
)
from src.audit import log_event


def execute_action(action, actor_user_id, account_id="", amount=Decimal("0"),
                   destination_account_id=""):

    audit_data = {
        "account_id": account_id or None,
        "destination_account_id": destination_account_id or None,
        "amount": amount if action in ("issue_refund", "transfer_funds") else None
    }

    policy = evaluate_action(
        action, actor_user_id, account_id, amount, destination_account_id
    )

    if policy.decision == Decision.DENY:
        log_event(
            actor_user_id, action, "DENY", "BLOCKED",
            policy.reason, **audit_data
        )
        return {"decision": "DENY", "message": policy.reason}

    if policy.decision == Decision.REVIEW:
        approval_id = request_approval(
            action, actor_user_id, account_id, amount,
            destination_account_id
        )

        log_event(
            actor_user_id, action, "REVIEW", "PENDING",
            policy.reason, approval_id=approval_id, **audit_data
        )

        return {
            "decision": "REVIEW",
            "message": policy.reason,
            "approval_id": approval_id
        }

    if action == "read_balance":
        request = tools.ReadBalanceRequest(
            actor_user_id=actor_user_id,
            account_id=account_id
        )
        result = tools.read_balance(request, GATEWAY_TOKEN)

    elif action == "issue_refund":
        request = tools.RefundRequest(
            actor_user_id=actor_user_id,
            account_id=account_id,
            amount=amount
        )
        result = tools.issue_refund(request, GATEWAY_TOKEN)

    else:
        log_event(
            actor_user_id, action, "DENY", "BLOCKED",
            "Unsupported action.", **audit_data
        )
        return {"decision": "DENY", "message": "Unsupported action."}

    outcome = "EXECUTED" if result.success else "FAILED"

    log_event(
        actor_user_id, action, "ALLOW", outcome,
        result.message, **audit_data
    )

    return {
        "decision": "ALLOW",
        "success": result.success,
        "message": result.message,
        "data": result.data
    }


def review_and_execute(approval_id, reviewer_id, approved):

    if (
        not isinstance(approval_id, str)
        or not approval_id.strip()
        or not isinstance(reviewer_id, str)
        or not reviewer_id.strip()
        or not isinstance(approved, bool)
    ):
        return {
            "decision": "DENY",
            "message": "Invalid approval review request."
        }

    request = get_approval(approval_id)

    if not request or request["status"] != "PENDING":
        log_event(
            reviewer_id, "approval_review", "DENY", "BLOCKED",
            "Invalid approval request.",
            approval_id=approval_id,
            reviewer_id=reviewer_id
        )
        return {"decision": "DENY", "message": "Invalid approval request."}

    # Only administrators other than the original requester may review.
    if (
        tools.USERS.get(reviewer_id) != tools.UserRole.ADMIN
        or reviewer_id == request["actor_user_id"]
    ):
        log_event(
            request["actor_user_id"], request["action"], "DENY", "BLOCKED",
            "Review not authorized.",
            approval_id=approval_id,
            reviewer_id=reviewer_id
        )
        return {"decision": "DENY", "message": "Review not authorized."}

    action = request["action"]

    try:
        amount = Decimal(request["amount"])
    except (InvalidOperation, TypeError, ValueError):
        return {
            "decision": "DENY",
            "message": "Invalid approval amount."
        }

    if not amount.is_finite():
        return {
            "decision": "DENY",
            "message": "Invalid approval amount."
        }

    audit_data = {
        "account_id": request["account_id"] or None,
        "destination_account_id": request["destination_account_id"] or None,
        "amount": amount
    }

    if not approved:
        if review_approval(approval_id, reviewer_id, False):
            update_execution_status(approval_id, "NOT_EXECUTED")

            log_event(
                request["actor_user_id"], action, "REJECTED", "NOT_EXECUTED",
                "Human reviewer rejected the action.",
                approval_id=approval_id,
                reviewer_id=reviewer_id,
                **audit_data
            )

            return {"decision": "REJECTED", "message": "Action rejected."}

        log_event(
            request["actor_user_id"], action, "DENY", "BLOCKED",
            "Review not authorized.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            **audit_data
        )

        return {"decision": "DENY", "message": "Review not authorized."}

    if action not in ("transfer_funds", "issue_refund"):
        log_event(
            request["actor_user_id"], action, "DENY", "BLOCKED",
            "Unsupported action.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            **audit_data
        )
        return {"decision": "DENY", "message": "Unsupported action."}

    # Re-evaluate the policy using current account and user state.
    policy = evaluate_action(
        action,
        request["actor_user_id"],
        request["account_id"],
        amount,
        request["destination_account_id"]
    )

    # A fresh DENY blocks execution. REVIEW is satisfied by human approval.
    if policy.decision == Decision.DENY:
        block_approval(approval_id, reviewer_id)

        log_event(
            request["actor_user_id"], action, "DENY", "BLOCKED",
            policy.reason,
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            **audit_data
        )

        return {"decision": "DENY", "message": policy.reason}

    if not review_approval(approval_id, reviewer_id, True):
        log_event(
            request["actor_user_id"], action, "DENY", "BLOCKED",
            "Review not authorized.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            **audit_data
        )

        return {"decision": "DENY", "message": "Review not authorized."}

    try:
        if action == "transfer_funds":
            result = tools.transfer_funds(
                tools.TransferRequest(
                    actor_user_id=request["actor_user_id"],
                    source_account_id=request["account_id"],
                    destination_account_id=request["destination_account_id"],
                    amount=amount
                ),
                GATEWAY_TOKEN
            )

        else:
            result = tools.issue_refund(
                tools.RefundRequest(
                    actor_user_id=request["actor_user_id"],
                    account_id=request["account_id"],
                    amount=amount
                ),
                GATEWAY_TOKEN
            )

    except Exception:
        update_execution_status(approval_id, "FAILED")

        log_event(
            request["actor_user_id"], action, "APPROVED", "FAILED",
            "Unexpected execution error.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            **audit_data
        )

        return {
            "decision": "APPROVED",
            "success": False,
            "message": "Action execution failed.",
            "execution_status": "FAILED"
        }

    outcome = "EXECUTED" if result.success else "FAILED"
    update_execution_status(approval_id, outcome)

    log_event(
        request["actor_user_id"], action, "APPROVED", outcome,
        result.message,
        approval_id=approval_id,
        reviewer_id=reviewer_id,
        **audit_data
    )

    return {
        "decision": "APPROVED",
        "success": result.success,
        "message": result.message,
        "execution_status": outcome
    }
