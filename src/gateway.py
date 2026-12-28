
from decimal import Decimal, InvalidOperation
from uuid import uuid4

from src import tools
from src.access import GATEWAY_TOKEN
from src.policies import Decision, evaluate_action
from src.approvals import (
    request_approval,
    get_approval,
    review_approval,
    update_execution_status,
    block_approval,
    verify_approval_parameters
)
from src.audit import log_event


def _log_integrity_failure(
    request,
    approval_id,
    reviewer_id,
    audit_data
):
    """Record an approval parameter integrity failure."""

    message = "Approval parameter integrity verification failed."

    log_event(
        request["actor_user_id"],
        request["action"],
        "DENY",
        "BLOCKED",
        message,
        approval_id=approval_id,
        reviewer_id=reviewer_id,
        **audit_data
    )

    return {
        "decision": "DENY",
        "message": message
    }


def _handle_failed_review(
    approval_id,
    reviewer_id,
    request,
    audit_data
):
    """Distinguish integrity failures from ordinary review failures."""

    latest_request = get_approval(approval_id)

    if latest_request and latest_request["status"] == "BLOCKED":
        return _log_integrity_failure(
            request,
            approval_id,
            reviewer_id,
            audit_data
        )

    log_event(
        request["actor_user_id"],
        request["action"],
        "DENY",
        "BLOCKED",
        "Review not authorized.",
        approval_id=approval_id,
        reviewer_id=reviewer_id,
        **audit_data
    )

    return {
        "decision": "DENY",
        "message": "Review not authorized."
    }


def execute_action(
    action,
    actor_user_id,
    account_id="",
    amount=Decimal("0"),
    destination_account_id="",
    request_id=None
):
    # Every financial operation receives a stable correlation ID,
    # including requests that require human approval.
    if action in ("issue_refund", "transfer_funds") and not request_id:
        request_id = str(uuid4())

    audit_data = {
        "account_id": account_id or None,
        "destination_account_id": destination_account_id or None,
        "amount": amount if action in ("issue_refund", "transfer_funds") else None,
        "request_id": request_id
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
            action,
            actor_user_id,
            account_id,
            amount,
            destination_account_id,
            request_id=request_id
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
            amount=amount,
            request_id=request_id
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


def review_and_execute(
    approval_id,
    reviewer_id,
    approved,
    request_id=None
):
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
            reviewer_id,
            "approval_review",
            "DENY",
            "BLOCKED",
            "Invalid approval request.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            request_id=request_id
        )
        return {"decision": "DENY", "message": "Invalid approval request."}

    # Continue using the original request ID throughout the approval
    # lifecycle. The supplied review request ID is a fallback for
    # legacy approvals that do not have a stored request ID.
    correlation_id = request.get("request_id") or request_id

    # Generate a stable ID for legacy financial approvals without one.
    if request["action"] in ("issue_refund", "transfer_funds"):
        if not correlation_id:
            correlation_id = str(uuid4())

    # Only administrators other than the original requester may review.
    if (
        tools.USERS.get(reviewer_id) != tools.UserRole.ADMIN
        or reviewer_id == request["actor_user_id"]
    ):
        log_event(
            request["actor_user_id"],
            request["action"],
            "DENY",
            "BLOCKED",
            "Review not authorized.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            request_id=correlation_id
        )
        return {"decision": "DENY", "message": "Review not authorized."}

    action = request["action"]

    try:
        amount = Decimal(request["amount"])
    except (InvalidOperation, TypeError, ValueError):
        log_event(
            request["actor_user_id"],
            action,
            "DENY",
            "BLOCKED",
            "Invalid approval amount.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            request_id=correlation_id
        )
        return {
            "decision": "DENY",
            "message": "Invalid approval amount."
        }

    if not amount.is_finite():
        log_event(
            request["actor_user_id"],
            action,
            "DENY",
            "BLOCKED",
            "Invalid approval amount.",
            approval_id=approval_id,
            reviewer_id=reviewer_id,
            request_id=correlation_id
        )
        return {
            "decision": "DENY",
            "message": "Invalid approval amount."
        }

    audit_data = {
        "account_id": request["account_id"] or None,
        "destination_account_id": request["destination_account_id"] or None,
        "amount": amount,
        "request_id": correlation_id
    }

    # Check the persisted approval parameters before policy evaluation.
    # review_approval performs the authoritative check again atomically
    # when transitioning the approval state.
    if not verify_approval_parameters(request):
        review_approval(approval_id, reviewer_id, approved)

        return _log_integrity_failure(
            request,
            approval_id,
            reviewer_id,
            audit_data
        )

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

        return _handle_failed_review(
            approval_id, reviewer_id, request, audit_data
        )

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
        return _handle_failed_review(
            approval_id, reviewer_id, request, audit_data
        )

    try:
        if action == "transfer_funds":
            result = tools.transfer_funds(
                tools.TransferRequest(
                    actor_user_id=request["actor_user_id"],
                    source_account_id=request["account_id"],
                    destination_account_id=request["destination_account_id"],
                    amount=amount,
                    request_id=correlation_id,
                    approval_id=approval_id
                ),
                GATEWAY_TOKEN
            )

        else:
            result = tools.issue_refund(
                tools.RefundRequest(
                    actor_user_id=request["actor_user_id"],
                    account_id=request["account_id"],
                    amount=amount,
                    request_id=correlation_id,
                    approval_id=approval_id
                ),
                GATEWAY_TOKEN
            )

    except Exception:
        # The financial tool may have committed its transaction before
        # an exception reached the gateway. Therefore, an exception does
        # not establish that the transaction failed.
        #
        # Keep the approval APPROVED/PENDING and do not write a financial
        # FAILED event. Reconciliation must inspect the durable execution
        # ledger and determine whether recovery is safe.
        return {
            "decision": "APPROVED",
            "success": None,
            "message": (
                "Execution outcome is uncertain. No automatic retry was "
                "performed. Reconciliation is required."
            ),
            "execution_status": "UNRESOLVED"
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
